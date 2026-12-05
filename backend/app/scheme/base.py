import re
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field


def lower(value: str) -> str:
    return value.lower()


def is_strong_password(value: str) -> bool:
    return 8 <= len(value) <= 128 and all(re.search(pattern, value) for pattern in ("[a-z]", "[A-Z]", r"\d"))


def strong_password(value: str) -> str:
    if not is_strong_password(value):
        raise ValueError("passwordWeak")
    return value


Email = Annotated[EmailStr, Field(max_length=254), AfterValidator(lower)]
StrongPassword = Annotated[str, AfterValidator(strong_password)]
Name = Annotated[str, Field(min_length=2, max_length=80)]


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Response(BaseModel):
    model_config = ConfigDict(from_attributes=True)
