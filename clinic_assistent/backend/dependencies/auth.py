from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt

from core.database import get_collection
from models.auth import TokenData

import os
from dotenv import load_dotenv

load_dotenv()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/login")


async def get_current_doctor(token: str = Depends((oauth2_scheme))):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(
            token, os.getenv("SECRET_KEY"), algorithms=[os.getenv("ALGORITHM")]
        )
        email: str | None = payload.get("sub")
        role: str | None = payload.get("role")

        if email is None or role != "doctor":
            raise credentials_exception

        token_data = TokenData(email=email, role=role)
    except JWTError:
        raise credentials_exception

    doctors = get_collection("doctors")
    doctor = await doctors.find_one({"email": token_data.email})
    if doctor is None:
        raise credentials_exception

    doctor["id"] = str(doctor["_id"])
    return doctor


async def get_current_patient(token: str = Depends(oauth2_scheme)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(
            token, os.getenv("SECRET_KEY"), algorithms=[os.getenv("ALGORITHM")]
        )
        email: str | None = payload.get("sub")
        role: str | None = payload.get("role")

        if email is None or role != "patient":
            raise credentials_exception

        token_data = TokenData(email=email, role=role)
    except JWTError:
        raise credentials_exception

    patients = get_collection("patients")
    patient = await patients.find_one({"email": token_data.email})
    if patient is None:
        raise credentials_exception

    patient["id"] = str(patient["_id"])
    return patient
