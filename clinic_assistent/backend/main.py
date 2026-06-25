from fastapi import FastAPI, HTTPException, File, UploadFile, Query
from fastapi.middleware.cors import CORSMiddleware
import json
from main_pipeline import run_med_pipeline, run_report_pipeline
from models.auth import (
    PredictionRequest,
)
from core.database import get_collection
from routers.doctors import router as doctor_router
from routers.patients import router as patient_router
from routers.auth import router as auth_router
from routers import auth

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ML"))
from intake_pipeline.symptomSuggestor import suggest_symptoms
import os
import tempfile
import shutil

app = FastAPI(title="Symptom-to-Disease Predictor API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/api/auth", tags=["Auth"])
app.include_router(doctor_router, prefix="/api/doctor", tags=["Doctor"])
app.include_router(patient_router, prefix="/api/patient", tags=["Patient"])
app.include_router(auth.router, prefix="/api", tags=["Authentication"])


@app.get("/")
def read_root():
    return {"message": "Welcome to Symptoms-to-Disease Predictor API"}


@app.post("/api/predict")
def predict_disease(request: PredictionRequest):
    symptoms = request.symptoms
    results = run_med_pipeline(symptoms)
    if "error" in results:
        raise HTTPException(
            status_code=500, detail=results.get("details", results["error"])
        )
    return results


@app.get("/api/suggest-symptoms")
async def suggest_symptoms_endpoint(q: str = Query(..., min_length=1)):
    """
    Query param:  q  — partial symptom text typed by the user (min 1 char,
                       frontend only calls this after 5 chars are typed).
    Returns:      { "suggestions": ["Symptom A", "Symptom B", ...] }
    """
    try:
        collection = get_collection("symptoms")
        print("DB:", collection.database.name, "| Collection:", collection.name)

        suggestions = await suggest_symptoms(collection, q)
        return {"suggestions": suggestions}
    except Exception as e:
        print(f"[suggest-symptoms] Error: {e}")
        return {"suggestions": []}


@app.post("/api/analyze-report")
async def analyze_report(file: UploadFile = File(...)):
    temp_path = None

    try:
        allowed_ext = {".pdf", ".png", ".jpg", ".jpeg"}
        ext = os.path.splitext(file.filename)[1].lower()

        if ext not in allowed_ext:
            raise HTTPException(
                status_code=400, detail="Only PDF, PNG, JPG, JPEG files are allowed"
            )

        # Create temp file with correct extension
        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
            shutil.copyfileobj(file.file, tmp)
            temp_path = tmp.name

        result = run_report_pipeline(temp_path)

        print("API RESPONSE:", json.dumps(result, indent=2))

        return result

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
