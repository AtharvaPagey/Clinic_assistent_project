from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


class ResultResponse(BaseModel):
    id: Optional[str] = None

    doctor_id: str
    patient_id: str

    symptoms: List[str] = Field(default_factory=list)
    findings: List[str] = Field(default_factory=list)

    diseases: Dict[str, Any] = Field(default_factory=dict)

    status: str = "pending"

    created_at: datetime = Field(default_factory=datetime.utcnow)
