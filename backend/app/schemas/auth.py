"""Authentication and session Pydantic schemas."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import OrmSchema


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: Optional[str] = None


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class TokenPairResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in_seconds: int


class AuthMeResponse(OrmSchema):
    id: int
    organization_id: int
    default_property_id: Optional[int]
    default_branch_id: Optional[int]
    employee_code: Optional[str]
    full_name: str
    email: EmailStr
    phone: Optional[str]
    is_active: bool
    is_super_admin: bool
    last_login_at: Optional[datetime]
    roles: List[str]
    permissions: List[str]
