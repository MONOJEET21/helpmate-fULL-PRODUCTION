from pydantic import BaseModel, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class DeviceBinding(BaseModel):
    farm_id: int = Field(gt=0)
    key: str = Field(min_length=32)


class Settings(BaseSettings):
    secret_key: str = Field(min_length=32)
    access_token_expire_minutes: int = Field(default=60, gt=0, le=1440)
    database_url: str = "sqlite:///./helpmate2.db"
    device_bindings: dict[str, DeviceBinding] = {}
    verification_meeting_instructions: str = Field(default="", max_length=500)
    aadhaar_in_person_enabled: bool = False
    verification_redis_url: SecretStr = SecretStr("")
    hire_one_day_percent: int = Field(default=10, ge=0, le=100)
    hire_longer_percent: int = Field(default=15, ge=0, le=100)
    stripe_secret_key: SecretStr = SecretStr("")
    stripe_webhook_secret: SecretStr = SecretStr("")
    frontend_origin: str = "http://localhost:5173"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
