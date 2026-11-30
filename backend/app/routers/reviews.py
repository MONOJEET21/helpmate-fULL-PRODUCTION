"""Worker portraits are persistent. Private case evidence lives in a separate expiring store."""
import base64
import io
import json
from datetime import date, datetime, timedelta
from functools import lru_cache
from typing import Literal
from uuid import uuid4, UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict, Field
from redis import Redis, RedisError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database import get_db
from app.models import User, WorkerPhoto, WorkerReview
from app.security import get_current_user, require_role

router = APIRouter(prefix="/api", tags=["Worker trust"])
worker = require_role("worker")
reviewer = require_role("reviewer")
LIFETIME = 24 * 3600


class Portrait(BaseModel):
    image: str = Field(min_length=1, max_length=2_800_000)


def jpeg(encoded, longest):
    try:
        raw = base64.b64decode(encoded, validate=True)
        with Image.open(io.BytesIO(raw), formats=["JPEG", "PNG", "WEBP"]) as im:
            if im.width * im.height > 12_000_000 or getattr(im, "n_frames", 1) != 1:
                raise ValueError()
            im.thumbnail((longest, longest))
            clean = ImageOps.exif_transpose(im).convert("RGB")
            clean.info.clear()
            out = io.BytesIO()
            clean.save(out, format="JPEG", quality=84)
            return out.getvalue()
    except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError):
        raise HTTPException(422, "Choose a single JPG, PNG or WebP image under 2 MB and 12 megapixels")


@router.put("/workers/me/photo", status_code=204)
def set_photo(body: Portrait, user=Depends(worker), db: Session = Depends(get_db)):
    image = jpeg(body.image, 480)
    db.merge(WorkerPhoto(user_id=user.id, jpeg=image))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Photo changed. Please retry.")


@router.delete("/workers/me/photo", status_code=204)
def remove_photo(user=Depends(worker), db: Session = Depends(get_db)):
    db.query(WorkerPhoto).filter_by(user_id=user.id).delete()
    db.commit()


@router.get("/workers/{user_id}/photo")
def photo(user_id: int, user=Depends(get_current_user), db: Session = Depends(get_db)):
    if user.id != user_id and user.role != "customer":
        raise HTTPException(403, "Photo is available to hiring accounts")
    pic = db.get(WorkerPhoto, user_id)
    if not pic:
        raise HTTPException(404, "No profile photo")
    return Response(pic.jpeg, media_type="image/jpeg")


class Submission(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    consent: Literal[True]
    identity_method: Literal["alternate_photo_id", "masked_aadhaar_in_person"]
    history: str = Field(min_length=2, max_length=1200)
    experience: str = Field(min_length=2, max_length=1200)
    experience_image: str | None = Field(default=None, max_length=2_800_000)


class Decision(BaseModel):
    outcome: Literal["approved", "declined"]
    identity_checked: bool = False
    experience_checked: bool = False


@lru_cache
def evidence_store():
    if not settings.verification_redis_url.get_secret_value():
        raise HTTPException(503, "Private verification is currently unavailable")
    return Redis.from_url(settings.verification_redis_url.get_secret_value(), socket_timeout=3,
                          socket_connect_timeout=3, decode_responses=True)


def store_op(fn, *args, **kwargs):
    try:
        return getattr(evidence_store(), fn)(*args, **kwargs)
    except RedisError:
        raise HTTPException(503, "Private verification is temporarily unavailable")


def key(ticket):
    return f"helpmate:review:{ticket}"


def show(row):
    if not row:
        return {"status": "new"}
    state = row.status
    if state == "pending" and (row.expires_at <= datetime.utcnow() or not store_op("exists", key(row.ticket))):
        state = "expired"
    return {"status": state, "ticket": row.ticket if state == "pending" else None,
            "expires_at": row.expires_at.isoformat() + "Z" if state == "pending" else None}


@router.get("/verification/me")
def my_review(user=Depends(worker), db: Session = Depends(get_db)):
    return {"meeting": settings.verification_meeting_instructions, "aadhaar_available": settings.aadhaar_in_person_enabled, "has_photo": db.get(WorkerPhoto, user.id) is not None, **show(db.get(WorkerReview, user.id))}


@router.post("/verification/me", status_code=201)
def submit(body: Submission, user=Depends(worker), db: Session = Depends(get_db)):
    today = date.today()
    if today.year-user.birth_date.year-((today.month,today.day)<(user.birth_date.month,user.birth_date.day)) < 18:
        raise HTTPException(403, "Optional document review is available from age 18")
    if body.identity_method == "masked_aadhaar_in_person" and not settings.aadhaar_in_person_enabled:
        raise HTTPException(422, "Please choose another in-person photo ID")
    row = db.get(WorkerReview, user.id)
    if show(row)["status"] in {"pending", "approved"}:
        raise HTTPException(409, "You already have an active or approved review")
    packet = body.model_dump(exclude={"consent", "experience_image"})
    if body.experience_image:
        packet["experience_image"] = base64.b64encode(jpeg(body.experience_image, 1400)).decode()
    ticket = str(uuid4())
    values = dict(ticket=ticket, status="pending", expires_at=datetime.utcnow()+timedelta(seconds=LIFETIME))
    config = {}
    for option in ("save", "appendonly", "slowlog-log-slower-than"):
        config.update(store_op("config_get", option))
    if (config.get("save") != "" or config.get("appendonly") != "no"
            or config.get("slowlog-log-slower-than") != "-1"):
        raise HTTPException(503, "Private storage is not configured for temporary reviews")
    store_op("set", key(ticket), json.dumps(packet), ex=LIFETIME)
    try:
        if row:
            count = db.query(WorkerReview).filter_by(user_id=user.id,ticket=row.ticket,status=row.status).update(values)
            if not count:
                raise HTTPException(409, "Review changed. Reload the page.")
        else:
            db.add(WorkerReview(user_id=user.id, **values))
        db.commit()
    except Exception as exc:
        db.rollback()
        store_op("delete",key(ticket))
        if isinstance(exc, IntegrityError):
            raise HTTPException(409, "Review already submitted")
        raise
    return show(db.get(WorkerReview, user.id))


@router.get("/verification/queue")
def queue(user=Depends(reviewer), db: Session = Depends(get_db)):
    rows = db.query(WorkerReview, User.name).join(User).filter(
        WorkerReview.status=="pending",WorkerReview.expires_at>datetime.utcnow()).order_by(WorkerReview.expires_at)
    result = []
    for row, name in rows.yield_per(100):
        if store_op("exists", key(row.ticket)):
            result.append({"ticket": row.ticket, "name": name, "expires_at": row.expires_at.isoformat()+"Z"})
            if len(result) == 100:
                break
    return result


@router.get("/verification/queue/{ticket}")
def packet(ticket: UUID, user=Depends(reviewer), db: Session = Depends(get_db)):
    row = db.query(WorkerReview).filter_by(ticket=str(ticket),status="pending").first()
    if not row or row.expires_at <= datetime.utcnow():
        raise HTTPException(410, "Review closed or expired")
    raw = store_op("get", key(ticket))
    if not raw:
        raise HTTPException(410, "Review material has expired")
    return json.loads(raw)


def finish(db, row, ticket, status):
    if not row or row.ticket != str(ticket) or row.status != "pending":
        raise HTTPException(409, "Review is no longer pending")
    changed = db.query(WorkerReview).filter_by(user_id=row.user_id, ticket=str(ticket),status="pending").update({"status":status})
    if not changed:
        raise HTTPException(409, "Review has already closed")
    removed = store_op("delete", key(ticket))
    if status == "approved" and (not removed or row.expires_at <= datetime.utcnow()):
        db.rollback()
        raise HTTPException(410, "Review material has expired")
    db.commit()
    return {"status":status}


@router.post("/verification/queue/{ticket}")
def decide(ticket: UUID, body: Decision, user=Depends(reviewer), db: Session = Depends(get_db)):
    if body.outcome=="approved" and not (body.identity_checked and body.experience_checked):
        raise HTTPException(422, "Confirm both checks before approval")
    return finish(db, db.query(WorkerReview).filter_by(ticket=str(ticket)).first(),ticket,body.outcome)


@router.delete("/verification/me/{ticket}")
def withdraw(ticket: UUID, user=Depends(worker), db: Session = Depends(get_db)):
    return finish(db,db.get(WorkerReview,user.id),ticket,"withdrawn")
