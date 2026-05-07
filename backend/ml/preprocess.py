import pandas as pd
import numpy as np
import re
from datetime import datetime

# ── Disease label mapping ──────────────────────────────────────────────────────
DISEASE_GROUPS = {
    "Hypertension / CVD": [
        "hypertension stage 1", "hypertension stage 2", "hypertension monitored",
        "fear of hypertension", "hypertension", "chest pain", "palpitation",
    ],
    "Diabetes": [
        "diabetes monitored", "diabetic diet", "diabetic - good control",
        "diabetic urine", "diabetic", "diabetes", "high blood sugar",
    ],
    "Fever / Infection": [
        "fever", "viral fever", "feverish cold", "throat pain", "tonsillitis",
        "typhoid", "malaria", "dengue", "dog bite", "wound infection",
        "wound pain", "injury risk", "allergy", "cold skin",
    ],
    "Respiratory": [
        "cough", "dry cough", "asthma", "bronchitis", "breathlessness", "wheezing",
    ],
    "General / Other": [],
}


def map_disease_group(name: str) -> str:
    if pd.isna(name):
        return "General / Other"
    c = str(name).lower().strip()
    for group, kws in DISEASE_GROUPS.items():
        if group == "General / Other":
            continue
        if any(k in c for k in kws):
            return group
    return "General / Other"


def parse_age(a) -> float:
    try:
        s = str(a)
        if re.match(r"\d{4}-\d{2}-\d{2}", s):
            dob = pd.to_datetime(s, errors="coerce")
            return np.nan if pd.isna(dob) else max(0, (datetime.utcnow() - dob.to_pydatetime()).days // 365)
        return float(s)
    except Exception:
        return np.nan


def fix_zero_vitals(df: pd.DataFrame) -> pd.DataFrame:
    """Replace physiologically impossible zero values with NaN."""
    df = df.copy()
    zero_as_missing = ["spo2", "rbs", "temperature", "pulse", "respiratory_rate",
                       "systole", "diastole", "height", "weight", "bmi"]
    for col in zero_as_missing:
        if col in df.columns:
            df[col] = df[col].replace(0, np.nan)
    return df


def clip_outliers(df: pd.DataFrame) -> pd.DataFrame:
    clips = {
        "pulse": (30, 200), "temperature": (95, 106), "respiratory_rate": (8, 60),
        "systole": (60, 250), "diastole": (30, 150), "spo2": (60, 100),
        "rbs": (40, 600), "bmi": (10, 65), "weight": (10, 200), "height": (80, 220),
    }
    for col, (lo, hi) in clips.items():
        if col in df.columns:
            df[col] = df[col].clip(lo, hi)
    return df


def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    # Age
    df["age_years"] = df["age"].apply(parse_age)
    df["age_group"] = pd.cut(
        df["age_years"], bins=[0, 18, 35, 50, 65, 120],
        labels=[0, 1, 2, 3, 4], ordered=True
    ).astype(float)

    # Derived vitals (computed before filling NaN so flags are accurate)
    df["pulse_pressure"] = df["systole"] - df["diastole"]
    df["map"] = df["diastole"] + df["pulse_pressure"] / 3.0
    df["bp_ratio"] = df["systole"] / df["diastole"].replace(0, np.nan)

    # ── Clinical flags (high discriminative power for binary classifiers) ──
    df["htn1_flag"]    = ((df["systole"] >= 140) | (df["diastole"] >= 90)).astype("Int8")
    df["htn2_flag"]    = ((df["systole"] >= 160) | (df["diastole"] >= 100)).astype("Int8")
    df["elev_bp_flag"] = ((df["systole"] >= 130) | (df["diastole"] >= 80)).astype("Int8")

    df["dm_flag"]      = (df["rbs"] >= 200).astype("Int8")
    df["predm_flag"]   = ((df["rbs"] >= 140) & (df["rbs"] < 200)).astype("Int8")
    df["rbs_high"]     = (df["rbs"] >= 126).astype("Int8")

    df["fever_flag"]   = (df["temperature"] >= 99.5).astype("Int8")
    df["hifever_flag"] = (df["temperature"] >= 101.0).astype("Int8")

    df["low_spo2"]     = (df["spo2"] < 95).astype("Int8")
    df["tachypnea"]    = (df["respiratory_rate"] > 20).astype("Int8")
    df["tachycardia"]  = (df["pulse"] > 100).astype("Int8")
    df["bradycardia"]  = (df["pulse"] < 60).astype("Int8")

    df["underweight"]  = (df["bmi"] < 18.5).astype("Int8")
    df["obese"]        = (df["bmi"] >= 30).astype("Int8")
    df["overweight"]   = ((df["bmi"] >= 25) & (df["bmi"] < 30)).astype("Int8")

    # Composite risk scores
    df["htn_score"] = (
        df["htn1_flag"].fillna(0) * 3 + df["htn2_flag"].fillna(0) * 2 +
        df["elev_bp_flag"].fillna(0) + df["obese"].fillna(0) +
        (df["age_years"].fillna(40) > 50).astype(int)
    )
    df["dm_score"] = (
        df["dm_flag"].fillna(0) * 4 + df["predm_flag"].fillna(0) * 2 +
        df["rbs_high"].fillna(0) + df["obese"].fillna(0) +
        (df["age_years"].fillna(40) > 40).astype(int)
    )
    df["fever_score"] = (
        df["fever_flag"].fillna(0) * 3 + df["hifever_flag"].fillna(0) * 2 +
        df["tachycardia"].fillna(0)
    )
    df["resp_score"] = (
        df["low_spo2"].fillna(0) * 3 + df["tachypnea"].fillna(0) * 2 +
        df["tachycardia"].fillna(0)
    )

    # Categorical
    df["gender_enc"] = (df["gender"].str.upper() == "M").astype(int)
    df["is_uphc"]    = (df["type"].fillna("PHC").str.upper() == "UPHC").astype(int)

    # ── Backward-compatible aliases (old model trained with these names) ──────
    df["htn_flag"]          = df["htn1_flag"]
    df["elevated_bp_flag"]  = df["elev_bp_flag"]
    df["diabetes_flag"]     = df["dm_flag"]
    df["prediab_flag"]      = df["predm_flag"]
    df["high_fever_flag"]   = df["hifever_flag"]
    df["normal_temp_flag"]  = ((df["temperature"] >= 97) & (df["temperature"] <= 99.4)).astype("Int8")
    df["low_spo2_flag"]     = df["low_spo2"]
    df["tachypnea_flag"]    = df["tachypnea"]
    df["tachycardia_flag"]  = df["tachycardia"]
    df["bradycardia_flag"]  = df["bradycardia"]
    df["underweight_flag"]  = df["underweight"]
    df["obese_flag"]        = df["obese"]
    df["overweight_flag"]   = df["overweight"]
    df["low_weight_flag"]   = (df["weight"] < 45).astype("Int8")
    df["htn_risk_score"]    = df["htn_score"]
    df["diabetes_risk_score"] = df["dm_score"]
    df["fever_risk_score"]  = df["fever_score"]
    df["resp_risk_score"]   = df["resp_score"]

    return df


FEATURE_COLS = [
    "age_years", "gender_enc", "age_group",
    "temperature", "pulse", "respiratory_rate",
    "systole", "diastole", "spo2", "rbs",
    "height", "weight", "bmi",
    "pulse_pressure", "map", "bp_ratio",
    "htn1_flag", "htn2_flag", "elev_bp_flag",
    "dm_flag", "predm_flag", "rbs_high",
    "fever_flag", "hifever_flag",
    "low_spo2", "tachypnea", "tachycardia", "bradycardia",
    "underweight", "obese", "overweight",
    "is_uphc",
    "htn_score", "dm_score", "fever_score", "resp_score",
]


def load_and_prepare(excel_path: str):
    df = pd.read_excel(excel_path, sheet_name="Worksheet")
    df = df.dropna(subset=["complaint_name"])
    df = fix_zero_vitals(df)
    df = clip_outliers(df)
    df = engineer_features(df)
    df["disease_group"] = df["complaint_name"].apply(map_disease_group)

    X = df[FEATURE_COLS].copy()
    for col in X.columns:
        X[col] = pd.to_numeric(X[col], errors="coerce")

    # Fill NaN with median (per column)
    medians = X.median()
    X = X.fillna(medians)

    return X, df["disease_group"], df, medians
