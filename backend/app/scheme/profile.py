from pydantic import ConfigDict, Field, model_validator

from app.scheme.base import Name, Schema, StrongPassword


class ProfileUpdate(Schema):
    name: Name


class PasswordChange(Schema):
    model_config = ConfigDict(str_strip_whitespace=False)

    current: str = Field(min_length=1, max_length=128)
    password: StrongPassword
    confirm: str

    @model_validator(mode="after")
    def passwords_match(self):
        if self.password != self.confirm:
            raise ValueError("passwordMismatch")
        return self
