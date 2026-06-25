from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse

from dependencies.auth import get_current_patient
from core.database import get_collection
from models.doctor import DoctorListResponse

router = APIRouter()


@router.get("/doctors", response_model=DoctorListResponse)
async def get_doctors(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    current_patient=Depends(get_current_patient),
):
    try:
        doctors_collection = get_collection("doctors")
        skip = (page - 1) * limit
        total = await doctors_collection.count_documents({})
        cursor = doctors_collection.find({}).skip(skip).limit(limit)
        data = []
        async for doc in cursor:
            doc["id"] = str(doc["_id"])
            doc.pop("hashed_password", None)
            del doc["_id"]
            data.append(doc)
        return {
            "page": page,
            "limit": limit,
            "total": total,
            "pages": (total + limit - 1) // limit,
            "results": data,
        }
    except Exception as e:
        return JSONResponse(
            {"error": "failed to fetch doctors", "details": str(e)}, status_code=500
        )
