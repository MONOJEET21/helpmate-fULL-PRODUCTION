from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User, LoginSession
from app.schemas import UserCreate, UserOut, LoginInput, Token
from app.policy import eligible
from app.security import (hasher, dummy_hash, verify_password, issue_session, get_current_user,
                          limit_auth, bearer, digest)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=Token, status_code=201)
def register(data: UserCreate, request: Request, db: Session = Depends(get_db)):
    email = str(data.email).lower()
    limit_auth(db, request, email)
    user = User(name=data.name.strip(), email=email, hashed_password=hasher.hash(data.password),
                role=data.role, phone=data.phone, birth_date=data.birth_date)
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Account could not be created with those details")
    return issue_session(db, user)


@router.post("/login", response_model=Token)
def login(data: LoginInput, request: Request, db: Session = Depends(get_db)):
    email = str(data.email).lower()
    limit_auth(db, request, email)
    user = db.query(User).filter(func.lower(User.email) == email, User.role != "deleted").with_for_update().one_or_none()
    valid = verify_password(data.password, user.hashed_password if user else dummy_hash)
    if not valid or not user:
        raise HTTPException(401, "Incorrect email or password")
    if user.birth_date is None:
        if not data.birth_date:
            raise HTTPException(428, "Confirm your date of birth to continue")
        if not eligible(data.birth_date):
            raise HTTPException(403, "You must be at least 15")
        db.execute(update(User).where(User.id == user.id, User.birth_date.is_(None)).values(birth_date=data.birth_date))
        db.refresh(user)
    if not eligible(user.birth_date):
        raise HTTPException(403, "You must be at least 15")
    if user.hashed_password.startswith("$2") and len(data.password.encode()) <= 72:
        user.hashed_password = hasher.hash(data.password)
    return issue_session(db, user)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.post("/logout", status_code=204)
def logout(auth=Depends(bearer), db: Session = Depends(get_db)):
    if auth:
        db.query(LoginSession).filter_by(digest=digest(auth.credentials)).delete()
        db.commit()
