from fastapi import APIRouter, Depends
from pathlib import Path
import pandas as pd
import json

from backend.ml.preprocess import load_and_prepare, map_disease_group, engineer_features
from backend.security import CurrentUser, get_current_user, require_role

router = APIRouter(prefix="/api/analytics", tags=["analytics"])

DATA_PATH = Path(__file__).parent.parent.parent / "Dataset for Disease Tracking.xlsx"
_cache = {}


def _get_df():
    if "df" not in _cache:
        _, _, df, _ = load_and_prepare(str(DATA_PATH))
        _cache["df"] = df
    return _cache["df"]


@router.get("/summary")
def get_summary(user: CurrentUser = Depends(get_current_user)):
    require_role(user, "DOCTOR", "ADMIN")
    df = _get_df()
    return {
        "total_patients": int(len(df["patient_id"].unique())),
        "total_visits": int(len(df)),
        "total_facilities": int(df["facility_name"].nunique()),
        "total_districts": int(df["district"].nunique()),
        "disease_distribution": df["disease_group"].value_counts().to_dict(),
        "gender_split": df["gender"].str.upper().value_counts().to_dict(),
        "facility_type_split": df["type"].value_counts().to_dict(),
    }


@router.get("/disease-by-district")
def disease_by_district(user: CurrentUser = Depends(get_current_user)):
    require_role(user, "DOCTOR", "ADMIN")
    df = _get_df()
    pivot = df.groupby(["district", "disease_group"]).size().reset_index(name="count")
    result = {}
    for district, grp in pivot.groupby("district"):
        result[district] = grp.set_index("disease_group")["count"].to_dict()
    return result


@router.get("/vitals-stats")
def vitals_stats(user: CurrentUser = Depends(get_current_user)):
    require_role(user, "DOCTOR", "ADMIN")
    df = _get_df()
    cols = ["temperature", "pulse", "systole", "diastole", "spo2", "rbs", "bmi"]
    stats = {}
    for col in cols:
        s = df[col].dropna()
        stats[col] = {
            "mean": round(float(s.mean()), 2),
            "median": round(float(s.median()), 2),
            "min": round(float(s.min()), 2),
            "max": round(float(s.max()), 2),
            "std": round(float(s.std()), 2),
        }
    return stats


@router.get("/age-gender-distribution")
def age_gender_distribution(user: CurrentUser = Depends(get_current_user)):
    require_role(user, "DOCTOR", "ADMIN")
    df = _get_df()
    df2 = df.copy()
    df2["age_group_label"] = pd.cut(
        df2["age_years"],
        bins=[0, 12, 18, 35, 50, 65, 120],
        labels=["0-12", "13-18", "19-35", "36-50", "51-65", "65+"],
    ).astype(str)
    pivot = df2.groupby(["age_group_label", "gender"]).size().reset_index(name="count")
    result = []
    for _, row in pivot.iterrows():
        result.append({"age_group": row["age_group_label"], "gender": row["gender"], "count": int(row["count"])})
    return result


@router.get("/top-complaints")
def top_complaints(limit: int = 20, user: CurrentUser = Depends(get_current_user)):
    require_role(user, "DOCTOR", "ADMIN")
    df = _get_df()
    top = df["complaint_name"].value_counts().head(limit)
    return [{"complaint": k, "count": int(v)} for k, v in top.items()]


@router.get("/disease-trend-by-month")
def disease_trend(user: CurrentUser = Depends(get_current_user)):
    require_role(user, "DOCTOR", "ADMIN")
    df = _get_df()
    # Use op_id date part (OP_IN..._2026040353247 -> 20260403)
    def extract_date(op_id):
        try:
            parts = str(op_id).split("_")
            date_str = parts[-1][:8]
            return pd.to_datetime(date_str, format="%Y%m%d", errors="coerce")
        except Exception:
            return pd.NaT

    df2 = df.copy()
    df2["visit_date"] = df2["op_id"].apply(extract_date)
    df2 = df2.dropna(subset=["visit_date"])
    df2["month"] = df2["visit_date"].dt.to_period("M").astype(str)
    pivot = df2.groupby(["month", "disease_group"]).size().reset_index(name="count")
    result = {}
    for month, grp in pivot.groupby("month"):
        result[month] = grp.set_index("disease_group")["count"].to_dict()
    return result


@router.get("/risk-flags-summary")
def risk_flags(user: CurrentUser = Depends(get_current_user)):
    require_role(user, "DOCTOR", "ADMIN")
    df = _get_df()
    return {
        "hypertension_cases": int((df["htn1_flag"] == 1).sum()),
        "diabetes_cases": int((df["dm_flag"] == 1).sum()),
        "fever_cases": int((df["fever_flag"] == 1).sum()),
        "low_spo2_cases": int((df["low_spo2"] == 1).sum()),
        "underweight_cases": int((df["underweight"] == 1).sum()),
        "obese_cases": int((df["obese"] == 1).sum()),
    }


@router.get("/model-metrics")
def model_metrics(user: CurrentUser = Depends(get_current_user)):
    require_role(user, "DOCTOR", "ADMIN")
    metrics_path = Path(__file__).parent.parent / "ml/models/metrics.json"
    if not metrics_path.exists():
        return {"status": "Model not trained yet"}
    with open(metrics_path) as f:
        return json.load(f)
