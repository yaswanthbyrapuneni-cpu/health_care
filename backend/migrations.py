from __future__ import annotations

from sqlalchemy import inspect, text

from backend.database.db import Base, SessionLocal, UserAccount, engine
from backend.security import hash_password


DEMO_USERS = [
    {
        "email": "chw@aarogya.ai",
        "name": "Yashu CHW",
        "role": "CHW",
        "facility": "PHC TEST",
        "district": "KRISHNA",
        "password": "Chw@12345",
    },
    {
        "email": "medical.officer@aarogya.ai",
        "name": "Medical Officer",
        "role": "DOCTOR",
        "facility": "PHC TEST",
        "district": "KRISHNA",
        "password": "Doctor@12345",
    },
    {
        "email": "district.officer@aarogya.ai",
        "name": "District Officer",
        "role": "ADMIN",
        "facility": "DHO",
        "district": "GUNTUR",
        "password": "Officer@12345",
    },
    {
        "email": "health.admin@aarogya.ai",
        "name": "Health Administrator",
        "role": "ADMIN",
        "facility": "State Health Command",
        "district": "ANDHRA PRADESH",
        "password": "Admin@12345",
    },
]


def migrate() -> None:
    """Lightweight SQLite migration runner for the PoC.

    SQLAlchemy create_all creates new tables. This runner also adds columns
    introduced after an existing aarogya.db was created.
    """
    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    existing = {table: {col["name"] for col in inspector.get_columns(table)} for table in inspector.get_table_names()}
    with engine.begin() as conn:
        if "patient_records" in existing:
            cols = existing["patient_records"]
            if "retention_until" not in cols:
                conn.execute(text("ALTER TABLE patient_records ADD COLUMN retention_until DATETIME"))
            if "encrypted_snapshot" not in cols:
                conn.execute(text("ALTER TABLE patient_records ADD COLUMN encrypted_snapshot TEXT"))
        if "user_accounts" in existing:
            cols = existing["user_accounts"]
            if "email" not in cols:
                conn.execute(text("ALTER TABLE user_accounts ADD COLUMN email VARCHAR(160)"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_user_accounts_email ON user_accounts (email)"))
    seed_demo_users()


def seed_demo_users() -> None:
    db = SessionLocal()
    try:
        for item in DEMO_USERS:
            user = db.query(UserAccount).filter(UserAccount.email == item["email"]).first()
            if not user:
                user = UserAccount(email=item["email"])
                db.add(user)
            user.name = item["name"]
            user.role = item["role"]
            user.facility = item["facility"]
            user.district = item["district"]
            user.password_hash = hash_password(item["password"])
            user.active = 1
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    migrate()
    print("Migrations complete")
