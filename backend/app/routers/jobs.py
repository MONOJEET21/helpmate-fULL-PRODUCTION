from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Job, JobApplication, User
from app.schemas import JobCreate, JobOut, ApplicationCreate
from app.routers import hires
from app.models import HireAgreement
from app.routers.licences import require_licence
from app.security import get_current_user
router = APIRouter(prefix="/api/jobs", tags=["HelpMate Jobs"])

@router.get("", response_model=list[JobOut])
def list_jobs(search: str | None = None, category: str | None = None, location: str | None = None, duration: str | None = None, db: Session = Depends(get_db)):
    q = db.query(Job)
    if search: q = q.filter(Job.title.ilike(f"%{search}%") | Job.location.ilike(f"%{search}%"))
    if category: q = q.filter(Job.category == category)
    if location: q = q.filter(Job.location.icontains(location, autoescape=True))
    if duration: q = q.filter(Job.duration == duration)
    return q.order_by(Job.created_at.desc()).limit(100).all()

@router.post("", response_model=JobOut)
def create_job(data: JobCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role != "customer": raise HTTPException(403, "Only customer accounts can post jobs")
    item = Job(**data.model_dump(), owner_id=user.id)
    db.add(item); db.commit(); db.refresh(item)
    return item

@router.post("/{job_id}/apply")
def apply(job_id: int, data: ApplicationCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role != "worker": raise HTTPException(403, "Only worker accounts can apply")
    job = db.get(Job, job_id)
    if not job: raise HTTPException(404, "Job not found")
    if job.requires_licence: require_licence(db, user.id)
    if db.query(JobApplication).filter_by(job_id=job_id, applicant_id=user.id).first():
        raise HTTPException(409, "Already applied")
    item = JobApplication(job_id=job_id, applicant_id=user.id, message=data.message)
    db.add(item)
    try:
        db.flush()
        if data.total_paise is not None:
            duration = job.duration or data.duration
            if not duration:
                raise HTTPException(422,"Choose a duration for the quote")
            hires.set_quote(db,item,job,hires.Quote(duration=duration,total_paise=data.total_paise,revision=0))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Already applied")
    return {"message": "Application submitted", "application_id": item.id}


@router.get("/applications/mine")
def applications(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = db.query(JobApplication, Job, User, HireAgreement).join(Job, JobApplication.job_id == Job.id).join(
        User, JobApplication.applicant_id == User.id).outerjoin(HireAgreement, HireAgreement.application_id == JobApplication.id)
    if user.role == "customer":
        q = q.filter(Job.owner_id == user.id)
    elif user.role == "worker":
        q = q.filter(JobApplication.applicant_id == user.id)
    else:
        raise HTTPException(403, "Worker or hiring account required")
    return [{"id": a.id, "job": j.title, "worker": w.name, "status": a.status,"duration":j.duration,"location":j.location,"salary":j.salary,"agreement":hires.details(h,user.role)}
            for a, j, w, h in q.order_by(JobApplication.id.desc()).limit(100)]


@router.post("/applications/{application_id}/{decision}")
def decide(application_id: int, decision: str, body: hires.Accept | None = None,
           db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role != "customer":
        raise HTTPException(403,"Hiring account required")
    return hires.decide_application(db,application_id,user,decision,body)
