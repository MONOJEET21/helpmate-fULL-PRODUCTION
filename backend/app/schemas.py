from datetime import date, datetime
from typing import Literal
from decimal import Decimal
from pydantic import field_validator, BaseModel, EmailStr, ConfigDict, Field

class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    birth_date: date
    role: Literal["customer", "worker", "farmer"] = "customer"

    @field_validator("birth_date")
    @classmethod
    def check_age(cls, value):
        from app.policy import eligible
        if not eligible(value):
            raise ValueError("You must be at least 15 to register")
        return value
    phone: str | None = Field(default=None, max_length=30)
class UserOut(BaseModel):
    id: int
    name: str
    email: EmailStr
    role: str
    phone: str | None
    model_config = ConfigDict(from_attributes=True)
class LoginInput(BaseModel):
    email: EmailStr
    password: str = Field(max_length=1024)
    birth_date: date | None = None
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
Duration = Literal["1 day", "7 days", "1 month", "1 year"]

class JobCreate(BaseModel):
    duration: Duration | None = None
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=140)
    category: str = Field(min_length=1, max_length=60)
    description: str = Field(min_length=1, max_length=5000)
    location: str = Field(min_length=1, max_length=160)
    salary: str | None = Field(default=None, max_length=80)
class JobOut(BaseModel):
    duration: str | None
    requires_licence: bool
    id: int
    title: str
    category: str
    description: str
    location: str
    salary: str | None
    owner_id: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
class ApplicationCreate(BaseModel):
    total_paise: int | None = Field(default=None, strict=True, gt=0, le=99_999_999)
    duration: Duration | None = None
    message: str | None = Field(default=None, max_length=2000)
class FarmCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    crop: str | None = Field(default=None, max_length=100)
    area_acres: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
class FarmOut(BaseModel):
    id: int
    name: str
    crop: str | None
    area_acres: float | None
    latitude: float | None
    longitude: float | None
    owner_id: int
    model_config = ConfigDict(from_attributes=True)
class SensorInput(BaseModel):
    device_id: str
    farm_id: int | None = None
    soil_moisture: float | None = None
    temperature: float | None = None
    ph: float | None = None
    nitrogen: float | None = None
    phosphorus: float | None = None
    potassium: float | None = None
class SensorOut(BaseModel):
    id: int
    device_id: str
    farm_id: int | None
    soil_moisture: float | None
    temperature: float | None
    ph: float | None
    nitrogen: float | None
    phosphorus: float | None
    potassium: float | None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
class ListingCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    description: str = Field(min_length=1, max_length=5000)
    category: str = Field(min_length=1, max_length=60)
    price: Decimal = Field(gt=0, max_digits=8, decimal_places=2)
    unit: str = Field(default="item", min_length=1, max_length=40)
    location: str = Field(min_length=1, max_length=160)
class ListingOut(BaseModel):
    id: int
    title: str
    description: str
    category: str
    price: float
    unit: str
    location: str
    seller_id: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class DeviceCommandCreate(BaseModel):
    device_id: str
    command: str = Field(min_length=2, max_length=80)
    payload: dict = {}

class DeviceCommandOut(BaseModel):
    id: int
    device_id: str
    command: str
    payload: str
    status: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class WorkerProfileUpdate(BaseModel):
    category: Literal["Cooking","Cleaning","Driving","Caregiving","Farm work","Household","Other"] = "Other"
    listed: bool = True
    availability: list[Duration] = Field(default_factory=list, max_length=4)
    skills: str = Field(default="", max_length=800)
    experience_years: int = Field(default=0, ge=0, le=60)
    preferred_location: str = Field(default="", max_length=160)
    expected_salary: str = Field(default="", max_length=80)
    bio: str = Field(default="", max_length=2000)
