"""User, Role, Permission, and Audit Log Pydantic schemas."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import OrmSchema


class PermissionRead(OrmSchema):
    id: int
    code: str
    module: str
    action: str
    description: str


class RoleBase(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: Optional[str] = Field(default=None, max_length=255)
    is_active: bool = True


class RoleCreate(RoleBase):
    slug: str = Field(min_length=2, max_length=64, pattern=r"^[a-z][a-z0-9_]*$")
    permission_codes: List[str] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    description: Optional[str] = Field(default=None, max_length=255)
    is_active: Optional[bool] = None


class RolePermissionsUpdate(BaseModel):
    permission_codes: List[str]


class RoleRead(OrmSchema):
    id: int
    organization_id: int
    slug: str
    name: str
    description: Optional[str]
    is_system: bool
    is_active: bool
    permissions: List[str] = Field(default_factory=list)


class UserRoleAssignment(BaseModel):
    role_id: int
    property_id: Optional[int] = None
    branch_id: Optional[int] = None


class UserCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    phone: Optional[str] = Field(default=None, max_length=30)
    employee_code: Optional[str] = Field(default=None, max_length=32)
    default_property_id: Optional[int] = None
    default_branch_id: Optional[int] = None
    is_active: bool = True
    role_assignments: List[UserRoleAssignment] = Field(default_factory=list)


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    phone: Optional[str] = Field(default=None, max_length=30)
    employee_code: Optional[str] = Field(default=None, max_length=32)
    default_property_id: Optional[int] = None
    default_branch_id: Optional[int] = None
    is_active: Optional[bool] = None
    unlock_account: bool = False
    role_assignments: Optional[List[UserRoleAssignment]] = None


class UserRead(OrmSchema):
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
    failed_login_attempts: int
    locked_until: Optional[datetime]
    last_login_at: Optional[datetime]
    roles: List[str] = Field(default_factory=list)
    created_at: datetime


class AuditLogRead(OrmSchema):
    id: int
    organization_id: int
    property_id: Optional[int]
    user_id: Optional[int]
    action: str
    entity_type: str
    entity_id: str
    before_state: Optional[Dict[str, Any]]
    after_state: Optional[Dict[str, Any]]
    reason: Optional[str]
    ip_address: Optional[str]
    request_id: Optional[str]
    created_at: datetime
