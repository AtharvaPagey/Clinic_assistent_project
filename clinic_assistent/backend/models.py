from pydantic import BaseModel, EmailStr
from typing import Optional

class UserBase(BaseModel):
    email: EmailStr
    full_name: Optional[str] = None

class UserCreate(UserBase):
    password: str

class UserInDB(UserBase):
    hashed_password: str

class UserResponse(UserBase):
    id: str

class Token(BaseModel):
    token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None

class PredictionRequest(BaseModel):
    symptoms: list[str]
