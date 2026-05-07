from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.database.db import PatientRecord, Referral, get_db
from backend.routers.analytics import _get_df
from backend.routers.facilities import recommend_facilities
from backend.security import CurrentUser, audit, get_current_user

router = APIRouter(prefix="/api/copilot", tags=["copilot"])


class CopilotMessage(BaseModel):
    role: str
    content: str


class CopilotRequest(BaseModel):
    message: str
    history: list[CopilotMessage] = Field(default_factory=list)
    context: dict[str, Any] = Field(default_factory=dict)


def _latest_patient(db: Session, user: CurrentUser, context: dict[str, Any]) -> PatientRecord | None:
    record_id = context.get("record_id")
    if record_id:
        row = db.query(PatientRecord).filter(PatientRecord.id == record_id).first()
        if row:
            if not _can_access_patient(user, row):
                raise HTTPException(status_code=403, detail="Patient record outside assigned scope")
            return row
    query = db.query(PatientRecord).order_by(PatientRecord.created_at.desc())
    if user.role == "CHW" and user.facility:
        query = query.filter(PatientRecord.facility_name.ilike(f"%{user.facility}%"))
    return query.first()


def _can_access_patient(user: CurrentUser, row: PatientRecord) -> bool:
    if user.role in {"DOCTOR", "ADMIN"}:
        return True
    facility = (user.facility or "").lower()
    if not facility:
        return False
    return bool(row.facility_name and facility in row.facility_name.lower())


def _can_access_referral(user: CurrentUser, referral: Referral) -> bool:
    if user.role in {"DOCTOR", "ADMIN"}:
        return True
    facility = (user.facility or "").lower()
    return bool(facility and referral.facility_name and facility in referral.facility_name.lower())


def _record_dict(row: PatientRecord | None) -> dict[str, Any] | None:
    if not row:
        return None
    return {
        "id": row.id,
        "patient_id": row.patient_id,
        "age": row.age,
        "gender": row.gender,
        "district": row.district,
        "mandal": row.mandal,
        "facility_name": row.facility_name,
        "temperature": row.temperature,
        "pulse": row.pulse,
        "respiratory_rate": row.respiratory_rate,
        "systole": row.systole,
        "diastole": row.diastole,
        "spo2": row.spo2,
        "rbs": row.rbs,
        "bmi": row.bmi,
        "predicted_disease": row.predicted_disease,
        "risk_level": row.risk_level,
        "confidence": row.confidence,
        "recommended_tests": json.loads(row.recommended_tests) if row.recommended_tests else [],
    }


def _intent(message: str) -> str:
    text = message.lower()
    if any(w in text for w in ["how many", "total", "count", "patients", "fever patients", "pending", "burden", "cases"]):
        return "analytics"
    if any(w in text for w in ["nearest", "nearby", "phc", "facility", "where", "free test", "rbs"]):
        return "facility"
    if any(w in text for w in ["refer", "referral"]):
        return "refer"
    if any(w in text for w in ["teleconsult", "telemedicine", "doctor queue", "queue"]):
        return "teleconsult"
    if any(w in text for w in ["why", "explain", "risk", "high risk"]):
        return "explain"
    if any(w in text for w in ["save", "cost", "expense", "money", "afford"]):
        return "cost"
    if any(w in text for w in ["district", "analytics", "camp", "trend", "policy"]):
        return "analytics"
    if any(w in text for w in ["family", "patient", "counsel", "simple"]):
        return "counsel"
    return "general"


def _analytics_answer(db: Session, user: CurrentUser, message: str) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
    text = message.lower()
    df = _get_df()
    total_patients = int(len(df["patient_id"].unique()))
    total_visits = int(len(df))
    disease_counts = df["disease_group"].value_counts().to_dict()
    fever_cases = int(disease_counts.get("Fever / Infection", 0))
    htn_cases = int((df["htn1_flag"] == 1).sum())
    diabetes_cases = int((df["dm_flag"] == 1).sum())
    respiratory_cases = int(disease_counts.get("Respiratory", 0))

    pending_query = db.query(Referral).filter(Referral.status != "completed")
    if user.role == "CHW" and user.facility:
        pending_query = pending_query.filter(Referral.facility_name.ilike(f"%{user.facility}%"))
    pending_referrals = pending_query.count()

    district_summary = []
    if "district" in text or "camp" in text or "where" in text:
        pivot = df.groupby(["district", "disease_group"]).size().reset_index(name="count")
        district_totals = pivot.groupby("district")["count"].sum().sort_values(ascending=False).head(5)
        for district, count in district_totals.items():
            diseases = pivot[pivot["district"] == district].sort_values("count", ascending=False).head(2)
            district_summary.append({
                "district": district,
                "total_cases": int(count),
                "top_conditions": [f"{r.disease_group}: {int(r.count)}" for r in diseases.itertuples()],
            })

    if "fever" in text:
        draft = f"Current dataset shows {fever_cases} fever/infection visits out of {total_visits} total visits across {total_patients} unique patients."
    elif "diabetes" in text:
        draft = f"Current screening flags show {diabetes_cases} diabetes-risk cases. Use RBS camp planning for high-volume PHCs."
    elif "hypertension" in text or "bp" in text:
        draft = f"Current screening flags show {htn_cases} hypertension-risk cases. BP monitoring camps should be prioritized where PHC load is high."
    elif "pending" in text or "referral" in text:
        draft = f"There are {pending_referrals} pending/non-completed referrals in the current queue."
    elif district_summary:
        top = district_summary[0]
        draft = (
            f"Top district by screened case load is {top['district']} with {top['total_cases']} visits. "
            f"Top conditions there: {', '.join(top['top_conditions'])}. Recommend a mobile screening camp in this district first."
        )
    else:
        draft = (
            f"Population snapshot: {total_patients} unique patients, {total_visits} visits, "
            f"{fever_cases} fever/infection visits, {htn_cases} hypertension flags, "
            f"{diabetes_cases} diabetes flags, {respiratory_cases} respiratory visits, and {pending_referrals} pending referrals."
        )

    cards = [{
        "type": "analytics",
        "data": {
            "total_patients": total_patients,
            "total_visits": total_visits,
            "fever_cases": fever_cases,
            "hypertension_cases": htn_cases,
            "diabetes_cases": diabetes_cases,
            "respiratory_cases": respiratory_cases,
            "pending_referrals": pending_referrals,
            "district_summary": district_summary,
        },
    }]
    actions = [
        {"label": "Open Analytics", "action": "navigate", "path": "/analytics"},
        {"label": "Open Population Health", "action": "navigate", "path": "/population"},
    ]
    return draft, cards, actions


def _explain_patient(patient: dict[str, Any] | None) -> str:
    if not patient:
        return "No patient is selected yet. Run an assessment or open a patient record, then ask me again."
    reasons = []
    if patient.get("systole") and patient.get("diastole") and (patient["systole"] >= 140 or patient["diastole"] >= 90):
        reasons.append(f"BP is {patient['systole']}/{patient['diastole']} mmHg")
    if patient.get("rbs") and patient["rbs"] >= 140:
        reasons.append(f"RBS is {patient['rbs']} mg/dL")
    if patient.get("temperature") and patient["temperature"] >= 99.5:
        reasons.append(f"temperature is {patient['temperature']} degF")
    if patient.get("spo2") and patient["spo2"] < 95:
        reasons.append(f"SpO2 is {patient['spo2']}%")
    reason_text = ", ".join(reasons) if reasons else "no critical vital flag is currently active"
    return (
        f"{patient['patient_id']} is screened as {patient.get('risk_level', 'unknown')} risk for "
        f"{patient.get('predicted_disease', 'review')}. Main reason: {reason_text}. "
        "This is screening support, not a confirmed diagnosis. Refer to PHC/doctor for confirmation; call 108 for chest pain, severe breathlessness, unconsciousness, stroke symptoms, or very low SpO2."
    )


def _facility_cards(patient: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not patient:
        return []
    test = (patient.get("recommended_tests") or [{}])[0]
    code = test.get("code") if isinstance(test, dict) else None
    return recommend_facilities(
        district=patient.get("district"),
        mandal=patient.get("mandal"),
        service=code,
        limit=3,
    )


def _create_referral(db: Session, patient: dict[str, Any], facility: dict[str, Any], user: CurrentUser) -> dict[str, Any]:
    referral = Referral(
        patient_record_id=patient.get("id"),
        patient_id=patient.get("patient_id"),
        risk_level=patient.get("risk_level"),
        condition=patient.get("predicted_disease"),
        facility_name=facility.get("facility_name"),
        facility_type=facility.get("type", "PHC"),
        service_needed=(patient.get("recommended_tests") or [{}])[0].get("name", "Clinical review"),
        telemedicine_channel="Local Medical Officer Queue",
        status="queued",
        notes="Created by Aarogya Copilot",
    )
    db.add(referral)
    audit(db, "copilot_referral_created", user, resource_type="referral", resource_id=referral.id)
    db.commit()
    db.refresh(referral)
    return {"id": referral.id, "status": referral.status, "facility_name": referral.facility_name}


def _groq_polish(message: str, context: dict[str, Any], draft: str) -> tuple[str, dict[str, Any]]:
    api_key = os.getenv("GROQ_API_KEY")
    model = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
    if not api_key:
        return draft, {"provider": "fallback", "used": False, "reason": "missing_groq_api_key"}
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are Aarogya Copilot for rural health screening in Andhra Pradesh. "
                    "Be concise, practical, safe, and never prescribe medicines. "
                    "Use the provided tool result; do not invent facilities or diagnoses."
                ),
            },
            {"role": "user", "content": json.dumps({"user_message": message, "context": context, "tool_result": draft})},
        ],
        "temperature": 0.2,
        "max_tokens": 450,
    }
    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "AarogyaAI-copilot/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as res:
            data = json.loads(res.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"], {
                "provider": "groq",
                "used": True,
                "model": data.get("model", model),
                "response_id": data.get("id"),
                "usage": data.get("usage", {}),
            }
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:300]
        return draft, {"provider": "fallback", "used": False, "reason": f"HTTPError {exc.code}", "detail": body}
    except (urllib.error.URLError, KeyError, TimeoutError, ValueError) as exc:
        return draft, {"provider": "fallback", "used": False, "reason": type(exc).__name__}


@router.post("/chat")
def chat(req: CopilotRequest, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    row = _latest_patient(db, user, req.context)
    patient = _record_dict(row)
    intent = _intent(req.message)
    cards: list[dict[str, Any]] = []
    actions: list[dict[str, Any]] = []

    if intent == "facility":
        facilities = _facility_cards(patient)
        cards = [{"type": "facility", "data": f} for f in facilities]
        draft = "I found the best low-cost facility options. Choose the nearest free PHC/UPHC with the required service."
        actions = [{"label": "Create referral to best facility", "action": "create_referral"}] if facilities else []
    elif intent == "refer":
        facilities = _facility_cards(patient)
        if patient and facilities:
            referral = _create_referral(db, patient, facilities[0], user)
            cards = [{"type": "referral", "data": referral}, {"type": "facility", "data": facilities[0]}]
            draft = f"Referral created to {referral['facility_name']}. Status: queued."
            actions = [{"label": "Queue teleconsult", "action": "queue_teleconsult", "referral_id": referral["id"]}]
        else:
            draft = "I need a selected patient and at least one recommended facility before I can create a referral."
    elif intent == "teleconsult":
        referral_id = req.context.get("referral_id")
        query = db.query(Referral)
        if referral_id:
            query = query.filter(Referral.id == referral_id)
        elif user.role == "CHW" and user.facility:
            query = query.filter(Referral.facility_name.ilike(f"%{user.facility}%"))
        referral = query.order_by(Referral.created_at.desc()).first()
        if referral:
            if not _can_access_referral(user, referral):
                raise HTTPException(status_code=403, detail="Referral outside assigned scope")
            referral.status = "teleconsult_queued"
            audit(db, "copilot_teleconsult_queued", user, resource_type="referral", resource_id=referral.id)
            db.commit()
            draft = f"Teleconsult queued for Medical Officer review. Referral: {referral.patient_id} to {referral.facility_name}."
            cards = [{"type": "referral", "data": {"id": referral.id, "status": referral.status, "facility_name": referral.facility_name}}]
        else:
            draft = "No referral is available yet. Create a referral first, then queue teleconsult."
    elif intent == "cost":
        tests = patient.get("recommended_tests", []) if patient else []
        total = sum(int(t.get("estimated_savings") or 0) for t in tests if isinstance(t, dict))
        draft = f"Estimated diagnostic savings at a government facility: INR {total}. " + (
            "Recommended tests: " + ", ".join(t.get("name", "") for t in tests) if tests else "No tests are selected yet."
        )
    elif intent == "counsel":
        draft = (
            _explain_patient(patient)
            + " Explain to the family: early testing at PHC is free or low-cost and helps avoid expensive hospital visits later."
        )
    elif intent == "analytics":
        if user.role in {"DOCTOR", "ADMIN"}:
            draft, cards, actions = _analytics_answer(db, user, req.message)
        else:
            draft = "Population analytics are available to Medical Officer and Health Administrator roles. As a CHW, I can help with patient screening, PHC referral, and counseling."
            actions = [{"label": "Find nearest free PHC", "action": "ask", "prompt": "Find nearest free PHC for this patient"}]
    else:
        draft = _explain_patient(patient)
        actions = [
            {"label": "Find nearest free PHC", "action": "ask", "prompt": "Find nearest free PHC for this patient"},
            {"label": "Create referral", "action": "ask", "prompt": "Refer this patient to the best facility"},
            {"label": "Explain to family", "action": "ask", "prompt": "Explain this result to the family in simple words"},
        ]

    answer, llm = _groq_polish(req.message, {"role": user.role, "patient": patient, "intent": intent}, draft)
    audit(db, "copilot_chat", user, resource_type="copilot", details=json.dumps({"intent": intent, "llm": llm}))
    db.commit()
    return {
        "answer": answer,
        "intent": intent,
        "patient": patient,
        "cards": cards,
        "actions": actions,
        "groq_enabled": bool(os.getenv("GROQ_API_KEY")),
        "llm": llm,
    }
