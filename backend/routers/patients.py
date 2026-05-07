from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import desc
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
import json, io, re

from backend.database.db import get_db, PatientRecord
from backend.security import CurrentUser, audit, get_current_user, require_role

router = APIRouter(prefix="/api/patients", tags=["patients"])


def _pdf_text(value) -> str:
    text = "" if value is None else str(value)
    replacements = {
        "\u2014": "-",
        "\u2013": "-",
        "\u2022": "-",
        "\u2082": "2",
        "\u00b0": " deg ",
        "\u20b9": "INR ",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return text.encode("latin-1", "replace").decode("latin-1")


def _safe_filename(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", value or "patient").strip("_")


class PatientCreate(BaseModel):
    patient_id: Optional[str] = "ANON"
    age: Optional[float] = None
    gender: Optional[str] = None
    district: Optional[str] = None
    mandal: Optional[str] = None
    facility_name: Optional[str] = None
    temperature: Optional[float] = None
    pulse: Optional[float] = None
    respiratory_rate: Optional[float] = None
    systole: Optional[float] = None
    diastole: Optional[float] = None
    spo2: Optional[float] = None
    rbs: Optional[float] = None
    height: Optional[float] = None
    weight: Optional[float] = None
    bmi: Optional[float] = None
    predicted_disease: Optional[str] = None
    confidence: Optional[float] = None
    risk_level: Optional[str] = None
    recommended_tests: Optional[str] = None


def _record_to_dict(r: PatientRecord) -> dict:
    return {
        "id": r.id,
        "patient_id": r.patient_id,
        "visit_date": r.visit_date.isoformat() if r.visit_date else None,
        "age": r.age,
        "gender": r.gender,
        "district": r.district,
        "mandal": r.mandal,
        "facility_name": r.facility_name,
        "temperature": r.temperature,
        "pulse": r.pulse,
        "respiratory_rate": r.respiratory_rate,
        "systole": r.systole,
        "diastole": r.diastole,
        "spo2": r.spo2,
        "rbs": r.rbs,
        "height": r.height,
        "weight": r.weight,
        "bmi": r.bmi,
        "predicted_disease": r.predicted_disease,
        "confidence": r.confidence,
        "risk_level": r.risk_level,
        "recommended_tests": json.loads(r.recommended_tests) if r.recommended_tests else [],
        "synced": bool(r.synced),
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


@router.get("/")
def list_records(request: Request, limit: int = 50, offset: int = 0, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    query = db.query(PatientRecord)
    role = user.role
    facility = (user.facility or "").strip()
    if role == "CHW" and facility:
        query = query.filter(PatientRecord.facility_name.ilike(f"%{facility}%"))

    total = query.count()
    records = (query
               .order_by(desc(PatientRecord.created_at))
               .offset(offset).limit(limit).all())
    audit(db, "patient_records_listed", user, resource_type="patient_record", details=json.dumps({"total": total}))
    db.commit()
    return {"total": total, "records": [_record_to_dict(r) for r in records]}


@router.get("/{record_id}")
def get_record(record_id: str, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    r = db.query(PatientRecord).filter(PatientRecord.id == record_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Record not found")
    if user.role == "CHW" and user.facility and r.facility_name and user.facility.lower() not in r.facility_name.lower():
        raise HTTPException(status_code=403, detail="Record outside assigned facility")
    audit(db, "patient_record_viewed", user, resource_type="patient_record", resource_id=record_id)
    db.commit()
    return _record_to_dict(r)


@router.delete("/{record_id}")
def delete_record(record_id: str, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    require_role(user, "DOCTOR", "ADMIN")
    r = db.query(PatientRecord).filter(PatientRecord.id == record_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Record not found")
    db.delete(r)
    audit(db, "patient_record_deleted", user, resource_type="patient_record", resource_id=record_id)
    db.commit()
    return {"status": "deleted"}


@router.get("/{record_id}/report")
def download_report(record_id: str, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    r = db.query(PatientRecord).filter(PatientRecord.id == record_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Record not found")
    if user.role == "CHW" and user.facility and r.facility_name and user.facility.lower() not in r.facility_name.lower():
        raise HTTPException(status_code=403, detail="Record outside assigned facility")
    pdf_bytes = _generate_pdf(r)
    audit(db, "patient_report_downloaded", user, resource_type="patient_record", resource_id=record_id)
    db.commit()
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={_safe_filename(f'patient_{r.patient_id}_{record_id[:8]}')}.pdf"}
    )


def _generate_pdf(r: PatientRecord) -> bytes:
    from fpdf import FPDF

    class PDF(FPDF):
        def header(self):
            self.set_fill_color(14, 165, 233)   # sky-500
            self.rect(0, 0, 210, 22, "F")
            self.set_text_color(255, 255, 255)
            self.set_font("Helvetica", "B", 14)
            self.cell(0, 10, _pdf_text("AarogyaAI - Patient Health Report"), ln=True, align="C")
            self.set_font("Helvetica", "", 8)
            self.cell(0, 6, _pdf_text("AI-Enabled Affordable Healthcare Platform | Govt. of Andhra Pradesh"), ln=True, align="C")
            self.set_text_color(0, 0, 0)
            self.ln(4)

        def footer(self):
            self.set_y(-15)
            self.set_font("Helvetica", "I", 8)
            self.set_text_color(150, 150, 150)
            self.cell(0, 10, _pdf_text(f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M')} UTC | DPDP Act 2023 Compliant | Page {self.page_no()}"), align="C")

    pdf = PDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    # ── Section helper ──────────────────────────────────────────────────────────
    def section(title):
        pdf.set_fill_color(241, 245, 249)
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(15, 23, 42)
        pdf.cell(0, 8, _pdf_text(f"  {title}"), ln=True, fill=True)
        pdf.ln(2)

    def row(label, value, highlight=False):
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(100, 116, 139)
        pdf.cell(60, 6, _pdf_text(label))
        if highlight:
            pdf.set_text_color(239, 68, 68) if "High" in str(value) else (
                pdf.set_text_color(245, 158, 11) if "Medium" in str(value) else
                pdf.set_text_color(34, 197, 94))
        else:
            pdf.set_text_color(15, 23, 42)
        pdf.set_font("Helvetica", "B" if highlight else "", 9)
        pdf.cell(0, 6, _pdf_text(value if value else "-"), ln=True)
        pdf.ln(1)

    # Risk badge
    risk_colors = {"High": (239, 68, 68), "Medium": (245, 158, 11), "Low": (34, 197, 94)}
    rc = risk_colors.get(r.risk_level, (100, 116, 139))
    pdf.set_fill_color(*rc)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(40, 9, _pdf_text(f"  {r.risk_level or 'N/A'} Risk"), fill=True, border=0)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(0, 9, _pdf_text(f"   {r.predicted_disease or 'N/A'}  ({int((r.confidence or 0)*100)}% confidence)"), ln=True)
    pdf.ln(3)

    # Patient info
    section("Patient Information")
    row("Patient ID",    r.patient_id)
    row("Visit Date",    r.visit_date.strftime("%d %b %Y") if r.visit_date else "-")
    row("Age / Gender",  f"{int(r.age) if r.age else '?'} yrs / {r.gender or '?'}")
    row("District",      r.district)
    row("Facility",      r.facility_name)
    pdf.ln(2)

    # Vitals
    section("Vital Signs")
    vitals = [
        ("Temperature",        f"{r.temperature} F" if r.temperature else "-"),
        ("Pulse",              f"{r.pulse} bpm" if r.pulse else "-"),
        ("Respiratory Rate",   f"{r.respiratory_rate} /min" if r.respiratory_rate else "-"),
        ("Blood Pressure",     f"{r.systole}/{r.diastole} mmHg" if r.systole else "-"),
        ("SpO2",               f"{r.spo2}%" if r.spo2 else "-"),
        ("Random Blood Sugar", f"{r.rbs} mg/dL" if r.rbs else "-"),
        ("Height / Weight",    f"{r.height} cm / {r.weight} kg" if r.height else "-"),
        ("BMI",                f"{r.bmi:.1f}" if r.bmi else "-"),
    ]
    for label, value in vitals:
        row(label, value)
    pdf.ln(2)

    # AI assessment
    section("AI Assessment")
    row("Predicted Condition", r.predicted_disease)
    row("Risk Level",          r.risk_level, highlight=True)
    row("Confidence",          f"{int((r.confidence or 0)*100)}%")
    pdf.ln(2)

    # Recommended tests
    tests = json.loads(r.recommended_tests) if r.recommended_tests else []
    if tests:
        section("Recommended Tests")
        for t in tests:
            pdf.set_font("Helvetica", "", 9)
            pdf.set_text_color(14, 165, 233)
            pdf.cell(5, 6, "-")
            pdf.set_text_color(15, 23, 42)
            pdf.cell(95, 6, _pdf_text(t.get("name", "")))
            pdf.set_text_color(34, 197, 94)
            savings = t.get("estimated_savings")
            cost_text = t.get("cost", "")
            if savings:
                cost_text = f"{cost_text} | saves INR {savings}"
            pdf.cell(0, 6, _pdf_text(cost_text), ln=True)
            pdf.ln(1)
        pdf.ln(2)

    # Footer note
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(150, 150, 150)
    pdf.multi_cell(0, 5, "This report is generated by AarogyaAI and is intended for use by trained community health workers. It does not replace professional medical diagnosis. Please refer the patient to a qualified healthcare provider for confirmation.")

    return bytes(pdf.output())
