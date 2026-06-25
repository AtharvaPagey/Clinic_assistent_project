from pydantic import BaseModel, EmailStr
from typing import Optional, List


class DoctorCreate(BaseModel):
    email: EmailStr
    full_name: str
    password: str
    specialization: Optional[str] = None


class DoctorInDB(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    hashed_password: str
    specialization: Optional[str] = None


class DoctorResponse(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    specialization: Optional[str] = None


class DoctorListResponse(BaseModel):
    page: int
    limit: int
    total: int
    pages: int
    results: List[DoctorResponse]
