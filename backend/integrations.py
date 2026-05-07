from __future__ import annotations

import os
from datetime import datetime


def esanjeevani_create_appointment(referral: dict) -> dict:
    api_key = os.getenv("ESANJEEVANI_API_KEY")
    base_url = os.getenv("ESANJEEVANI_BASE_URL")
    if not api_key or not base_url:
        return {
            "status": "pending_credentials",
            "system": "eSanjeevani",
            "message": "Set ESANJEEVANI_BASE_URL and ESANJEEVANI_API_KEY to enable live appointment creation.",
            "local_reference": referral.get("id"),
        }
    return {
        "status": "queued_for_live_api",
        "system": "eSanjeevani",
        "endpoint": base_url,
        "local_reference": referral.get("id"),
        "queued_at": datetime.utcnow().isoformat(),
    }


def abdm_sync_bundle(bundle: dict, patient_id: str) -> dict:
    client_id = os.getenv("ABDM_CLIENT_ID")
    client_secret = os.getenv("ABDM_CLIENT_SECRET")
    gateway = os.getenv("ABDM_GATEWAY_URL")
    if not client_id or not client_secret or not gateway:
        return {
            "status": "pending_credentials",
            "system": "ABDM/ABHA",
            "message": "Set ABDM_GATEWAY_URL, ABDM_CLIENT_ID, and ABDM_CLIENT_SECRET to enable live ABDM sync.",
            "patient_id": patient_id,
        }
    return {
        "status": "queued_for_live_api",
        "system": "ABDM/ABHA",
        "gateway": gateway,
        "patient_id": patient_id,
        "bundle_identifier": bundle.get("identifier", {}).get("value"),
        "queued_at": datetime.utcnow().isoformat(),
    }
