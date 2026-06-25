import uuid
from fastapi import APIRouter, HTTPException, Depends
from models.auth import SignupRequest, LoginRequest, Token
from core.database import get_collection
from core.auth_utils import get_password_hash, verify_password, create_access_token

router = APIRouter()

@router.post("/signup")
async def signup(user: SignupRequest):
    collection = get_collection("doctors" if user.role == "doctor" else "patients")
    existing = await collection.find_one({"email": user.email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    user_dict = user.model_dump()
    user_dict["hashed_password"] = get_password_hash(user_dict.pop("password"))
    
    result = await collection.insert_one(user_dict)
    return {"message": "User created", "id": str(result.inserted_id)}

@router.post("/login", response_model=Token)
async def login(data: LoginRequest):
    collection = get_collection("doctors" if data.role == "doctor" else "patients")
    user = await collection.find_one({"email": data.email})

    if not user or not verify_password(data.password, user["hashed_password"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    session_key = str(uuid.uuid4())
    
    await collection.update_one(
        {"_id": user["_id"]}, 
        {"$set": {"current_session_key": session_key}}
    )

    access_token = create_access_token(
        data={
            "sub": user["email"], 
            "role": data.role, 
            "session_key": session_key
        }
    )

    return {"token": access_token, "token_type": "bearer"}