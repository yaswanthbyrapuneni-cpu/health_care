from datetime import datetime, timedelta
import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import desc
from sqlalchemy.orm import Session

from backend.database.db import Referral, get_db
from backend.integrations import esanjeevani_create_appointment
from backend.security import CurrentUser, audit, get_current_user

router = APIRouter(prefix="/api/referrals", tags=["referrals"])


class ReferralInput(BaseModel):
    patient_record_id: str | None = None
    patient_id: str
    risk_level: str
    condition: str
    facility_name: str
    facility_type: str = "PHC"
    service_needed: str = "Clinical review"
    telemedicine_channel: str = "eSanjeevani"
    notes: str | None = None


def _can_access_referral(user: CurrentUser, referral: Referral) -> bool:
    if user.role in {"DOCTOR", "ADMIN"}:
        return True
    facility = (user.facility or "").lower()
    return bool(facility and referral.facility_name and facility in referral.facility_name.lower())


@router.post("/")
def create_referral(data: ReferralInput, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    delay_hours = 1 if data.risk_level == "High" else 24
    referral = Referral(
        patient_record_id=data.patient_record_id,
        patient_id=data.patient_id,
        risk_level=data.risk_level,
        condition=data.condition,
        facility_name=data.facility_name,
        facility_type=data.facility_type,
        service_needed=data.service_needed,
        telemedicine_channel=data.telemedicine_channel,
        appointment_time=datetime.utcnow() + timedelta(hours=delay_hours),
        notes=data.notes,
    )
    db.add(referral)
    audit(db, "referral_created", user, resource_type="referral", resource_id=referral.id, details=json.dumps({"risk_level": data.risk_level}))
    db.commit()
    db.refresh(referral)
    return _to_dict(referral)


@router.post("/{referral_id}/sync-telemedicine")
def sync_telemedicine(referral_id: str, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    referral = db.query(Referral).filter(Referral.id == referral_id).first()
    if not referral:
        raise HTTPException(status_code=404, detail="Referral not found")
    if not _can_access_referral(user, referral):
        raise HTTPException(status_code=403, detail="Referral outside assigned scope")
    result = esanjeevani_create_appointment(_to_dict(referral))
    referral.status = "teleconsult_queued"
    audit(db, "teleconsult_queued", user, resource_type="referral", resource_id=referral.id, details=json.dumps(result))
    db.commit()
    return {
        "status": "teleconsult_queued",
        "message": "Teleconsult request queued for Medical Officer review.",
        "external_sync": result["status"],
    }


@router.get("/")
def list_referrals(limit: int = 100, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    query = db.query(Referral)
    if user.role == "CHW" and user.facility:
        query = query.filter(Referral.facility_name.ilike(f"%{user.facility}%"))
    rows = query.order_by(desc(Referral.created_at)).limit(limit).all()
    return [_to_dict(r) for r in rows]


@router.patch("/{referral_id}/status")
def update_status(referral_id: str, status: str, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    referral = db.query(Referral).filter(Referral.id == referral_id).first()
    if not referral:
        raise HTTPException(status_code=404, detail="Referral not found")
    if not _can_access_referral(user, referral):
        raise HTTPException(status_code=403, detail="Referral outside assigned scope")
    referral.status = status
    audit(db, "referral_status_updated", user, resource_type="referral", resource_id=referral.id, details=json.dumps({"status": status}))
    db.commit()
    db.refresh(referral)
    return _to_dict(referral)


def _to_dict(r: Referral) -> dict:
    return {
        "id": r.id,
        "patient_record_id": r.patient_record_id,
        "patient_id": r.patient_id,
        "risk_level": r.risk_level,
        "condition": r.condition,
        "facility_name": r.facility_name,
        "facility_type": r.facility_type,
        "service_needed": r.service_needed,
        "status": r.status,
        "telemedicine_channel": r.telemedicine_channel,
        "appointment_time": r.appointment_time.isoformat() if r.appointment_time else None,
        "notes": r.notes,
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }
