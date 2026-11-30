from datetime import date, datetime
from sqlalchemy import Date, CheckConstraint, UniqueConstraint, String, Float, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(180), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="customer")
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    birth_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    jobs: Mapped[list["Job"]] = relationship(back_populates="owner")
    farms: Mapped[list["Farm"]] = relationship(back_populates="owner")

class Job(Base):
    @property
    def requires_licence(self):
        from app.policy import driving_role
        return driving_role(self.category, self.title)

    duration: Mapped[str | None] = mapped_column(String(16))
    __tablename__ = "jobs"
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(140))
    category: Mapped[str] = mapped_column(String(60))
    description: Mapped[str] = mapped_column(Text)
    location: Mapped[str] = mapped_column(String(160))
    salary: Mapped[str | None] = mapped_column(String(80), nullable=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    owner: Mapped["User"] = relationship(back_populates="jobs")

class JobApplication(Base):
    __tablename__ = "job_applications"
    id: Mapped[int] = mapped_column(primary_key=True)
    __table_args__ = (UniqueConstraint("job_id", "applicant_id"),)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id"))
    applicant_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="submitted")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Farm(Base):
    __tablename__ = "farms"
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    crop: Mapped[str | None] = mapped_column(String(100), nullable=True)
    area_acres: Mapped[float | None] = mapped_column(Float, nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    owner: Mapped["User"] = relationship(back_populates="farms")
    readings: Mapped[list["SensorReading"]] = relationship(back_populates="farm")

class SensorReading(Base):
    __tablename__ = "sensor_readings"
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    device_id: Mapped[str] = mapped_column(String(100), index=True)
    farm_id: Mapped[int | None] = mapped_column(ForeignKey("farms.id"), nullable=True)
    soil_moisture: Mapped[float | None] = mapped_column(Float, nullable=True)
    temperature: Mapped[float | None] = mapped_column(Float, nullable=True)
    ph: Mapped[float | None] = mapped_column(Float, nullable=True)
    nitrogen: Mapped[float | None] = mapped_column(Float, nullable=True)
    phosphorus: Mapped[float | None] = mapped_column(Float, nullable=True)
    potassium: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    farm: Mapped["Farm"] = relationship(back_populates="readings")

class MarketplaceListing(Base):
    __tablename__ = "marketplace_listings"
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(60))
    price: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(40), default="item")
    location: Mapped[str] = mapped_column(String(160))
    seller_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class DeviceCommand(Base):
    __tablename__ = "device_commands"
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    device_id: Mapped[str] = mapped_column(String(100), index=True)
    command: Mapped[str] = mapped_column(String(80))
    payload: Mapped[str] = mapped_column(Text, default="{}")
    status: Mapped[str] = mapped_column(String(20), default="pending")
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class WorkerProfile(Base):
    category: Mapped[str] = mapped_column(String(60), default="Other")
    listed: Mapped[bool] = mapped_column(default=True)
    availability: Mapped[str] = mapped_column(String(80), default="")
    __tablename__ = "worker_profiles"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    skills: Mapped[str] = mapped_column(Text, default="")
    experience_years: Mapped[int] = mapped_column(default=0)
    preferred_location: Mapped[str] = mapped_column(String(160), default="")
    expected_salary: Mapped[str] = mapped_column(String(80), default="")
    bio: Mapped[str] = mapped_column(Text, default="")


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        UniqueConstraint("buyer_id", "request_id"),
        CheckConstraint("quantity BETWEEN 1 AND 1000"),
        CheckConstraint("total_paise BETWEEN 1 AND 99999999"),
        CheckConstraint("payment_method IN ('cash', 'card')"),
        CheckConstraint("status IN ('cash_due', 'pending', 'paid', 'expired')"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    buyer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("marketplace_listings.id"))
    request_id: Mapped[str] = mapped_column(String(36))
    quantity: Mapped[int]
    total_paise: Mapped[int]
    payment_method: Mapped[str] = mapped_column(String(12))
    status: Mapped[str] = mapped_column(String(16))
    checkout_id: Mapped[str | None] = mapped_column(String(255), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class LoginSession(Base):
    __tablename__ = "login_sessions"
    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    expires: Mapped[datetime] = mapped_column(DateTime, index=True)


class AuthWindow(Base):
    __tablename__ = "auth_windows"
    bucket: Mapped[str] = mapped_column(String(64), primary_key=True)
    expires: Mapped[int] = mapped_column(index=True)
    attempts: Mapped[int]


class WorkerPhoto(Base):
    __tablename__ = "worker_photos"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    jpeg: Mapped[bytes]


class WorkerReview(Base):
    __tablename__ = "worker_reviews"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    ticket: Mapped[str] = mapped_column(String(36), unique=True)
    status: Mapped[str] = mapped_column(String(16), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)


class DriverLicence(Base):
    __tablename__ = "driver_licences"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    reference: Mapped[str] = mapped_column(String(36), unique=True)
    status: Mapped[str] = mapped_column(String(16))
    valid_until: Mapped[date | None] = mapped_column(Date)


class HireAgreement(Base):
    __tablename__ = "hire_agreements"
    __table_args__ = (CheckConstraint("total_paise > 0 AND fee_paise >= 0 AND fee_paise <= total_paise"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    application_id: Mapped[int | None] = mapped_column(ForeignKey("job_applications.id", ondelete="SET NULL"), unique=True)
    hirer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    worker_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(140))
    duration: Mapped[str] = mapped_column(String(16))
    total_paise: Mapped[int]
    fee_paise: Mapped[int]
    percent: Mapped[int]
    revision: Mapped[int]
    status: Mapped[str] = mapped_column(String(24),index=True)
    checkout_id: Mapped[str | None] = mapped_column(String(255), unique=True)
    attempt: Mapped[str | None] = mapped_column(String(36))
    attempted_at: Mapped[datetime | None] = mapped_column(DateTime)
    introduced: Mapped[bool] = mapped_column(default=False)


class HireMessage(Base):
    __tablename__ = "hire_messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[int] = mapped_column(ForeignKey("job_applications.id", ondelete="CASCADE"),index=True)
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    body: Mapped[str] = mapped_column(String(1200))
    created_at: Mapped[datetime] = mapped_column(DateTime,default=datetime.utcnow)
