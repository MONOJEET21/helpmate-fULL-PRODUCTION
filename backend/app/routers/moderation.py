from datetime import datetime
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session

from app import models as m
from app.database import get_db
from app.routers import reviews
from app.security import require_role

admin_only = require_role("admin")
router = APIRouter(prefix="/api/admin", tags=["Admin management"], dependencies=[Depends(admin_only)])
PAGE = 25


@router.get("/users")
def users(q: str = Query("", max_length=180), before: int | None = None, db: Session = Depends(get_db)):
    stmt = select(m.User).where(m.User.role != "deleted")
    if q.strip():
        term = q.strip()
        stmt = stmt.where(or_(m.User.name.icontains(term, autoescape=True),
                              m.User.email.icontains(term, autoescape=True),
                              m.User.role.icontains(term, autoescape=True)))
    if before is not None:
        stmt = stmt.where(m.User.id < before)
    rows = db.scalars(stmt.order_by(m.User.id.desc()).limit(PAGE+1)).all()
    return {"items": [{"id": u.id, "name": u.name, "email": u.email, "role": u.role} for u in rows[:PAGE]],
            "next": rows[PAGE-1].id if len(rows)>PAGE else None}


@router.get("/jobs")
def jobs(q: str = Query("", max_length=180), before: int | None = None, db: Session = Depends(get_db)):
    stmt = select(m.Job, m.User.name).join(m.User)
    if q.strip():
        term = q.strip()
        stmt = stmt.where(or_(m.Job.title.icontains(term, autoescape=True),
                              m.Job.location.icontains(term, autoescape=True), m.User.name.icontains(term, autoescape=True)))
    if before is not None:
        stmt = stmt.where(m.Job.id < before)
    rows = db.execute(stmt.order_by(m.Job.id.desc()).limit(PAGE+1)).all()
    return {"items": [{"id": j.id, "title": j.title, "location": j.location,
                       "owner": owner, "created_at": j.created_at} for j,owner in rows[:PAGE]],
            "next": rows[PAGE-1][0].id if len(rows)>PAGE else None}


@router.delete("/jobs/{job_id}", status_code=204)
def delete_job(job_id: int, created_at: datetime, db: Session = Depends(get_db)):
    job = db.scalar(select(m.Job).where(m.Job.id == job_id, m.Job.created_at == created_at).with_for_update())
    if not job:
        raise HTTPException(404, "This job offering is no longer available")
    db.execute(delete(m.JobApplication).where(m.JobApplication.job_id == job_id))
    db.delete(job)
    db.commit()


@router.delete("/users/{user_id}", status_code=204)
def delete_user(user_id: int, admin: m.User = Depends(admin_only), db: Session = Depends(get_db)):
    if user_id == admin.id:
        raise HTTPException(409, "You cannot delete the admin account you are signed in with")
    target = db.scalar(select(m.User).where(m.User.id == user_id, m.User.role != "deleted").with_for_update())
    if not target:
        raise HTTPException(404, "Account no longer available")

    # Acquire locks before removing related rows so normal concurrent writers finish first.
    job_ids = list(db.scalars(select(m.Job.id).where(m.Job.owner_id == user_id).with_for_update()))
    db.execute(delete(m.JobApplication).where(or_(m.JobApplication.applicant_id == user_id,
                                                   m.JobApplication.job_id.in_(job_ids))))
    db.execute(delete(m.Job).where(m.Job.owner_id == user_id))
    for model, column in [(m.DriverLicence, m.DriverLicence.user_id), (m.LoginSession, m.LoginSession.user_id), (m.WorkerPhoto, m.WorkerPhoto.user_id),
                          (m.WorkerProfile, m.WorkerProfile.user_id), (m.DeviceCommand, m.DeviceCommand.created_by)]:
        db.execute(delete(model).where(column == user_id))

    listing_ids = list(db.scalars(select(m.MarketplaceListing.id).where(
        m.MarketplaceListing.seller_id == user_id).with_for_update()))
    sold = select(m.Order.listing_id).where(m.Order.listing_id.in_(listing_ids))
    db.execute(delete(m.MarketplaceListing).where(m.MarketplaceListing.id.in_(listing_ids),
                                                 m.MarketplaceListing.id.not_in(sold)))
    db.execute(update(m.MarketplaceListing).where(m.MarketplaceListing.seller_id == user_id).values(
        title="Removed listing", description="", location="", category="", unit="item"))
    # Reserve old farm IDs so a provisioned device cannot become bound to a future farmer.
    farm_ids = list(db.scalars(select(m.Farm.id).where(m.Farm.owner_id == user_id).with_for_update()))
    db.execute(delete(m.SensorReading).where(m.SensorReading.farm_id.in_(farm_ids)))
    db.execute(update(m.Farm).where(m.Farm.owner_id == user_id).values(
        name="Removed farm", crop=None, latitude=None, longitude=None, area_acres=None))

    review = db.get(m.WorkerReview, user_id)
    if review:
        if review.status == "pending" and review.expires_at > datetime.utcnow():
            reviews.store_op("delete", reviews.key(review.ticket))
        db.delete(review)
    target.name = "Deleted account"
    target.email = f"{uuid4().hex}@removed.invalid"
    target.hashed_password = "!"
    target.role = "deleted"
    target.phone = target.birth_date = None
    db.commit()
