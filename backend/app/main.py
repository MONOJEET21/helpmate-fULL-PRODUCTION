from fastapi import FastAPI, Request, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.database import engine
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from app import models
from app.routers import auth, jobs, farms, sensors, ai, marketplace, workers

app = FastAPI(title="HelpMate² API", version="1.0.0",
              description="Parent platform APIs for HelpMate Jobs and AgriBrain.")
app.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_origin],
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
for r in [auth.router, jobs.router, farms.router, sensors.router, ai.router, marketplace.router, workers.router]:
    app.include_router(r)

@app.get("/")
def root():
    return {"name":"HelpMate² API","status":"running","docs":"/docs"}
@app.get("/api/health")
def health():
    return {"status":"healthy"}

from app.routers import orders, reviews, moderation, licences, hires
from app.security import require_role
from app.database import get_db
from fastapi import Depends
from sqlalchemy.orm import Session

app.include_router(orders.router)
app.include_router(reviews.router)
app.include_router(moderation.router)
app.include_router(licences.router)
app.include_router(hires.router)


@app.get("/api/ready")
def ready():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT id FROM users LIMIT 0"))
    except SQLAlchemyError:
        raise HTTPException(503, "Database unavailable")
    if settings.verification_redis_url.get_secret_value():
        reviews.store_op("ping")
    return {"status": "ready"}


@app.get("/api/admin/overview")
def admin_overview(db: Session = Depends(get_db), admin=Depends(require_role("admin"))):
    return {"accounts": db.query(models.User).filter(models.User.role != "deleted").count(), "jobs": db.query(models.Job).count(),
            "orders": [orders.summary(o) for o in db.query(models.Order).order_by(models.Order.id.desc()).limit(100)]}


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # Pydantic errors may contain raw inputs, including login secrets.
    return JSONResponse(status_code=422, content={"detail": [
        {"loc": e["loc"], "msg": e["msg"]} for e in exc.errors()
    ]})


@app.middleware("http")
async def response_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    return response
