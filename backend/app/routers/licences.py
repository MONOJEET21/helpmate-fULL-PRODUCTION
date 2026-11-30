from datetime import date
from typing import Literal
from uuid import uuid4, UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import DriverLicence, User
from app.security import require_role
from app.core.config import settings

router = APIRouter(prefix="/api/driver-licences", tags=["Driver licences"])


def current(record):
    return bool(record and record.status == "approved" and record.valid_until and record.valid_until >= date.today())


def require_licence(db, uid):
    if not current(db.get(DriverLicence, uid)):
        raise HTTPException(403, "Ask HelpMate to check your current driving licence before offering or accepting driving work")


@router.get("/me")
def mine(db: Session = Depends(get_db), worker=Depends(require_role("worker"))):
    row = db.get(DriverLicence,worker.id)
    status = "expired" if row and row.status=="approved" and not current(row) else row.status if row else "new"
    return {"status":status,"valid_until":row.valid_until if row else None,"meeting":settings.verification_meeting_instructions}


@router.post("/me", status_code=201)
def request_check(db: Session = Depends(get_db), worker=Depends(require_role("worker"))):
    row = db.get(DriverLicence,worker.id)
    if row and (current(row) or row.status=="pending"):
        raise HTTPException(409,"You already have a current check or a pending request")
    db.merge(DriverLicence(user_id=worker.id, reference=str(uuid4()),status="pending",valid_until=None))
    db.commit()
    return {"status":"pending"}


@router.get("/queue")
def queue(db: Session = Depends(get_db), reviewer=Depends(require_role("reviewer"))):
    rows = db.query(DriverLicence,User.name).join(User).filter(DriverLicence.status=="pending").order_by(DriverLicence.user_id)
    return [{"reference":r.reference,"name":name,"user_id":r.user_id} for r,name in rows.limit(100)]


class Decision(BaseModel):
    outcome: Literal["approved","declined"]
    checked_original: bool = False
    valid_until: date | None = None


@router.post("/queue/{reference}")
def decide(reference: UUID, decision: Decision, db: Session = Depends(get_db), reviewer=Depends(require_role("reviewer"))):
    approved = decision.outcome == "approved"
    if approved and (not decision.checked_original or not decision.valid_until or decision.valid_until < date.today()):
        raise HTTPException(422,"Confirm the original licence and enter its current expiry date")
    changed = db.query(DriverLicence).filter_by(reference=str(reference),status="pending").update(
        {"status":decision.outcome,"valid_until":decision.valid_until if approved else None})
    if not changed:
        raise HTTPException(409,"This request is no longer pending")
    db.commit()
    return {"status":decision.outcome}
