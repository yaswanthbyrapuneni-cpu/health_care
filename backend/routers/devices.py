import json
from pathlib import Path

from fastapi import APIRouter, Depends, File, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import desc
from sqlalchemy.orm import Session

from backend.database.db import DeviceReading, get_db
from backend.security import CurrentUser, audit, get_current_user

router = APIRouter(prefix="/api/devices", tags=["devices"])
UPLOAD_DIR = Path(__file__).resolve().parents[2] / "uploads" / "device_images"


class DeviceReadingInput(BaseModel):
    patient_id: str
    device_id: str = "SIM-KIT-001"
    device_type: str = "portable-vitals-kit"
    source: str = "simulated-bluetooth"
    readings: dict = Field(default_factory=dict)
    quality_score: float = Field(default=0.95, ge=0, le=1)


@router.post("/readings")
def capture_reading(data: DeviceReadingInput, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    row = DeviceReading(
        patient_id=data.patient_id,
        device_id=data.device_id,
        device_type=data.device_type,
        source=data.source,
        readings=json.dumps(data.readings),
        quality_score=data.quality_score,
    )
    db.add(row)
    audit(db, "device_reading_captured", user, resource_type="device_reading", resource_id=row.id)
    db.commit()
    db.refresh(row)
    return {
        "id": row.id,
        "patient_id": row.patient_id,
        "device_id": row.device_id,
        "device_type": row.device_type,
        "quality_score": row.quality_score,
        "readings": json.loads(row.readings),
        "captured_at": row.captured_at.isoformat() if row.captured_at else None,
    }


@router.get("/readings/{patient_id}")
def list_readings(patient_id: str, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    rows = db.query(DeviceReading).filter(DeviceReading.patient_id == patient_id).order_by(desc(DeviceReading.created_at)).all()
    return [
        {
            "id": r.id,
            "device_id": r.device_id,
            "device_type": r.device_type,
            "source": r.source,
            "quality_score": r.quality_score,
            "readings": json.loads(r.readings),
            "captured_at": r.captured_at.isoformat() if r.captured_at else None,
        }
        for r in rows
    ]


@router.get("/supported")
def supported_devices(user: CurrentUser = Depends(get_current_user)):
    return [
        {"type": "bp-monitor", "readings": ["systole", "diastole", "pulse"], "mode": "bluetooth-or-manual"},
        {"type": "glucometer", "readings": ["rbs"], "mode": "bluetooth-or-manual"},
        {"type": "pulse-oximeter", "readings": ["spo2", "pulse"], "mode": "bluetooth-or-manual"},
        {"type": "digital-thermometer", "readings": ["temperature"], "mode": "bluetooth-or-manual"},
        {"type": "haemoglobin-meter", "readings": ["haemoglobin"], "mode": "csv-or-manual"},
        {"type": "eye-screening-camera", "readings": ["image_reference"], "mode": "image-upload-ready"},
    ]


@router.post("/eye-screening/upload")
async def upload_eye_screening(
    patient_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    suffix = Path(file.filename or "eye.jpg").suffix.lower() or ".jpg"
    safe_name = f"{patient_id}_{__import__('uuid').uuid.uuid4().hex}{suffix}"
    target = UPLOAD_DIR / safe_name
    content = await file.read()
    target.write_bytes(content)
    row = DeviceReading(
        patient_id=patient_id,
        device_id="camera-upload",
        device_type="eye-screening-camera",
        source="image-upload",
        readings=json.dumps({"image_reference": str(target), "file_size": len(content), "screening_status": "queued_for_ai_review"}),
        quality_score=0.8,
    )
    db.add(row)
    audit(db, "eye_screening_image_uploaded", user, resource_type="device_reading", resource_id=row.id)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "patient_id": patient_id, "image_reference": str(target), "status": "queued_for_ai_review"}
