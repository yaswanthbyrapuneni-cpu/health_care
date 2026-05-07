"""
Create a reproducible cleaned training dataset from the raw AP health Excel file.

The raw Excel file is treated as immutable source data. This script writes:
  - backend/ml/data/cleaned_training_data.csv
  - backend/ml/data/data_quality_report.json

Run from the repository root:
  python -m backend.ml.clean_dataset
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from backend.ml.preprocess import map_disease_group


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = REPO_ROOT / "Dataset for Disease Tracking.xlsx"
DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parent / "data"
DEFAULT_SHEET = "Worksheet"

TRAINING_COLUMNS = [
    "source_row_id",
    "patient_key",
    "visit_date",
    "age_years",
    "gender",
    "district",
    "mandal",
    "facility_type",
    "temperature",
    "pulse",
    "respiratory_rate",
    "systole",
    "diastole",
    "spo2",
    "rbs",
    "height",
    "weight",
    "bmi",
    "temperature_measured",
    "pulse_measured",
    "respiratory_rate_measured",
    "bp_measured",
    "spo2_measured",
    "rbs_measured",
    "anthropometrics_measured",
    "measured_vital_count",
    "complaint_name_clean",
    "disease_group",
    "training_label",
    "training_label_source",
]


def _normalize_text(value: Any) -> str | None:
    if pd.isna(value):
        return None
    text = re.sub(r"\s+", " ", str(value).strip())
    if not text or text.lower() in {"nan", "none", "null"}:
        return None
    return text


def _normalize_upper(value: Any) -> str | None:
    text = _normalize_text(value)
    return text.upper() if text else None


def _hash_patient_id(value: Any) -> str | None:
    text = _normalize_text(value)
    if not text:
        return None
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _extract_visit_date(op_id: Any) -> pd.Timestamp:
    text = _normalize_text(op_id)
    if not text:
        return pd.NaT
    matches = re.findall(r"(\d{8})", text)
    for token in reversed(matches):
        parsed = pd.to_datetime(token, format="%Y%m%d", errors="coerce")
        if pd.notna(parsed):
            return parsed
    return pd.NaT


def _age_from_dob(dob: pd.Timestamp, visit_date: pd.Timestamp) -> float:
    ref = visit_date if pd.notna(visit_date) else pd.Timestamp(datetime.utcnow().date())
    years = ref.year - dob.year - ((ref.month, ref.day) < (dob.month, dob.day))
    return float(max(0, years))


def _parse_age(value: Any, visit_date: pd.Timestamp) -> float:
    if pd.isna(value):
        return np.nan

    if isinstance(value, (datetime, date, pd.Timestamp)):
        return _age_from_dob(pd.Timestamp(value), visit_date)

    text = _normalize_text(value)
    if not text:
        return np.nan

    number = pd.to_numeric(text, errors="coerce")
    if pd.notna(number):
        number = float(number)
        if 0 <= number <= 120:
            return number
        if 1900 <= number <= datetime.utcnow().year:
            return _age_from_dob(pd.Timestamp(date(int(number), 1, 1)), visit_date)

    parsed = pd.to_datetime(text, errors="coerce")
    if pd.notna(parsed):
        return _age_from_dob(parsed, visit_date)

    return np.nan


def _numeric(df: pd.DataFrame, column: str) -> pd.Series:
    if column not in df.columns:
        return pd.Series(np.nan, index=df.index, dtype="float64")
    return pd.to_numeric(df[column], errors="coerce")


def _clean_range(
    values: pd.Series,
    *,
    lo: float,
    hi: float,
    zero_is_missing: bool = True,
) -> pd.Series:
    clean = values.astype("float64").copy()
    if zero_is_missing:
        clean = clean.mask(clean == 0)
    return clean.where(clean.between(lo, hi))


def _bool_int(mask: pd.Series) -> pd.Series:
    return mask.fillna(False).astype(int)


def _value_counts(series: pd.Series, limit: int = 15) -> dict[str, int]:
    counts = series.value_counts(dropna=False).head(limit)
    return {str(k): int(v) for k, v in counts.items()}


def _missing_counts(df: pd.DataFrame, columns: list[str]) -> dict[str, int]:
    return {col: int(df[col].isna().sum()) for col in columns if col in df.columns}


def clean_dataset(input_path: Path = DEFAULT_INPUT, sheet_name: str = DEFAULT_SHEET) -> tuple[pd.DataFrame, dict[str, Any]]:
    raw = pd.read_excel(input_path, sheet_name=sheet_name)
    raw = raw.copy()
    raw["source_row_id"] = np.arange(len(raw))

    duplicate_op_id = int(raw["op_id"].duplicated().sum()) if "op_id" in raw.columns else 0
    raw = raw.drop_duplicates(subset=["op_id"], keep="first") if "op_id" in raw.columns else raw

    visit_dates = raw["op_id"].apply(_extract_visit_date) if "op_id" in raw.columns else pd.Series(pd.NaT, index=raw.index)
    age_years = pd.Series(
        [_parse_age(age, visit_date) for age, visit_date in zip(raw.get("age", pd.Series(np.nan, index=raw.index)), visit_dates)],
        index=raw.index,
        dtype="float64",
    ).where(lambda s: s.between(0, 120))

    gender = raw.get("gender", pd.Series(index=raw.index, dtype="object")).apply(_normalize_upper)
    gender = gender.where(gender.isin(["M", "F"]), "U")

    label_source = raw.get("complaint_name", pd.Series(index=raw.index, dtype="object")).apply(_normalize_text)
    fallback_complaint = raw.get("complaint", pd.Series(index=raw.index, dtype="object")).apply(_normalize_text)
    label_source = label_source.fillna(fallback_complaint)
    complaint_clean = label_source.str.lower().str.strip()
    disease_group = label_source.apply(map_disease_group)

    vitals_raw = {
        "temperature": _numeric(raw, "temperature"),
        "pulse": _numeric(raw, "pulse"),
        "respiratory_rate": _numeric(raw, "respiratory_rate"),
        "systole": _numeric(raw, "systole"),
        "diastole": _numeric(raw, "diastole"),
        "spo2": _numeric(raw, "spo2"),
        "rbs": _numeric(raw, "rbs"),
        "height": _numeric(raw, "height"),
        "weight": _numeric(raw, "weight"),
        "bmi": _numeric(raw, "bmi"),
    }

    clean = pd.DataFrame(index=raw.index)
    clean["temperature"] = _clean_range(vitals_raw["temperature"], lo=90, hi=110)
    clean["pulse"] = _clean_range(vitals_raw["pulse"], lo=30, hi=220)
    clean["respiratory_rate"] = _clean_range(vitals_raw["respiratory_rate"], lo=5, hi=80)
    clean["systole"] = _clean_range(vitals_raw["systole"], lo=50, hi=260)
    clean["diastole"] = _clean_range(vitals_raw["diastole"], lo=30, hi=160)
    clean["spo2"] = _clean_range(vitals_raw["spo2"], lo=50, hi=100)
    clean["rbs"] = _clean_range(vitals_raw["rbs"], lo=30, hi=700)
    clean["height"] = _clean_range(vitals_raw["height"], lo=50, hi=230, zero_is_missing=True)
    clean["weight"] = _clean_range(vitals_raw["weight"], lo=2, hi=250, zero_is_missing=True)
    clean["bmi"] = _clean_range(vitals_raw["bmi"], lo=8, hi=80, zero_is_missing=True)

    temp_placeholder = clean["temperature"].between(97.9, 98.1)
    bp_placeholder = clean["systole"].between(119, 121) & clean["diastole"].between(79, 81)
    rr_placeholder = clean["respiratory_rate"].between(17.9, 18.1)
    spo2_placeholder = clean["spo2"].isin([99, 100])

    clean.loc[temp_placeholder, "temperature"] = np.nan
    clean.loc[bp_placeholder, ["systole", "diastole"]] = np.nan
    clean.loc[rr_placeholder, "respiratory_rate"] = np.nan
    clean.loc[spo2_placeholder, "spo2"] = np.nan

    calculated_bmi = clean["weight"] / ((clean["height"] / 100) ** 2)
    clean["bmi"] = clean["bmi"].fillna(calculated_bmi).round(2)
    clean["bmi"] = clean["bmi"].where(clean["bmi"].between(8, 80))

    output = pd.DataFrame(index=raw.index)
    output["source_row_id"] = raw["source_row_id"].astype(int)
    output["patient_key"] = raw.get("patient_id", pd.Series(index=raw.index, dtype="object")).apply(_hash_patient_id)
    output["visit_date"] = visit_dates.dt.strftime("%Y-%m-%d")
    output["age_years"] = age_years.round(2)
    output["gender"] = gender
    output["district"] = raw.get("district", pd.Series(index=raw.index, dtype="object")).apply(_normalize_upper)
    output["mandal"] = raw.get("mandal", pd.Series(index=raw.index, dtype="object")).apply(_normalize_upper)
    output["facility_type"] = raw.get("type", pd.Series(index=raw.index, dtype="object")).apply(_normalize_upper).fillna("UNKNOWN")

    for column in ["temperature", "pulse", "respiratory_rate", "systole", "diastole", "spo2", "rbs", "height", "weight", "bmi"]:
        output[column] = clean[column]

    output["temperature_measured"] = _bool_int(clean["temperature"].notna())
    output["pulse_measured"] = _bool_int(clean["pulse"].notna())
    output["respiratory_rate_measured"] = _bool_int(clean["respiratory_rate"].notna())
    output["bp_measured"] = _bool_int(clean["systole"].notna() & clean["diastole"].notna())
    output["spo2_measured"] = _bool_int(clean["spo2"].notna())
    output["rbs_measured"] = _bool_int(clean["rbs"].notna())
    output["anthropometrics_measured"] = _bool_int(clean["height"].notna() & clean["weight"].notna())
    measured_cols = [
        "temperature_measured",
        "pulse_measured",
        "respiratory_rate_measured",
        "bp_measured",
        "spo2_measured",
        "rbs_measured",
        "anthropometrics_measured",
    ]
    output["measured_vital_count"] = output[measured_cols].sum(axis=1).astype(int)

    output["complaint_name_clean"] = complaint_clean
    output["disease_group"] = disease_group
    output["training_label"] = disease_group
    output["training_label_source"] = "complaint"

    clinical_overrides = [
        ("clinical_fever", "Fever / Infection", clean["temperature"] >= 99.5),
        ("clinical_hypertension", "Hypertension / CVD", (clean["systole"] >= 140) | (clean["diastole"] >= 90)),
        ("clinical_diabetes", "Diabetes", clean["rbs"] >= 200),
        ("clinical_respiratory", "Respiratory", (clean["spo2"] < 95) | (clean["respiratory_rate"] >= 24)),
    ]
    for source, label, mask in clinical_overrides:
        mask = mask.fillna(False)
        output.loc[mask, "training_label"] = label
        output.loc[mask, "training_label_source"] = source

    rows_before_label_filter = len(output)
    output = output[output["complaint_name_clean"].notna()].copy()
    output = output[TRAINING_COLUMNS]

    vital_columns = ["temperature", "pulse", "respiratory_rate", "systole", "diastole", "spo2", "rbs", "height", "weight", "bmi"]
    report = {
        "input_path": str(input_path),
        "sheet_name": sheet_name,
        "raw_rows": int(len(raw)),
        "duplicate_op_id_rows_removed": duplicate_op_id,
        "rows_before_label_filter": int(rows_before_label_filter),
        "rows_after_label_filter": int(len(output)),
        "rows_dropped_missing_label": int(rows_before_label_filter - len(output)),
        "raw_missing_or_zero_counts": {
            column: {
                "missing": int(vitals_raw[column].isna().sum()),
                "zero": int((vitals_raw[column] == 0).sum()),
            }
            for column in vitals_raw
        },
        "placeholder_counts": {
            "temperature_98_0": int(temp_placeholder.sum()),
            "bp_120_80": int(bp_placeholder.sum()),
            "respiratory_rate_18": int(rr_placeholder.sum()),
            "spo2_99_or_100": int(spo2_placeholder.sum()),
        },
        "clean_missing_counts": _missing_counts(output, vital_columns),
        "measured_vital_count_distribution": _value_counts(output["measured_vital_count"].sort_values()),
        "disease_distribution": _value_counts(output["disease_group"], limit=20),
        "training_label_distribution": _value_counts(output["training_label"], limit=20),
        "training_label_source_distribution": _value_counts(output["training_label_source"], limit=20),
        "clinical_label_overrides": int((output["training_label_source"] != "complaint").sum()),
        "gender_distribution": _value_counts(output["gender"]),
        "facility_type_distribution": _value_counts(output["facility_type"]),
        "district_count": int(output["district"].nunique(dropna=True)),
        "patient_key_count": int(output["patient_key"].nunique(dropna=True)),
        "visit_date_min": str(pd.to_datetime(output["visit_date"], errors="coerce").min().date()),
        "visit_date_max": str(pd.to_datetime(output["visit_date"], errors="coerce").max().date()),
        "created_at_utc": datetime.utcnow().isoformat(timespec="seconds") + "Z",
    }

    return output.reset_index(drop=True), report


def write_outputs(cleaned: pd.DataFrame, report: dict[str, Any], output_dir: Path) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    data_path = output_dir / "cleaned_training_data.csv"
    report_path = output_dir / "data_quality_report.json"

    cleaned.to_csv(data_path, index=False)
    report = {**report, "cleaned_data_path": str(data_path), "report_path": str(report_path)}
    with report_path.open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
        f.write("\n")

    return data_path, report_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Clean the raw AP health dataset for model training.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="Path to the raw Excel dataset.")
    parser.add_argument("--sheet", default=DEFAULT_SHEET, help="Excel sheet name.")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR, help="Directory for cleaned outputs.")
    args = parser.parse_args()

    cleaned, report = clean_dataset(args.input, args.sheet)
    data_path, report_path = write_outputs(cleaned, report, args.output_dir)

    print(f"Cleaned rows: {len(cleaned)}")
    print(f"Cleaned data: {data_path}")
    print(f"Quality report: {report_path}")


if __name__ == "__main__":
    main()
