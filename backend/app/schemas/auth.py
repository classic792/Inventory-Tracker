from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role_name: str
    can_approve_adjustments: bool
    can_edit_master_data: bool


class SupervisorPinRequest(BaseModel):
    supervisor_id: int
    pin: str = Field(min_length=1, max_length=64)


class SupervisorPinResponse(BaseModel):
    supervisor_id: int
