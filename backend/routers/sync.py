import json

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.database.db import SyncEvent, get_db
from backend.security import CurrentUser, audit, get_current_user

router = APIRouter(prefix="/api/sync", tags=["sync"])


class SyncItem(BaseModel):
    client_event_id: str
    entity_type: str
    entity_id: str | None = None
    payload: dict = Field(default_factory=dict)


class SyncBatch(BaseModel):
    device_id: str
    events: list[SyncItem]


@router.post("/batch")
def sync_batch(data: SyncBatch, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    accepted = []
    conflicts = []
    for item in data.events:
        existing = db.query(SyncEvent).filter(SyncEvent.client_event_id == item.client_event_id).first()
        if existing:
            conflicts.append({"client_event_id": item.client_event_id, "status": "duplicate", "server_event_id": existing.id})
            continue
        event = SyncEvent(
            client_event_id=item.client_event_id,
            entity_type=item.entity_type,
            entity_id=item.entity_id,
            payload=json.dumps({"device_id": data.device_id, "payload": item.payload}),
        )
        db.add(event)
        accepted.append({"client_event_id": item.client_event_id, "server_event_id": event.id, "status": "accepted"})
    audit(db, "offline_sync_batch", user, resource_type="sync", details=json.dumps({"accepted": len(accepted), "conflicts": len(conflicts)}))
    db.commit()
    return {"accepted": accepted, "conflicts": conflicts, "server_time": __import__("datetime").datetime.utcnow().isoformat()}


@router.get("/pending")
def pending_sync(db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    rows = db.query(SyncEvent).order_by(SyncEvent.created_at.desc()).limit(50).all()
    return [
        {
            "id": r.id,
            "client_event_id": r.client_event_id,
            "entity_type": r.entity_type,
            "entity_id": r.entity_id,
            "status": r.status,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]
