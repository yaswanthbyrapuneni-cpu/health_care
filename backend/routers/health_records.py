import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database.db import HealthRecordExport, PatientRecord, get_db
from backend.integrations import abdm_sync_bundle
from backend.security import CurrentUser, audit, get_current_user, require_role

router = APIRouter(prefix="/api/health-records", tags=["health-records"])


@router.post("/{record_id}/export")
def export_record(record_id: str, destination: str = "local-government-node", db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    require_role(user, "DOCTOR", "ADMIN")
    record = db.query(PatientRecord).filter(PatientRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Record not found")
    payload = _fhir_like_payload(record)
    export = HealthRecordExport(
        patient_record_id=record.id,
        patient_id=record.patient_id,
        destination=destination,
        payload=json.dumps(payload),
        status="ready",
    )
    record.synced = 1
    db.add(export)
    audit(db, "health_record_exported", user, resource_type="patient_record", resource_id=record.id)
    db.commit()
    db.refresh(export)
    return {
        "id": export.id,
        "standard": export.standard,
        "destination": export.destination,
        "status": export.status,
        "payload": payload,
        "created_at": export.created_at.isoformat() if export.created_at else None,
    }


@router.get("/{record_id}/fhir")
def get_fhir_record(record_id: str, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    require_role(user, "DOCTOR", "ADMIN")
    record = db.query(PatientRecord).filter(PatientRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Record not found")
    return _fhir_like_payload(record)


@router.post("/{record_id}/sync-abdm")
def sync_abdm(record_id: str, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    require_role(user, "DOCTOR", "ADMIN")
    record = db.query(PatientRecord).filter(PatientRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Record not found")
    bundle = _fhir_like_payload(record)
    result = abdm_sync_bundle(bundle, record.patient_id)
    export = HealthRecordExport(
        patient_record_id=record.id,
        patient_id=record.patient_id,
        destination="ABDM/ABHA",
        payload=json.dumps({"bundle": bundle, "sync_result": result}),
        status=result["status"],
    )
    db.add(export)
    audit(db, "abdm_sync_requested", user, resource_type="patient_record", resource_id=record.id, details=json.dumps(result))
    db.commit()
    return result


def _fhir_like_payload(r: PatientRecord) -> dict:
    observations = [
        ("body-temperature", "Temperature", r.temperature, "degF"),
        ("heart-rate", "Pulse", r.pulse, "beats/min"),
        ("respiratory-rate", "Respiratory rate", r.respiratory_rate, "breaths/min"),
        ("oxygen-saturation", "SpO2", r.spo2, "%"),
        ("random-blood-sugar", "Random blood sugar", r.rbs, "mg/dL"),
        ("body-mass-index", "BMI", r.bmi, "kg/m2"),
    ]
    if r.systole and r.diastole:
        observations.append(("blood-pressure", "Blood pressure", f"{r.systole}/{r.diastole}", "mmHg"))
    return {
        "resourceType": "Bundle",
        "type": "collection",
        "identifier": {"system": "AarogyaAI", "value": r.id},
        "patient": {
            "identifier": r.patient_id,
            "gender": r.gender,
            "age": r.age,
            "district": r.district,
            "facility": r.facility_name,
        },
        "condition": {
            "code": r.predicted_disease,
            "riskLevel": r.risk_level,
            "confidence": r.confidence,
        },
        "observations": [
            {"code": code, "display": label, "value": value, "unit": unit}
            for code, label, value, unit in observations
            if value is not None
        ],
        "recommendedTests": json.loads(r.recommended_tests) if r.recommended_tests else [],
        "generatedAt": r.created_at.isoformat() if r.created_at else None,
    }
