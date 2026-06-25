from pydantic import BaseModel, EmailStr
from typing import Optional, Literal


class SignupRequest(BaseModel):
    email: EmailStr
    password: str
    full_name: str
    role: Literal["doctor", "patient"]


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    role: Literal["doctor", "patient"]


class Token(BaseModel):
    token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    email: Optional[str] = None
    role: Optional[Literal["doctor", "patient"]] = None
    user_id: Optional[str] = None
    session_key: Optional[str] = None


class UserBase(BaseModel):
    email: EmailStr
    full_name: Optional[str] = None


class UserCreate(UserBase):
    password: str


class PredictionRequest(BaseModel):
    symptoms: list[str]
