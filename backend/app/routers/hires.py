from datetime import datetime, timedelta
from uuid import uuid4
import stripe
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.core.config import settings
from app.database import get_db
from app.models import HireAgreement, HireMessage, Job, JobApplication, User
from app.routers.licences import require_licence
from app.schemas import Duration
from app.security import get_current_user, require_role

router = APIRouter(prefix="/api/hires", tags=["Hiring"])


class Quote(BaseModel):
    model_config = ConfigDict(extra="forbid")
    duration: Duration
    total_paise: int = Field(strict=True, gt=0, le=99_999_999)
    revision: int = Field(ge=0)


class Accept(BaseModel):
    revision: int = Field(ge=1)


class Message(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    body: str = Field(min_length=1, max_length=1200)


def participant(db, aid, user, lock=False):
    stmt = select(JobApplication, Job).join(Job).where(JobApplication.id==aid)
    row = db.execute(stmt.with_for_update(of=JobApplication) if lock else stmt).first()
    if not row or (user.role,user.id) not in {("worker",row[0].applicant_id),("customer",row[1].owner_id)}:
        raise HTTPException(404,"Application unavailable")
    return row


def agreement(db, aid):
    return db.query(HireAgreement).filter_by(application_id=aid).one_or_none()


def details(h, role):
    if not h:
        return None
    result={k:getattr(h,k) for k in ("id","application_id","title","duration","status",
                                    "total_paise","revision","introduced")}
    if role in {"worker","admin"}:
        result["helper_paise"]=h.total_paise-h.fee_paise
    if role=="admin":
        result.update(fee_paise=h.fee_paise,percent=h.percent)
    return result


def contact(user):
    return {"name":user.name, "email":user.email, "phone":user.phone} if user.role!="deleted" else None


def set_quote(db, app, job, body):
    if app.status!="submitted":
        raise HTTPException(409,"This application is closed to fare changes")
    if job.duration and job.duration!=body.duration:
        raise HTTPException(422,"Quote the full duration requested in the job")
    h=agreement(db,app.id)
    if (h.revision if h else 0)!=body.revision:
        raise HTTPException(409,"The fare changed. Refresh before saving.")
    if not h:
        h=HireAgreement(id=str(uuid4()),application_id=app.id,hirer_id=job.owner_id,worker_id=app.applicant_id,
                        title=job.title,status="quoted",revision=0)
        db.add(h)
    h.duration=body.duration
    h.total_paise=body.total_paise
    h.percent=settings.hire_one_day_percent if body.duration=="1 day" else settings.hire_longer_percent
    h.fee_paise=(h.total_paise*h.percent+50)//100
    h.revision+=1
    db.add(HireMessage(application_id=app.id,sender_id=app.applicant_id,
                       body=f"Quoted ₹{h.total_paise/100:,.2f} for {h.duration} in full."))


@router.put("/applications/{aid}/quote")
def quote(aid:int, body:Quote, db:Session=Depends(get_db), user=Depends(require_role("worker"))):
    app,job=participant(db,aid,user,True)
    set_quote(db,app,job,body)
    db.commit()
    return details(agreement(db,aid),user.role)


@router.get("/applications/{aid}/thread")
def thread(aid:int, db:Session=Depends(get_db), user=Depends(get_current_user)):
    app,job=participant(db,aid,user)
    h=agreement(db,aid)
    messages=db.query(HireMessage).filter_by(application_id=aid).order_by(HireMessage.id.desc()).limit(100).all()
    other=job.owner_id if user.id==app.applicant_id else app.applicant_id
    return {"agreement":details(h,user.role),"status":app.status,"contact":contact(db.get(User,other)) if h and h.status=="paid" and h.introduced else None,
            "messages":[{"id":m.id,"own":m.sender_id==user.id,"body":m.body,"at":m.created_at.isoformat()+"Z"} for m in reversed(messages)]}


@router.post("/applications/{aid}/messages",status_code=201)
def send(aid:int, body:Message, db:Session=Depends(get_db), user=Depends(get_current_user)):
    app,_=participant(db,aid,user,True)
    if app.status=="declined":
        raise HTTPException(409,"This application was declined")
    db.add(HireMessage(application_id=aid,sender_id=user.id,body=body.body))
    db.commit()
    return {"sent":True}


def decide_application(db, aid, user, decision, body):
    app,job=participant(db,aid,user,True)
    if app.status!="submitted":
        raise HTTPException(409,"This application has already been reviewed")
    h=agreement(db,aid)
    if decision=="accepted":
        if job.requires_licence: require_licence(db, app.applicant_id)
        if not h or not body or h.revision!=body.revision:
            raise HTTPException(409,"Review the helper’s current fare before accepting")
        h.status="awaiting_payment"
    elif decision=="declined":
        if h: h.status="declined"
    else:
        raise HTTPException(422,"Choose accepted or declined")
    app.status=decision
    db.commit()
    return {"status":decision,"agreement":details(h,user.role)}


def record_session(db,h,session):
    meta=session.get("metadata") or {}
    if (session.get("client_reference_id")!=h.id or meta.get("hire_id")!=h.id or
        session.get("currency")!="inr" or session.get("amount_total")!=h.total_paise):
        raise HTTPException(409,"Payment details differ from the agreed hire")
    if meta.get("attempt")!=h.attempt:
        if session.get("status")=="expired": return
        raise HTTPException(409,"Payment attempt does not match")
    if h.checkout_id and session.get("id")!=h.checkout_id:
        raise HTTPException(409,"Checkout session does not match")
    if h.status=="paid": return
    if h.status!="awaiting_payment": raise HTTPException(409,"No payment is due")
    h.checkout_id=session["id"]
    if session.get("payment_status")=="paid" and session.get("status")=="complete":
        h.status="paid"
    elif session.get("status")=="expired":
        h.checkout_id=h.attempt=h.attempted_at=None
    db.commit()


@router.post("/{hid}/checkout")
def checkout(hid:str, db:Session=Depends(get_db), user=Depends(require_role("customer"))):
    from app.routers.orders import card_enabled
    def locked():
        return db.query(HireAgreement).filter_by(id=hid,hirer_id=user.id).with_for_update().first()
    h=locked()
    if not h: raise HTTPException(404,"Hire unavailable")
    if h.status=="paid": return details(h,user.role)
    if h.status!="awaiting_payment": raise HTTPException(409,"Accept the current quote first")
    if not card_enabled(): raise HTTPException(503,"Online hiring payments are not configured yet")
    if not h.application_id and not h.attempt:
        raise HTTPException(409,"This hiring application has been removed")
    if not h.attempt:
        h.attempt=str(uuid4())
        h.attempted_at=datetime.utcnow()
        db.commit()
        h=locked()
    if not h.checkout_id and datetime.utcnow()-h.attempted_at>timedelta(hours=23):
        raise HTTPException(409,"Payment support must reconcile this attempt before retrying")
    key=settings.stripe_secret_key.get_secret_value()
    try:
        if h.checkout_id:
            session=stripe.checkout.Session.retrieve(h.checkout_id,api_key=key)
        else:
            url=settings.frontend_origin.rstrip("/")+"/applications"
            session=stripe.checkout.Session.create(api_key=key,idempotency_key="hire-"+h.attempt,
                metadata={"hire_id":h.id,"attempt":h.attempt},client_reference_id=h.id,
                mode="payment",payment_method_types=["card"],success_url=url,cancel_url=url,
                line_items=[{"quantity":1,"price_data":{"currency":"inr","unit_amount":h.total_paise,
                    "product_data":{"name":f"{h.title} · {h.duration}"}}}])
    except stripe.StripeError:
        raise HTTPException(503,"Checkout unavailable. Retry from Applications.")
    record_session(db,h,session)
    return {**details(h,user.role),"checkout_url":session.get("url") if session.get("status")=="open" else None}


@router.get("/admin")
def ledger(page:int=Query(1,ge=1),db:Session=Depends(get_db),admin=Depends(require_role("admin"))):
    rows=db.query(HireAgreement).order_by(HireAgreement.application_id.desc(), HireAgreement.id).offset((page-1)*30).limit(31).all()
    result=[]
    for h in rows[:30]:
        hirer=db.get(User,h.hirer_id)
        helper=db.get(User,h.worker_id)
        result.append({**details(h,"admin"),"hirer":hirer.name,"helper":helper.name,
                       "contacts":[contact(hirer),contact(helper)] if h.status=="paid" else None})
    earned=db.query(func.sum(HireAgreement.fee_paise)).filter_by(status="paid").scalar() or 0
    return {"hires":result,"earned_paise":earned,"more":len(rows)>30}


@router.post("/admin/{hid}/introduce")
def introduce(hid:str,db:Session=Depends(get_db),admin=Depends(require_role("admin"))):
    h=db.get(HireAgreement,hid)
    if not h or h.status!="paid": raise HTTPException(409,"Full payment must be confirmed first")
    if any(db.get(User,uid).role=="deleted" for uid in (h.hirer_id,h.worker_id)):
        raise HTTPException(409,"One of the accounts or the application was removed")
    h.introduced=True
    db.commit()
    return details(h,"admin")
