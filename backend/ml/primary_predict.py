from __future__ import annotations

import json
import pickle
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from backend.ml.train_xgboost_primary import CONDITION_LABELS, build_feature_frame


PRIMARY_DIR = Path(__file__).resolve().parent / "models" / "primary"

_models: dict[str, Any] = {}
_loaded = False


class PrimaryModelUnavailable(RuntimeError):
    pass


def _load_primary() -> None:
    global _loaded, _models
    if _loaded:
        return

    required = [
        "xgb_multiclass.pkl",
        "label_encoder.pkl",
        "feature_cols.pkl",
        "binary_thresholds.json",
    ]
    missing = [name for name in required if not (PRIMARY_DIR / name).exists()]
    missing += [f"{cond}_xgb.pkl" for cond in CONDITION_LABELS if not (PRIMARY_DIR / f"{cond}_xgb.pkl").exists()]
    if missing:
        raise PrimaryModelUnavailable(f"Primary model artifacts missing: {', '.join(missing)}")

    with (PRIMARY_DIR / "xgb_multiclass.pkl").open("rb") as f:
        _models["multiclass"] = pickle.load(f)
    with (PRIMARY_DIR / "label_encoder.pkl").open("rb") as f:
        _models["label_encoder"] = pickle.load(f)
    with (PRIMARY_DIR / "feature_cols.pkl").open("rb") as f:
        _models["feature_cols"] = pickle.load(f)
    with (PRIMARY_DIR / "binary_thresholds.json").open(encoding="utf-8") as f:
        _models["thresholds"] = json.load(f)

    _models["binary"] = {}
    for cond in CONDITION_LABELS:
        with (PRIMARY_DIR / f"{cond}_xgb.pkl").open("rb") as f:
            _models["binary"][cond] = pickle.load(f)

    _loaded = True


def _num(patient: dict, key: str) -> float:
    try:
        value = patient.get(key)
        if value is None or value == "":
            return np.nan
        return float(value)
    except (TypeError, ValueError):
        return np.nan


def _range_or_nan(value: float, low: float, high: float, *, zero_missing: bool = True) -> float:
    if np.isnan(value):
        return np.nan
    if zero_missing and value == 0:
        return np.nan
    if value < low or value > high:
        return np.nan
    return value


def _live_row(patient: dict) -> pd.DataFrame:
    temperature = _range_or_nan(_num(patient, "temperature"), 90, 110)
    pulse = _range_or_nan(_num(patient, "pulse"), 30, 220)
    respiratory_rate = _range_or_nan(_num(patient, "respiratory_rate"), 5, 80)
    systole = _range_or_nan(_num(patient, "systole"), 50, 260)
    diastole = _range_or_nan(_num(patient, "diastole"), 30, 160)
    spo2 = _range_or_nan(_num(patient, "spo2"), 50, 100)
    rbs = _range_or_nan(_num(patient, "rbs"), 30, 700)
    height = _range_or_nan(_num(patient, "height"), 50, 230)
    weight = _range_or_nan(_num(patient, "weight"), 2, 250)
    bmi = _range_or_nan(_num(patient, "bmi"), 8, 80)

    if np.isnan(bmi) and not np.isnan(height) and not np.isnan(weight) and height > 0:
        bmi = round(weight / ((height / 100) ** 2), 2)

    if not np.isnan(temperature) and 97.9 <= temperature <= 98.1:
        temperature = np.nan
    if not np.isnan(systole) and not np.isnan(diastole) and 119 <= systole <= 121 and 79 <= diastole <= 81:
        systole = np.nan
        diastole = np.nan
    if not np.isnan(respiratory_rate) and 17.9 <= respiratory_rate <= 18.1:
        respiratory_rate = np.nan
    if not np.isnan(spo2) and spo2 in {99, 100}:
        spo2 = np.nan

    row = {
        "age_years": _range_or_nan(_num(patient, "age"), 0, 120, zero_missing=False),
        "gender": str(patient.get("gender") or "U").upper(),
        "district": str(patient.get("district") or "UNKNOWN").upper(),
        "facility_type": str(patient.get("type") or "UNKNOWN").upper(),
        "temperature": temperature,
        "pulse": pulse,
        "respiratory_rate": respiratory_rate,
        "systole": systole,
        "diastole": diastole,
        "spo2": spo2,
        "rbs": rbs,
        "height": height,
        "weight": weight,
        "bmi": bmi,
        "temperature_measured": int(not np.isnan(temperature)),
        "pulse_measured": int(not np.isnan(pulse)),
        "respiratory_rate_measured": int(not np.isnan(respiratory_rate)),
        "bp_measured": int(not np.isnan(systole) and not np.isnan(diastole)),
        "spo2_measured": int(not np.isnan(spo2)),
        "rbs_measured": int(not np.isnan(rbs)),
        "anthropometrics_measured": int(not np.isnan(height) and not np.isnan(weight)),
    }
    measured = [
        "temperature_measured",
        "pulse_measured",
        "respiratory_rate_measured",
        "bp_measured",
        "spo2_measured",
        "rbs_measured",
        "anthropometrics_measured",
    ]
    row["measured_vital_count"] = sum(row[key] for key in measured)
    return pd.DataFrame([row])


def _compatible_conditions(row: pd.Series) -> set[str]:
    compatible = set()

    systole = row.get("systole")
    diastole = row.get("diastole")
    rbs = row.get("rbs")
    temperature = row.get("temperature")
    spo2 = row.get("spo2")
    respiratory_rate = row.get("respiratory_rate")

    if row.get("bp_measured") and (
        (pd.notna(systole) and systole >= 140)
        or (pd.notna(diastole) and diastole >= 90)
    ):
        compatible.add("htn")

    if row.get("rbs_measured") and pd.notna(rbs) and rbs >= 140:
        compatible.add("dm")

    if row.get("temperature_measured") and pd.notna(temperature) and temperature >= 99.5:
        compatible.add("fever")

    if (
        (row.get("spo2_measured") and pd.notna(spo2) and spo2 < 95)
        or (row.get("respiratory_rate_measured") and pd.notna(respiratory_rate) and respiratory_rate >= 24)
    ):
        compatible.add("resp")

    return compatible


def predict_primary(patient: dict) -> dict:
    _load_primary()

    row = _live_row(patient)
    features = build_feature_frame(row, feature_cols=_models["feature_cols"])
    compatible = _compatible_conditions(row.iloc[0])

    binary_scores = {}
    active_scores = {}
    for cond, model in _models["binary"].items():
        probability = float(model.predict_proba(features)[0, 1])
        label = CONDITION_LABELS[cond]
        threshold = float(_models["thresholds"].get(cond, 0.5))
        binary_scores[label] = round(probability, 4)
        if cond in compatible and probability >= threshold:
            active_scores[label] = probability

    le = _models["label_encoder"]
    mc_probability = _models["multiclass"].predict_proba(features)[0]
    multiclass_probs = {
        label: round(float(prob), 4)
        for label, prob in zip(le.classes_, mc_probability)
    }

    if active_scores:
        predicted = max(active_scores, key=active_scores.get)
        confidence = active_scores[predicted]
        decision = "binary_classifier"
    else:
        predicted = le.inverse_transform([int(np.argmax(mc_probability))])[0]
        confidence = float(np.max(mc_probability))
        decision = "multiclass_fallback"

    display_scores = {
        CONDITION_LABELS[cond]: binary_scores[CONDITION_LABELS[cond]]
        for cond in compatible
        if CONDITION_LABELS[cond] in binary_scores
    }
    if predicted not in display_scores:
        display_scores[predicted] = round(confidence, 4)

    return {
        "predicted_disease": predicted,
        "confidence": round(float(confidence), 4),
        "source": "XGBoost Primary",
        "model_decision": decision,
        "all_probabilities": display_scores,
        "binary_scores": binary_scores,
        "multiclass_probabilities": multiclass_probs,
    }
