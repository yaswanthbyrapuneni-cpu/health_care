from datetime import datetime, timedelta
import json

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import desc
from sqlalchemy.orm import Session

from backend.database.db import AuditLog, ConsentRecord, PatientRecord, get_db
from backend.crypto import encrypt_text
from backend.security import CurrentUser, audit, get_current_user, require_role

router = APIRouter(prefix="/api/compliance", tags=["compliance"])


class ConsentInput(BaseModel):
    patient_id: str
    purpose: str = "screening-and-referral"
    granted_by: str | None = None
    consent_text: str | None = None
    days_valid: int = 180


@router.post("/consents")
def create_consent(data: ConsentInput, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    consent = ConsentRecord(
        patient_id=data.patient_id,
        purpose=data.purpose,
        granted_by=data.granted_by or user.name,
        consent_text=data.consent_text or "Consent granted for AI screening, local record storage, referral, and government health record sync.",
        expires_at=datetime.utcnow() + timedelta(days=data.days_valid),
    )
    db.add(consent)
    audit(db, "consent_created", user, resource_type="consent", resource_id=consent.id, details=json.dumps({"patient_id": data.patient_id}))
    db.commit()
    db.refresh(consent)
    return {
        "id": consent.id,
        "patient_id": consent.patient_id,
        "purpose": consent.purpose,
        "status": consent.status,
        "expires_at": consent.expires_at.isoformat() if consent.expires_at else None,
    }


@router.get("/consents/{patient_id}")
def list_consents(patient_id: str, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    rows = db.query(ConsentRecord).filter(ConsentRecord.patient_id == patient_id).order_by(desc(ConsentRecord.created_at)).all()
    audit(db, "consent_viewed", user, resource_type="patient", resource_id=patient_id)
    db.commit()
    return [
        {
            "id": r.id,
            "purpose": r.purpose,
            "status": r.status,
            "granted_by": r.granted_by,
            "expires_at": r.expires_at.isoformat() if r.expires_at else None,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.get("/audit")
def audit_logs(limit: int = 100, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    require_role(user, "ADMIN")
    rows = db.query(AuditLog).order_by(desc(AuditLog.created_at)).limit(limit).all()
    return [
        {
            "id": r.id,
            "actor_role": r.actor_role,
            "action": r.action,
            "resource_type": r.resource_type,
            "resource_id": r.resource_id,
            "details": r.details,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.get("/dpdp-status")
def dpdp_status(user: CurrentUser = Depends(get_current_user)):
    return {
        "status": "implemented-poc",
        "controls": [
            {"name": "Authenticated access", "state": "active"},
            {"name": "Server-side role checks", "state": "active"},
            {"name": "Consent capture", "state": "active"},
            {"name": "Audit logging", "state": "active"},
            {"name": "Patient pseudonymization", "state": "active"},
            {"name": "Local government-node storage", "state": "active"},
            {"name": "Encryption at rest", "state": "requires deployment configuration"},
        ],
    }


@router.get("/patient-data/{patient_id}")
def export_patient_data(patient_id: str, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    require_role(user, "DOCTOR", "ADMIN")
    records = db.query(PatientRecord).filter(PatientRecord.patient_id == patient_id).all()
    consents = db.query(ConsentRecord).filter(ConsentRecord.patient_id == patient_id).all()
    payload = {
        "patient_id": patient_id,
        "records": [
            {
                "id": r.id,
                "visit_date": r.visit_date.isoformat() if r.visit_date else None,
                "predicted_disease": r.predicted_disease,
                "risk_level": r.risk_level,
                "confidence": r.confidence,
            }
            for r in records
        ],
        "consents": [{"id": c.id, "purpose": c.purpose, "status": c.status} for c in consents],
    }
    audit(db, "patient_data_exported", user, resource_type="patient", resource_id=patient_id)
    db.commit()
    return {"payload": payload, "encrypted_payload": encrypt_text(json.dumps(payload))}


@router.delete("/patient-data/{patient_id}")
def delete_patient_data(patient_id: str, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    require_role(user, "ADMIN")
    records = db.query(PatientRecord).filter(PatientRecord.patient_id == patient_id).all()
    consents = db.query(ConsentRecord).filter(ConsentRecord.patient_id == patient_id).all()
    count = len(records) + len(consents)
    for row in records + consents:
        db.delete(row)
    audit(db, "patient_data_deleted", user, resource_type="patient", resource_id=patient_id, details=json.dumps({"deleted_rows": count}))
    db.commit()
    return {"status": "deleted", "patient_id": patient_id, "deleted_rows": count}


@router.post("/retention/purge")
def purge_expired(days: int = 365, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    require_role(user, "ADMIN")
    cutoff = datetime.utcnow() - timedelta(days=days)
    rows = db.query(PatientRecord).filter(PatientRecord.created_at < cutoff).all()
    for row in rows:
        db.delete(row)
    audit(db, "retention_purge", user, resource_type="patient_record", details=json.dumps({"cutoff": cutoff.isoformat(), "deleted": len(rows)}))
    db.commit()
    return {"status": "completed", "cutoff": cutoff.isoformat(), "deleted_records": len(rows)}
