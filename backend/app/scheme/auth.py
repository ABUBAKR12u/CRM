from datetime import datetime
from typing import Literal

from pydantic import ConfigDict, Field, model_validator

from app.model.memberships import Role
from app.scheme.base import Email, Name, Response, Schema, StrongPassword

Locale = Literal["uz", "ru", "en"]


class Register(Schema):
    name: Name
    email: Email
    password: StrongPassword
    organization_name: str = Field(min_length=2, max_length=120)


class RefreshToken(Schema):
    refresh_token: str = Field(min_length=10, max_length=2048)


class TokenResponse(Response):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class SwitchOrganization(Schema):
    organization_id: int


class ForgotPassword(Schema):
    email: Email
    locale: Locale = "uz"


class ForgotPasswordResponse(Response):
    msg: str
    reset_token: str | None = None


class ResetPassword(Schema):
    model_config = ConfigDict(str_strip_whitespace=False)

    token: str = Field(min_length=10, max_length=256)
    password: StrongPassword
    confirm: str

    @model_validator(mode="after")
    def passwords_match(self):
        if self.password != self.confirm:
            raise ValueError("passwordMismatch")
        return self


class UserShort(Response):
    id: int
    name: str
    email: str


class MyOrganization(Response):
    id: int
    name: str
    slug: str
    role: Role


class MyMembership(Response):
    branch_id: int | None
    department_id: int | None
    dept: str
    manager_id: int | None
    manager_name: str | None = None


class MeResponse(Response):
    user: UserShort
    organization: MyOrganization | None
    organizations: list[MyOrganization]
    membership: MyMembership | None = None


class SessionResponse(Response):
    id: int
    ip: str
    device_type: str
    os: str
    browser: str
    created_at: datetime
    last_used_at: datetime
    expires_at: datetime
    current: bool = False
