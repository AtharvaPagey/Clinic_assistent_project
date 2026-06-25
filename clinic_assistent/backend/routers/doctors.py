from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from bson import ObjectId

from dependencies.auth import get_current_doctor
from core.database import get_collection

router = APIRouter()


@router.get("/results")
async def get_results(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    current_doctor=Depends(get_current_doctor),
):
    try:
        results_collection = get_collection("results")
        doctor_id = current_doctor.get("id")

        skip = (page - 1) * limit
        total = await results_collection.count_documents({"doctor_id": doctor_id})

        cursor = (
            results_collection.find({"doctor_id": doctor_id})
            .sort("created_at", -1)
            .skip(skip)
            .limit(limit)
        )

        data = []
        async for doc in cursor:
            doc["id"] = str(doc["_id"])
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
        return JSONResponse({"error": "getting results failed", "details": e})


@router.delete("/results/{result_id}")
async def complete_results(result_id: str, current_doctor=Depends(get_current_doctor)):
    try:
        results_collectioon = get_collection("results")
        doctor_id = current_doctor["id"]
        result = await results_collectioon.find_one({"_id": ObjectId(result_id)})
        if not result:
            raise HTTPException(status_code=404, detail="Result not found!")
        if result["doctor_id"] != doctor_id:
            raise HTTPException(
                status_code=403, detail="Not allowed to deleting current result"
            )
        await results_collectioon.delete_one({"result_id": result_id})
        return JSONResponse(
            {"message": "Result deleted successfully!"}, status_code=200
        )
    except HTTPException:
        raise
    except Exception as e:
        return JSONResponse(
            {
                "error": f"deleting result failed {result_id}",
                "doctor_id": current_doctor["id"],
            },
            status_code=500,
        )
