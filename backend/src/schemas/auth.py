import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class RegisterIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    age_confirmed_18: bool
    accept_terms: bool

    @field_validator("age_confirmed_18")
    @classmethod
    def _adult(cls, v: bool) -> bool:
        if not v:
            raise ValueError("O SmartCosmos é para maiores de 18 anos.")
        return v

    @field_validator("accept_terms")
    @classmethod
    def _terms(cls, v: bool) -> bool:
        if not v:
            raise ValueError("É preciso aceitar os termos de uso.")
        return v

    @field_validator("password")
    @classmethod
    def _strong(cls, v: str) -> str:
        if v.isdigit() or v.isalpha():
            raise ValueError("Use letras e números na senha.")
        return v


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class MeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: str
    is_superadmin: bool
    locale: str
    plan_code: str
    plan_name: str
