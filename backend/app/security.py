import hashlib
import hmac
import secrets
import time
from datetime import datetime, timedelta
import bcrypt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import delete, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session
from app.core.config import settings
from app.database import get_db
from app.models import AuthWindow, LoginSession, User
from app.policy import eligible

hasher = PasswordHasher()
dummy_hash = hasher.hash(secrets.token_urlsafe(32))
bearer = HTTPBearer(auto_error=False)


def verify_password(password: str, hashed: str) -> bool:
    try:
        if hashed.startswith(("$2a$", "$2b$", "$2y$")):
            return bcrypt.checkpw(password.encode()[:72], hashed.encode())
        return hasher.verify(hashed, password)
    except (ValueError, VerificationError, InvalidHashError):
        return False


def limit_auth(db: Session, request: Request, email: str):
    now = int(time.time())
    end = (now // 600 + 1) * 600
    insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else pg_insert
    db.execute(delete(AuthWindow).where(AuthWindow.expires <= now))
    host = request.client.host if request.client else "unknown"
    for name, maximum in [(f"ip/{host}", 60), (f"email/{email}", 15)]:
        key = hmac.new(settings.secret_key.encode(), f"{end}/{name}".encode(), "sha256").hexdigest()
        stmt = insert(AuthWindow).values(bucket=key, expires=end, attempts=1)
        count = db.scalar(stmt.on_conflict_do_update(index_elements=["bucket"],
                          set_={"attempts": AuthWindow.attempts + 1}).returning(AuthWindow.attempts))
        if count > maximum:
            db.commit()
            raise HTTPException(429, "Too many attempts. Try again later.", headers={"Retry-After": str(end-now)})
    db.commit()


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def issue_session(db, user):
    now = datetime.utcnow()
    db.execute(delete(LoginSession).where(LoginSession.expires <= now))
    token = secrets.token_urlsafe(48)
    db.add(LoginSession(digest=digest(token), user_id=user.id,
                        expires=now+timedelta(minutes=settings.access_token_expire_minutes)))
    db.commit()
    return {"access_token": token, "user": user}


def get_current_user(request: Request, auth: HTTPAuthorizationCredentials = Depends(bearer), db: Session = Depends(get_db)) -> User:
    writing = request.method not in {"GET", "HEAD", "OPTIONS"}
    if writing and db.get_bind().dialect.name == "sqlite":
        db.execute(text("BEGIN IMMEDIATE"))
    session = db.get(LoginSession, digest(auth.credentials)) if auth else None
    if not session or session.expires <= datetime.utcnow():
        raise HTTPException(401, "Please sign in again")
    query = select(User).where(User.id == session.user_id, User.role != "deleted")
    user = db.scalar(query.with_for_update() if writing else query)
    if not user or not user.birth_date or not eligible(user.birth_date):
        raise HTTPException(403, "Age confirmation required")
    return user


def require_role(role):
    def check(user: User = Depends(get_current_user)):
        if user.role != role:
            raise HTTPException(403, f"{role.capitalize()} account required")
        return user
    return check
