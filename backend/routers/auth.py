from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.database.db import UserAccount, get_db
from backend.security import CurrentUser, VALID_ROLES, audit, get_current_user, hash_password, issue_token, require_role, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


class RegisterInput(BaseModel):
    email: str = Field(..., min_length=5)
    name: str = Field(..., min_length=2)
    role: str = Field(..., pattern="^(CHW|DOCTOR|ADMIN)$")
    facility: str = "PHC"
    district: str | None = None
    password: str = Field(..., min_length=8)


class LoginInput(BaseModel):
    email: str = Field(..., min_length=5)
    password: str = Field(..., min_length=8)


def _user_payload(user: UserAccount) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "name": user.name,
        "role": user.role,
        "facility": user.facility,
        "district": user.district,
        "token": user.token,
    }


@router.post("/register")
def register(data: RegisterInput, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    require_role(user, "ADMIN")
    role = data.role.upper()
    if role not in VALID_ROLES:
        raise HTTPException(status_code=400, detail="Invalid role")
    existing = db.query(UserAccount).filter(
        UserAccount.email == data.email.strip().lower(),
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="User already exists")
    new_user = UserAccount(
        name=data.name.strip(),
        email=data.email.strip().lower(),
        role=role,
        facility=data.facility.strip() or "PHC",
        district=(data.district or "").strip() or None,
        password_hash=hash_password(data.password),
        token=issue_token(),
    )
    db.add(new_user)
    audit(db, "user_registered", user, resource_type="user", resource_id=new_user.id)
    db.commit()
    db.refresh(new_user)
    return _user_payload(new_user)


@router.post("/login")
def login(data: LoginInput, db: Session = Depends(get_db)):
    user = db.query(UserAccount).filter(
        UserAccount.email == data.email.strip().lower(),
        UserAccount.active == 1,
    ).first()
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    if not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    user.token = issue_token()
    audit(db, "user_login", None, resource_type="user", resource_id=user.id)
    db.commit()
    db.refresh(user)
    return _user_payload(user)
