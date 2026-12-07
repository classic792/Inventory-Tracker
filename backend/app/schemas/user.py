from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserBase(BaseModel):
    full_name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    role_id: int
    phone_number: str | None = None
    is_active: bool = True


class UserCreate(UserBase):
    password: str = Field(min_length=8)


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    email: EmailStr | None = None
    role_id: int | None = None
    phone_number: str | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8)


class SupervisorPinUpdate(BaseModel):
    supervisor_pin: str = Field(min_length=4, max_length=64)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role_id: int
    role_name: str
    full_name: str
    email: EmailStr
    phone_number: str | None
    is_active: bool
    created_at: datetime
