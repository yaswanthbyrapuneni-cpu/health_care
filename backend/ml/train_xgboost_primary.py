"""
Train the primary XGBoost model stack on the cleaned training dataset.

Outputs are written under:
  backend/ml/models/primary/

The existing LightGBM artifacts in backend/ml/models/ are not modified.

Run from the repository root:
  python -m backend.ml.train_xgboost_primary
"""

from __future__ import annotations

import argparse
import json
import pickle
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.preprocessing import LabelEncoder
from xgboost import XGBClassifier

from backend.ml.clean_dataset import DEFAULT_OUTPUT_DIR, clean_dataset, write_outputs


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CLEANED_DATA = DEFAULT_OUTPUT_DIR / "cleaned_training_data.csv"
PRIMARY_DIR = Path(__file__).resolve().parent / "models" / "primary"
RANDOM_STATE = 42

CONDITION_LABELS = {
    "htn": "Hypertension / CVD",
    "dm": "Diabetes",
    "fever": "Fever / Infection",
    "resp": "Respiratory",
}

NUMERIC_INPUTS = [
    "age_years",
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
]

CATEGORICAL_INPUTS = ["gender", "facility_type", "district"]


def _ensure_cleaned_data(path: Path) -> Path:
    if path.exists():
        return path
    cleaned, report = clean_dataset()
    data_path, _ = write_outputs(cleaned, report, DEFAULT_OUTPUT_DIR)
    return data_path


def _to_float(df: pd.DataFrame, column: str) -> pd.Series:
    if column not in df.columns:
        return pd.Series(np.nan, index=df.index, dtype="float64")
    return pd.to_numeric(df[column], errors="coerce")


def _flag(mask: pd.Series) -> pd.Series:
    return mask.fillna(False).astype(int)


def build_feature_frame(df: pd.DataFrame, feature_cols: list[str] | None = None) -> pd.DataFrame:
    """Build model features from cleaned rows, optionally aligning to saved columns."""
    work = pd.DataFrame(index=df.index)

    for column in NUMERIC_INPUTS:
        work[column] = _to_float(df, column)

    systole = work["systole"]
    diastole = work["diastole"]
    temperature = work["temperature"]
    pulse = work["pulse"]
    rr = work["respiratory_rate"]
    spo2 = work["spo2"]
    rbs = work["rbs"]
    bmi = work["bmi"]
    age = work["age_years"]

    work["age_group"] = pd.cut(
        age,
        bins=[0, 18, 35, 50, 65, 120],
        labels=[0, 1, 2, 3, 4],
        include_lowest=True,
    ).astype("float64")
    work["pulse_pressure"] = systole - diastole
    work["map"] = diastole + (work["pulse_pressure"] / 3.0)
    work["bp_ratio"] = systole / diastole.replace(0, np.nan)

    work["htn1_flag"] = _flag((systole >= 140) | (diastole >= 90))
    work["htn2_flag"] = _flag((systole >= 160) | (diastole >= 100))
    work["elev_bp_flag"] = _flag((systole >= 130) | (diastole >= 80))
    work["dm_flag"] = _flag(rbs >= 200)
    work["predm_flag"] = _flag((rbs >= 140) & (rbs < 200))
    work["rbs_high"] = _flag(rbs >= 126)
    work["fever_flag"] = _flag(temperature >= 99.5)
    work["hifever_flag"] = _flag(temperature >= 101.0)
    work["low_spo2"] = _flag(spo2 < 95)
    work["tachypnea"] = _flag(rr > 20)
    work["tachycardia"] = _flag(pulse > 100)
    work["bradycardia"] = _flag(pulse < 60)
    work["underweight"] = _flag((bmi > 0) & (bmi < 18.5))
    work["obese"] = _flag(bmi >= 30)
    work["overweight"] = _flag((bmi >= 25) & (bmi < 30))

    work["htn_score"] = (
        work["htn1_flag"] * 3
        + work["htn2_flag"] * 2
        + work["elev_bp_flag"]
        + work["obese"]
        + _flag(age > 50)
        + work["bp_measured"]
    )
    work["dm_score"] = (
        work["dm_flag"] * 4
        + work["predm_flag"] * 2
        + work["rbs_high"]
        + work["obese"]
        + _flag(age > 40)
        + work["rbs_measured"]
    )
    work["fever_score"] = (
        work["fever_flag"] * 3
        + work["hifever_flag"] * 2
        + work["tachycardia"]
        + work["temperature_measured"]
    )
    work["resp_score"] = (
        work["low_spo2"] * 3
        + work["tachypnea"] * 2
        + work["tachycardia"]
        + work["spo2_measured"]
        + work["respiratory_rate_measured"]
    )

    categories = pd.DataFrame(index=df.index)
    for column in CATEGORICAL_INPUTS:
        if column in df.columns:
            categories[column] = df[column].fillna("UNKNOWN").astype(str).str.upper()
        else:
            categories[column] = "UNKNOWN"
    cat_features = pd.get_dummies(categories, columns=CATEGORICAL_INPUTS, prefix=CATEGORICAL_INPUTS, dtype=int)

    features = pd.concat([work, cat_features], axis=1)
    features = features.replace([np.inf, -np.inf], np.nan)
    features = features.apply(pd.to_numeric, errors="coerce")

    if feature_cols is not None:
        features = features.reindex(columns=feature_cols, fill_value=0)

    return features


def group_train_valid_test_split(df: pd.DataFrame, target_column: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    groups = df["patient_key"].fillna(df["source_row_id"].astype(str)).astype(str)

    first_split = GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=RANDOM_STATE)
    train_valid_idx, test_idx = next(first_split.split(df, df[target_column], groups))

    train_valid = df.iloc[train_valid_idx]
    train_valid_groups = groups.iloc[train_valid_idx]
    second_split = GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=RANDOM_STATE)
    train_rel_idx, valid_rel_idx = next(second_split.split(train_valid, train_valid[target_column], train_valid_groups))

    train_idx = train_valid_idx[train_rel_idx]
    valid_idx = train_valid_idx[valid_rel_idx]
    return train_idx, valid_idx, test_idx


def _class_weights(y: np.ndarray) -> np.ndarray:
    classes, counts = np.unique(y, return_counts=True)
    total = len(y)
    weights = {cls: total / (len(classes) * count) for cls, count in zip(classes, counts)}
    return np.array([weights[v] for v in y], dtype="float64")


def _best_threshold(y_true: np.ndarray, probabilities: np.ndarray) -> tuple[float, float, float]:
    best_threshold = 0.5
    best_balanced = -1.0
    best_f1 = -1.0
    for threshold in np.arange(0.20, 0.81, 0.01):
        pred = (probabilities >= threshold).astype(int)
        balanced = balanced_accuracy_score(y_true, pred)
        f1 = f1_score(y_true, pred, zero_division=0)
        if balanced > best_balanced or (balanced == best_balanced and f1 > best_f1):
            best_balanced = balanced
            best_f1 = f1
            best_threshold = float(round(threshold, 2))
    return best_threshold, float(round(best_balanced, 4)), float(round(best_f1, 4))


def _binary_metrics(y_true: np.ndarray, probabilities: np.ndarray, threshold: float) -> dict[str, Any]:
    pred = (probabilities >= threshold).astype(int)
    try:
        auc = roc_auc_score(y_true, probabilities)
    except ValueError:
        auc = 0.0
    return {
        "threshold": round(float(threshold), 2),
        "accuracy": round(float(accuracy_score(y_true, pred)), 4),
        "balanced_accuracy": round(float(balanced_accuracy_score(y_true, pred)), 4),
        "precision": round(float(precision_score(y_true, pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, pred, zero_division=0)), 4),
        "auc": round(float(auc), 4),
        "confusion_matrix": confusion_matrix(y_true, pred).tolist(),
    }


def _binary_model(scale_pos_weight: float) -> XGBClassifier:
    return XGBClassifier(
        objective="binary:logistic",
        eval_metric="logloss",
        n_estimators=450,
        learning_rate=0.035,
        max_depth=4,
        min_child_weight=3,
        subsample=0.88,
        colsample_bytree=0.88,
        reg_alpha=0.1,
        reg_lambda=1.4,
        scale_pos_weight=scale_pos_weight,
        tree_method="hist",
        random_state=RANDOM_STATE,
        n_jobs=-1,
    )


def _condition_subset_mask(df: pd.DataFrame, label: str, condition: str) -> pd.Series:
    """Keep all positives plus high-confidence negatives for a condition."""
    positive = df["training_label"].astype(str).eq(label) if "training_label" in df.columns else df["disease_group"].astype(str).eq(label)

    if condition == "htn":
        clean_negative = (
            df["bp_measured"].eq(1)
            & pd.to_numeric(df["systole"], errors="coerce").lt(130)
            & pd.to_numeric(df["diastole"], errors="coerce").lt(85)
        )
    elif condition == "dm":
        clean_negative = (
            df["rbs_measured"].eq(1)
            & pd.to_numeric(df["rbs"], errors="coerce").lt(126)
        )
    elif condition == "fever":
        clean_negative = (
            df["temperature_measured"].eq(1)
            & pd.to_numeric(df["temperature"], errors="coerce").lt(99.0)
        )
    elif condition == "resp":
        rr = pd.to_numeric(df["respiratory_rate"], errors="coerce")
        spo2 = pd.to_numeric(df["spo2"], errors="coerce")
        clean_negative = (
            (df["spo2_measured"].eq(1) & spo2.ge(95))
            | (df["respiratory_rate_measured"].eq(1) & rr.lt(20))
        )
    else:
        clean_negative = pd.Series(False, index=df.index)

    return (positive | (clean_negative & ~positive)).fillna(False)


def _multiclass_model(num_class: int) -> XGBClassifier:
    return XGBClassifier(
        objective="multi:softprob",
        num_class=num_class,
        eval_metric="mlogloss",
        n_estimators=500,
        learning_rate=0.035,
        max_depth=4,
        min_child_weight=3,
        subsample=0.88,
        colsample_bytree=0.88,
        reg_alpha=0.1,
        reg_lambda=1.4,
        tree_method="hist",
        random_state=RANDOM_STATE,
        n_jobs=-1,
    )


def train_primary(cleaned_data_path: Path = DEFAULT_CLEANED_DATA, output_dir: Path = PRIMARY_DIR) -> dict[str, Any]:
    cleaned_data_path = _ensure_cleaned_data(cleaned_data_path)
    df = pd.read_csv(cleaned_data_path)
    target_column = "training_label" if "training_label" in df.columns else "disease_group"
    df = df[df[target_column].notna()].copy()

    train_idx, valid_idx, test_idx = group_train_valid_test_split(df, target_column)
    X = build_feature_frame(df)
    feature_cols = X.columns.tolist()

    y_labels = df[target_column].astype(str)
    X_train = X.iloc[train_idx]
    X_valid = X.iloc[valid_idx]
    X_test = X.iloc[test_idx]
    X_train_valid = X.iloc[np.concatenate([train_idx, valid_idx])]

    y_train_labels = y_labels.iloc[train_idx]
    y_valid_labels = y_labels.iloc[valid_idx]
    y_test_labels = y_labels.iloc[test_idx]
    y_train_valid_labels = y_labels.iloc[np.concatenate([train_idx, valid_idx])]

    output_dir.mkdir(parents=True, exist_ok=True)

    binary_metrics: dict[str, Any] = {}
    binary_thresholds: dict[str, float] = {}
    binary_models: dict[str, XGBClassifier] = {}

    for cond, label in CONDITION_LABELS.items():
        condition_mask = _condition_subset_mask(df, label, cond)
        condition_train_idx = train_idx[condition_mask.iloc[train_idx].values]
        condition_valid_idx = valid_idx[condition_mask.iloc[valid_idx].values]
        condition_train_valid_idx = np.concatenate([condition_train_idx, condition_valid_idx])
        condition_test_idx = test_idx[condition_mask.iloc[test_idx].values]

        y_train = (y_labels.iloc[condition_train_idx] == label).astype(int).values
        y_valid = (y_labels.iloc[condition_valid_idx] == label).astype(int).values
        y_test = (y_test_labels == label).astype(int).values
        y_condition_test = (y_labels.iloc[condition_test_idx] == label).astype(int).values
        y_train_valid = (y_labels.iloc[condition_train_valid_idx] == label).astype(int).values

        positives = int(y_train.sum())
        negatives = int(len(y_train) - positives)
        scale_pos_weight = negatives / max(positives, 1)

        threshold_model = _binary_model(scale_pos_weight)
        threshold_model.fit(X.iloc[condition_train_idx], y_train)
        valid_prob = threshold_model.predict_proba(X.iloc[condition_valid_idx])[:, 1]
        threshold, valid_balanced, valid_f1 = _best_threshold(y_valid, valid_prob)

        final_positives = int(y_train_valid.sum())
        final_negatives = int(len(y_train_valid) - final_positives)
        final_scale = final_negatives / max(final_positives, 1)
        model = _binary_model(final_scale)
        model.fit(X.iloc[condition_train_valid_idx], y_train_valid)

        test_prob = model.predict_proba(X_test)[:, 1]
        all_test_metrics = _binary_metrics(y_test, test_prob, threshold)
        condition_test_prob = model.predict_proba(X.iloc[condition_test_idx])[:, 1]
        clean_test_metrics = _binary_metrics(y_condition_test, condition_test_prob, threshold)
        metrics = dict(clean_test_metrics)
        metrics.update(
            {
                "validation_f1_at_threshold": valid_f1,
                "validation_balanced_accuracy_at_threshold": valid_balanced,
                "train_rows": int(len(y_train_valid)),
                "test_rows": int(len(y_test)),
                "clean_test_rows": int(len(y_condition_test)),
                "train_positives": int(y_train_valid.sum()),
                "test_positives": int(y_test.sum()),
                "clean_test_positives": int(y_condition_test.sum()),
                "scale_pos_weight": round(float(final_scale), 4),
                "benchmark": "condition_specific_clean_subset",
                "all_test_metrics": all_test_metrics,
                "clean_test_metrics": clean_test_metrics,
            }
        )

        binary_metrics[label] = metrics
        binary_thresholds[cond] = threshold
        binary_models[cond] = model
        with (output_dir / f"{cond}_xgb.pkl").open("wb") as f:
            pickle.dump(model, f)

    le = LabelEncoder()
    y_all = le.fit_transform(y_labels)
    y_train_valid = le.transform(y_train_valid_labels)
    y_test = le.transform(y_test_labels)
    sample_weight = _class_weights(y_train_valid)

    mc_model = _multiclass_model(num_class=len(le.classes_))
    mc_model.fit(X_train_valid, y_train_valid, sample_weight=sample_weight)
    mc_pred = mc_model.predict(X_test)
    mc_proba = mc_model.predict_proba(X_test)

    multiclass_metrics = {
        "accuracy": round(float(accuracy_score(y_test, mc_pred)), 4),
        "balanced_accuracy": round(float(balanced_accuracy_score(y_test, mc_pred)), 4),
        "macro_f1": round(float(f1_score(y_test, mc_pred, average="macro", zero_division=0)), 4),
        "weighted_f1": round(float(f1_score(y_test, mc_pred, average="weighted", zero_division=0)), 4),
        "classification_report": classification_report(
            y_test,
            mc_pred,
            target_names=le.classes_,
            zero_division=0,
            output_dict=True,
        ),
        "confusion_matrix": confusion_matrix(y_test, mc_pred).tolist(),
    }

    with (output_dir / "xgb_multiclass.pkl").open("wb") as f:
        pickle.dump(mc_model, f)
    with (output_dir / "label_encoder.pkl").open("wb") as f:
        pickle.dump(le, f)
    with (output_dir / "feature_cols.pkl").open("wb") as f:
        pickle.dump(feature_cols, f)
    with (output_dir / "binary_thresholds.json").open("w", encoding="utf-8") as f:
        json.dump(binary_thresholds, f, indent=2)
        f.write("\n")

    overall_binary_balanced = float(np.mean([m["balanced_accuracy"] for m in binary_metrics.values()]))
    overall_all_test_balanced = float(np.mean([m["all_test_metrics"]["balanced_accuracy"] for m in binary_metrics.values()]))
    metrics_out = {
        "model": "XGBoost primary binary ensemble + multiclass fallback",
        "cleaned_data_path": str(cleaned_data_path),
        "target_column": target_column,
        "created_at_utc": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "random_state": RANDOM_STATE,
        "rows": int(len(df)),
        "n_features": int(len(feature_cols)),
        "classes": le.classes_.tolist(),
        "split": {
            "train_rows": int(len(train_idx)),
            "validation_rows": int(len(valid_idx)),
            "test_rows": int(len(test_idx)),
            "train_patient_keys": int(df.iloc[train_idx]["patient_key"].nunique(dropna=True)),
            "validation_patient_keys": int(df.iloc[valid_idx]["patient_key"].nunique(dropna=True)),
            "test_patient_keys": int(df.iloc[test_idx]["patient_key"].nunique(dropna=True)),
        },
        "binary_classifiers": binary_metrics,
        "multiclass": multiclass_metrics,
        "overall_binary_balanced_accuracy": round(overall_binary_balanced, 4),
        "overall_binary_all_rows_balanced_accuracy": round(overall_all_test_balanced, 4),
        "feature_columns": feature_cols,
    }

    with (output_dir / "metrics.json").open("w", encoding="utf-8") as f:
        json.dump(metrics_out, f, indent=2)
        f.write("\n")

    metadata = {
        "model_family": "xgboost",
        "artifact_version": 1,
        "feature_builder": "backend.ml.train_xgboost_primary.build_feature_frame",
        "binary_model_files": {cond: f"{cond}_xgb.pkl" for cond in CONDITION_LABELS},
        "multiclass_model_file": "xgb_multiclass.pkl",
        "label_encoder_file": "label_encoder.pkl",
        "feature_cols_file": "feature_cols.pkl",
        "thresholds_file": "binary_thresholds.json",
        "metrics_file": "metrics.json",
    }
    with (output_dir / "metadata.json").open("w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)
        f.write("\n")

    print("=" * 72)
    print("XGBoost primary model training complete")
    print("=" * 72)
    print(f"Cleaned rows: {len(df)}")
    print(f"Features: {len(feature_cols)}")
    print(f"Train / validation / test rows: {len(train_idx)} / {len(valid_idx)} / {len(test_idx)}")
    print("\nBinary classifiers:")
    for label, metrics in binary_metrics.items():
        print(
            f"  {label:24s} clean_bal_acc={metrics['balanced_accuracy'] * 100:5.1f}% "
            f"all_bal_acc={metrics['all_test_metrics']['balanced_accuracy'] * 100:5.1f}% "
            f"f1={metrics['f1']:.3f} recall={metrics['recall']:.3f} "
            f"auc={metrics['auc']:.3f} threshold={metrics['threshold']:.2f}"
        )
    print(
        f"\nMulticlass fallback: bal_acc={multiclass_metrics['balanced_accuracy'] * 100:.1f}% "
        f"macro_f1={multiclass_metrics['macro_f1']:.3f}"
    )
    print(f"Artifacts saved to: {output_dir}")

    return metrics_out


def main() -> None:
    parser = argparse.ArgumentParser(description="Train the primary XGBoost model stack.")
    parser.add_argument("--cleaned-data", type=Path, default=DEFAULT_CLEANED_DATA, help="Cleaned training CSV path.")
    parser.add_argument("--output-dir", type=Path, default=PRIMARY_DIR, help="Output artifact directory.")
    args = parser.parse_args()
    train_primary(args.cleaned_data, args.output_dir)


if __name__ == "__main__":
    main()
