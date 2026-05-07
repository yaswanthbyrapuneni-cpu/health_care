from fastapi import APIRouter, Depends
from pathlib import Path
import pandas as pd
import math
import hashlib
from backend.security import CurrentUser, get_current_user

router = APIRouter(prefix="/api/facilities", tags=["facilities"])

DATA_PATH = Path(__file__).parent.parent.parent / "Dataset for Disease Tracking.xlsx"
_facility_cache = None

DISTRICT_CENTROIDS = {
    "EAST GODAVARI": (17.00, 82.00),
    "KRISHNA": (16.50, 80.80),
    "WEST GODAVARI": (16.70, 81.10),
    "VISAKHAPATNAM": (17.70, 83.20),
    "GUNTUR": (16.30, 80.45),
    "SRI POTTI SRIRAMULU NELLORE": (14.45, 79.98),
    "VIZIANAGARAM": (18.10, 83.40),
    "SRIKAKULAM": (18.30, 84.00),
    "PRAKASAM": (15.35, 79.70),
    "KURNOOL": (15.83, 78.05),
    "CHITTOOR": (13.20, 79.10),
    "ANANTHAPURAMU": (14.68, 77.60),
    "YSR KADAPA": (14.47, 78.82),
}


def _get_facilities():
    global _facility_cache
    if _facility_cache is None:
        df = pd.read_excel(str(DATA_PATH), sheet_name="Worksheet")
        fac = df.groupby(["facility_name", "type", "district", "mandal", "city", "pincode"]).size().reset_index(name="visit_count")
        fac["services"] = fac["type"].apply(
            lambda t: ["Hb% Test", "RBS Test", "BP Monitoring", "SpO2", "General OPD"]
            if t == "PHC"
            else ["Hb% Test", "RBS Test", "BP Monitoring", "SpO2", "General OPD", "Eye Screening"]
        )
        fac["cost_info"] = fac["type"].apply(
            lambda t: "Free (Government)" if t in ["PHC", "UPHC"] else "Paid"
        )
        _facility_cache = fac
    return _facility_cache


def _distance_km(lat1, lon1, lat2, lon2):
    radius = 6371
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    return radius * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _facility_point(name: str, district: str):
    base = DISTRICT_CENTROIDS.get(str(district or "").upper(), (16.0, 80.5))
    digest = hashlib.sha256(str(name).encode("utf-8")).digest()
    lat_offset = ((digest[0] / 255) - 0.5) * 0.35
    lng_offset = ((digest[1] / 255) - 0.5) * 0.35
    return round(base[0] + lat_offset, 5), round(base[1] + lng_offset, 5)


@router.get("/search")
def search_facilities(district: str = None, mandal: str = None, service: str = None, limit: int = 10, user: CurrentUser = Depends(get_current_user)):
    df = _get_facilities()
    if district:
        df = df[df["district"].str.upper() == district.upper()]
    if mandal:
        df = df[df["mandal"].str.lower().str.contains(mandal.lower(), na=False)]
    if service:
        df = df[df["services"].apply(lambda s: any(service.lower() in sv.lower() for sv in s))]
    result = []
    for _, row in df.head(limit).iterrows():
        result.append({
            "facility_name": row["facility_name"],
            "type": row["type"],
            "district": row.get("district", ""),
            "mandal": row.get("mandal", ""),
            "city": row.get("city", ""),
            "pincode": str(row.get("pincode", "")),
            "services": row["services"],
            "cost_info": row["cost_info"],
            "visit_count": int(row["visit_count"]),
        })
    return result


@router.get("/recommend")
def recommend_facilities(
    district: str = None,
    mandal: str = None,
    service: str = None,
    patient_lat: float = None,
    patient_lng: float = None,
    limit: int = 5,
    user: CurrentUser = Depends(get_current_user),
):
    df = _get_facilities()
    if district:
        df = df[df["district"].str.upper() == district.upper()]
    if mandal:
        df = df[df["mandal"].str.lower().str.contains(mandal.lower(), na=False)]
    if service:
        df = df[df["services"].apply(lambda s: any(service.lower() in sv.lower() for sv in s))]

    origin = (patient_lat, patient_lng)
    if patient_lat is None or patient_lng is None:
        origin = DISTRICT_CENTROIDS.get((district or "").upper(), (16.0, 80.5))

    ranked = []
    for _, row in df.iterrows():
        lat, lng = _facility_point(row["facility_name"], row.get("district", ""))
        distance = _distance_km(origin[0], origin[1], lat, lng)
        government = row["type"] in ["PHC", "UPHC"]
        travel_cost = round(distance * 8)
        private_cost = 500 if service else 300
        expected_savings = private_cost if government else 0
        score = (distance * 1.8) + (0 if government else 60) - min(row["visit_count"], 100) * 0.05
        ranked.append({
            "facility_name": row["facility_name"],
            "type": row["type"],
            "district": row.get("district", ""),
            "mandal": row.get("mandal", ""),
            "city": row.get("city", ""),
            "pincode": str(row.get("pincode", "")),
            "services": row["services"],
            "latitude": lat,
            "longitude": lng,
            "cost_info": row["cost_info"],
            "distance_km": round(distance, 1),
            "estimated_travel_cost": travel_cost,
            "estimated_private_cost": private_cost,
            "estimated_savings": expected_savings,
            "recommendation_score": round(score, 2),
            "referral_reason": "Lowest cost government option with matching service" if government else "Nearby paid option",
        })
    return sorted(ranked, key=lambda x: x["recommendation_score"])[:limit]


@router.get("/districts")
def get_districts(user: CurrentUser = Depends(get_current_user)):
    df = _get_facilities()
    return sorted(df["district"].dropna().unique().tolist())


@router.get("/mandals")
def get_mandals(district: str = None, user: CurrentUser = Depends(get_current_user)):
    df = _get_facilities()
    if district:
        df = df[df["district"].str.upper() == district.upper()]
    return sorted(df["mandal"].dropna().unique().tolist())
