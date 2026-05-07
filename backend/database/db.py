from sqlalchemy import create_engine, Column, String, Float, Integer, DateTime, Text
from sqlalchemy.orm import declarative_base, sessionmaker
from datetime import datetime
import uuid
from pathlib import Path

DB_PATH = Path(__file__).parent.parent.parent / "aarogya.db"
engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class PatientRecord(Base):
    __tablename__ = "patient_records"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    patient_id = Column(String, nullable=False)
    visit_date = Column(DateTime, default=datetime.utcnow)
    age = Column(Float)
    gender = Column(String(1))
    district = Column(String(100))
    mandal = Column(String(100))
    facility_name = Column(String(200))
    temperature = Column(Float)
    pulse = Column(Float)
    respiratory_rate = Column(Float)
    systole = Column(Float)
    diastole = Column(Float)
    spo2 = Column(Float)
    rbs = Column(Float)
    height = Column(Float)
    weight = Column(Float)
    bmi = Column(Float)
    predicted_disease = Column(String(100))
    confidence = Column(Float)
    risk_level = Column(String(20))
    recommended_tests = Column(Text)
    synced = Column(Integer, default=0)
    retention_until = Column(DateTime)
    encrypted_snapshot = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)


class UserAccount(Base):
    __tablename__ = "user_accounts"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String(160), unique=True, index=True)
    name = Column(String(120), nullable=False)
    role = Column(String(20), nullable=False)
    facility = Column(String(200))
    district = Column(String(100))
    password_hash = Column(String(256), nullable=False)
    token = Column(String(128), index=True)
    active = Column(Integer, default=1)
    created_at = Column(DateTime, default=datetime.utcnow)


class ConsentRecord(Base):
    __tablename__ = "consent_records"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    patient_id = Column(String, nullable=False, index=True)
    purpose = Column(String(120), nullable=False)
    granted_by = Column(String(120))
    consent_text = Column(Text)
    status = Column(String(20), default="granted")
    expires_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    actor_id = Column(String)
    actor_role = Column(String(20))
    action = Column(String(80), nullable=False)
    resource_type = Column(String(80))
    resource_id = Column(String)
    details = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)


class SyncEvent(Base):
    __tablename__ = "sync_events"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    client_event_id = Column(String, index=True)
    entity_type = Column(String(60), nullable=False)
    entity_id = Column(String)
    status = Column(String(20), default="accepted")
    payload = Column(Text)
    conflict_note = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)


class Referral(Base):
    __tablename__ = "referrals"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    patient_record_id = Column(String, index=True)
    patient_id = Column(String, index=True)
    risk_level = Column(String(20))
    condition = Column(String(100))
    facility_name = Column(String(200))
    facility_type = Column(String(20))
    service_needed = Column(String(100))
    status = Column(String(40), default="queued")
    telemedicine_channel = Column(String(80), default="eSanjeevani")
    appointment_time = Column(DateTime)
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)


class DeviceReading(Base):
    __tablename__ = "device_readings"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    patient_id = Column(String, nullable=False, index=True)
    device_id = Column(String(120))
    device_type = Column(String(80))
    source = Column(String(40), default="manual")
    readings = Column(Text, nullable=False)
    quality_score = Column(Float, default=1.0)
    captured_at = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)


class HealthRecordExport(Base):
    __tablename__ = "health_record_exports"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    patient_record_id = Column(String, index=True)
    patient_id = Column(String, index=True)
    standard = Column(String(40), default="FHIR-like")
    payload = Column(Text, nullable=False)
    destination = Column(String(120), default="local-government-node")
    status = Column(String(40), default="ready")
    created_at = Column(DateTime, default=datetime.utcnow)


def init_db():
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
