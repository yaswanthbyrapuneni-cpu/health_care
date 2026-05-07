from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from typing import Optional
import json
from sqlalchemy.orm import Session

from backend.ml.predict import predict_disease
from backend.database.db import get_db, PatientRecord
from backend.crypto import encrypt_text
from backend.security import CurrentUser, get_current_user, require_role

router = APIRouter(prefix="/api/predict", tags=["prediction"])


class VitalsInput(BaseModel):
    patient_id: Optional[str] = "ANON"
    age: float = Field(..., ge=0, le=120)
    gender: str = Field(..., pattern="^[MmFf]$")
    temperature: float = Field(default=98.6, ge=90, le=110)
    pulse: float = Field(default=75, ge=30, le=200)
    respiratory_rate: float = Field(default=16, ge=8, le=60)
    systole: float = Field(default=120, ge=60, le=250)
    diastole: float = Field(default=80, ge=30, le=150)
    spo2: float = Field(default=98, ge=0, le=100)
    rbs: float = Field(default=100, ge=0, le=600)
    height: float = Field(default=160, ge=50, le=220)
    weight: float = Field(default=60, ge=3, le=200)
    bmi: Optional[float] = None
    type: str = Field(default="PHC")
    district: Optional[str] = None
    mandal: Optional[str] = None
    facility_name: Optional[str] = None


@router.post("/assess")
def assess_patient(data: VitalsInput, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    require_role(user, "CHW", "DOCTOR")
    # Auto-calculate BMI if not provided
    if data.bmi is None and data.height > 0:
        data.bmi = round(data.weight / ((data.height / 100) ** 2), 2)

    patient_dict = data.model_dump()

    try:
        result = predict_disease(patient_dict)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Prediction failed: {str(e)}")

    # Save to local SQLite (offline-first)
    record = PatientRecord(
        patient_id=data.patient_id,
        age=data.age,
        gender=data.gender,
        district=data.district,
        mandal=data.mandal,
        facility_name=data.facility_name,
        temperature=data.temperature,
        pulse=data.pulse,
        respiratory_rate=data.respiratory_rate,
        systole=data.systole,
        diastole=data.diastole,
        spo2=data.spo2,
        rbs=data.rbs,
        height=data.height,
        weight=data.weight,
        bmi=data.bmi,
        predicted_disease=result["predicted_disease"],
        confidence=result["confidence"],
        risk_level=result["risk_level"],
        recommended_tests=json.dumps(result["recommended_tests"]),
        encrypted_snapshot=encrypt_text(json.dumps({"input": patient_dict, "result": result}, default=str)),
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return {**result, "record_id": record.id}
