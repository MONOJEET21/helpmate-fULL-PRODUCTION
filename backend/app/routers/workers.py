from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import WorkerProfile, User, WorkerPhoto, WorkerReview
from app.schemas import WorkerProfileUpdate
from app.policy import driving_role
from app.routers.licences import current, require_licence
from app.models import DriverLicence
from app.security import get_current_user, require_role

router=APIRouter(prefix="/api/workers",tags=["HelpMate Worker Profiles"])

@router.get("/me")
def my_profile(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    if user.role!="worker": raise HTTPException(403,"Worker account required")
    p=db.query(WorkerProfile).filter_by(user_id=user.id).first()
    return {"name":user.name,"phone":user.phone,"category":p.category if p else "Other","listed":p.listed if p else False,"availability":p.availability.split(",") if p and p.availability else [],**({k:getattr(p,k) for k in ["skills","experience_years","preferred_location","expected_salary","bio"]} if p else {})}

@router.put("/me")
def update_profile(data:WorkerProfileUpdate,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    if user.role!="worker": raise HTTPException(403,"Worker account required")
    p=db.query(WorkerProfile).filter_by(user_id=user.id).first()
    if not p: p=WorkerProfile(user_id=user.id);db.add(p)
    changes = data.model_dump(exclude_unset=True)
    if "availability" in changes:
        changes["availability"] = ",".join(dict.fromkeys(changes["availability"]))
    for k,v in changes.items(): setattr(p,k,v)
    if p.listed is not False and driving_role(p.category,p.skills):
        require_licence(db,user.id)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Profile changed. Reload and try again.")
    db.refresh(p)
    return {"message":"Worker profile saved","profile_id":p.id}

@router.get("")
def discover_workers(location:str|None=None,skill:str|None=None,search:str|None=None,category:str|None=None,duration:str|None=None,reviewed:bool=False,user=Depends(require_role("customer")),db:Session=Depends(get_db)):
    q=db.query(WorkerProfile,User,WorkerPhoto.user_id,WorkerReview.status,DriverLicence).join(User,WorkerProfile.user_id==User.id).outerjoin(
        WorkerPhoto, WorkerPhoto.user_id==User.id).outerjoin(WorkerReview, WorkerReview.user_id==User.id).outerjoin(DriverLicence,DriverLicence.user_id==User.id).filter(WorkerProfile.listed.is_(True),User.role=="worker", User.birth_date.is_not(None))
    if location:q=q.filter(WorkerProfile.preferred_location.ilike(f"%{location}%"))
    if skill:q=q.filter(WorkerProfile.skills.ilike(f"%{skill}%"))
    if search:
        q=q.filter(or_(User.name.icontains(search,autoescape=True),WorkerProfile.skills.icontains(search,autoescape=True),WorkerProfile.category.icontains(search,autoescape=True)))
    if category: q=q.filter(WorkerProfile.category==category)
    if duration: q=q.filter(WorkerProfile.availability.icontains(duration,autoescape=True))
    if reviewed: q=q.filter(WorkerReview.status=="approved")
    result = []
    for profile, account, photo_id, review_status, licence in q.order_by(User.id.desc()).yield_per(100):
        licensed = current(licence)
        if driving_role(profile.category, profile.skills) and not licensed:
            continue
        result.append({
            "id": account.id, "name": account.name,
            "category": profile.category, "skills": profile.skills, "bio": profile.bio,
            "experience_years": profile.experience_years, "preferred_location": profile.preferred_location,
            "expected_salary": profile.expected_salary, "has_photo": photo_id is not None,
            "availability": profile.availability.split(",") if profile.availability else [],
            "licensed_driver": licensed, "reviewed": review_status == "approved",
        })
        if len(result) == 100:
            break
    return result
