from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split

from insurance_lapse_autoresearch import PROJECT_SLUG

ROOT = Path(__file__).resolve().parents[2]
RAW_DATA_PATH = ROOT / "data" / "Kaggle.csv"
PROJECT_DATA_DIR = ROOT / "data" / PROJECT_SLUG
OUTPUT_DIR = ROOT / "output" / PROJECT_SLUG
METADATA_PATH = PROJECT_DATA_DIR / "metadata.json"
TRAIN_PATH = PROJECT_DATA_DIR / "train.csv"
VAL_PATH = PROJECT_DATA_DIR / "val.csv"

RANDOM_SEED = 42
VALIDATION_FRACTION = 0.2
TOP_DECILE_FRACTION = 0.1
POSITIVE_STATUS = "Lapse"
PRIMARY_METRIC_WEIGHTS = {
    "auc_roc": 0.7,
    "precision_at_top_decile": 0.3,
}

RENAME_MAP = {
    "CHANNEL1": "channel1",
    "CHANNEL2": "channel2",
    "CHANNEL3": "channel3",
    "ENTRY AGE": "entry_age",
    "SEX": "sex",
    "POLICY TYPE 1": "policy_type_1",
    "POLICY TYPE 2": "policy_type_2",
    "POLICY TYPE 3": "policy_type_3",
    "PAYMENT MODE": "payment_mode",
    "POLICY STATUS": "policy_status",
    "BENEFIT": "benefit",
    "NON LAPSE GUARANTEED": "non_lapse_guaranteed",
    "SUBSTANDARD RISK": "substandard_risk",
    "NUMBER OF ADVANCE PREMIUM": "number_of_advance_premium",
    "INITIAL BENEFIT": "initial_benefit",
    "Full Benefit?": "full_benefit_flag",
    "Policy Year (Decimal)": "policy_year_decimal",
    "Policy Year": "policy_year",
    "Premium": "premium",
    "Issue Date": "issue_date",
}

CATEGORICAL_CODE_COLUMNS = [
    "channel1",
    "channel2",
    "channel3",
    "policy_type_1",
    "policy_type_2",
    "policy_type_3",
    "payment_mode",
    "non_lapse_guaranteed",
    "full_benefit_flag",
]


def ensure_directories() -> None:
    PROJECT_DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def precision_at_fraction(
    y_true: pd.Series | np.ndarray,
    y_score: pd.Series | np.ndarray,
    fraction: float = TOP_DECILE_FRACTION,
) -> float:
    truth = np.asarray(y_true, dtype=int)
    score = np.asarray(y_score, dtype=float)
    top_k = max(1, int(np.ceil(len(score) * fraction)))
    ranked_idx = np.argsort(-score, kind="mergesort")[:top_k]
    return float(truth[ranked_idx].mean())


def evaluate_predictions(
    y_true: pd.Series | np.ndarray,
    y_score: pd.Series | np.ndarray,
) -> dict[str, float]:
    auc_roc = float(roc_auc_score(y_true, y_score))
    precision_top_decile = precision_at_fraction(y_true, y_score, TOP_DECILE_FRACTION)
    primary_metric = (
        PRIMARY_METRIC_WEIGHTS["auc_roc"] * auc_roc
        + PRIMARY_METRIC_WEIGHTS["precision_at_top_decile"] * precision_top_decile
    )
    return {
        "primary_metric": float(primary_metric),
        "auc_roc": auc_roc,
        "precision_at_top_decile": float(precision_top_decile),
    }


def load_raw_frame() -> pd.DataFrame:
    frame = pd.read_csv(RAW_DATA_PATH).rename(columns=RENAME_MAP)
    frame["target_lapse"] = (frame["policy_status"] == POSITIVE_STATUS).astype(int)
    return frame


def build_domain_features(frame: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, float]]:
    prepared = frame.copy()
    issue_timestamp = pd.to_datetime(prepared["issue_date"], format="%y-%b", errors="coerce")

    benefit_median = float(prepared["benefit"].median())
    premium_median = float(prepared["premium"].median())

    prepared["benefit_missing_flag"] = prepared["benefit"].isna().astype(int)
    prepared["premium_missing_flag"] = prepared["premium"].isna().astype(int)
    prepared["benefit"] = prepared["benefit"].fillna(benefit_median)
    prepared["premium"] = prepared["premium"].fillna(premium_median)
    prepared["substandard_risk"] = prepared["substandard_risk"].fillna(0.0)
    prepared["initial_benefit"] = prepared["initial_benefit"].fillna(0.0)

    prepared["issue_year"] = issue_timestamp.dt.year.fillna(0).astype(int).astype(str)
    prepared["issue_month"] = issue_timestamp.dt.month.fillna(0).astype(int).astype(str)
    prepared["issue_quarter"] = issue_timestamp.dt.quarter.fillna(0).astype(int).astype(str)

    prepared["age_band"] = pd.cut(
        prepared["entry_age"],
        bins=[0, 25, 35, 45, 55, 65, 120],
        labels=["18-25", "26-35", "36-45", "46-55", "56-65", "66+"],
        include_lowest=True,
    ).astype("string").fillna("unknown")
    prepared["policy_months_in_force"] = (prepared["policy_year_decimal"] * 12.0).round(1)
    prepared["advance_premium_flag"] = (prepared["number_of_advance_premium"] > 0).astype(int)
    prepared["substandard_flag"] = (prepared["substandard_risk"] != 0).astype(int)
    prepared["has_initial_benefit"] = (prepared["initial_benefit"] > 0).astype(int)
    prepared["channel_signature"] = (
        prepared["channel1"].astype(str)
        + "-"
        + prepared["channel2"].astype(str)
        + "-"
        + prepared["channel3"].astype(str)
    )
    prepared["policy_type_signature"] = (
        prepared["policy_type_1"].astype(str)
        + "-"
        + prepared["policy_type_2"].astype(str)
        + "-"
        + prepared["policy_type_3"].astype(str)
    )

    benefit_per_thousand = (prepared["benefit"] / 1000.0).replace(0, np.nan)
    prepared["premium_per_1k_benefit"] = (
        prepared["premium"] / benefit_per_thousand
    ).replace([np.inf, -np.inf], np.nan).fillna(0.0)

    baseline_benefit = np.where(
        prepared["initial_benefit"] > 0,
        prepared["initial_benefit"],
        np.clip(prepared["benefit"], 1.0, None),
    )
    prepared["benefit_change_ratio"] = (
        (prepared["benefit"] - prepared["initial_benefit"]) / baseline_benefit
    ).replace([np.inf, -np.inf], 0.0).fillna(0.0)

    for column in CATEGORICAL_CODE_COLUMNS:
        prepared[column] = prepared[column].astype(str)

    categorical_features = [
        "channel1",
        "channel2",
        "channel3",
        "sex",
        "policy_type_1",
        "policy_type_2",
        "policy_type_3",
        "payment_mode",
        "non_lapse_guaranteed",
        "full_benefit_flag",
        "issue_year",
        "issue_month",
        "issue_quarter",
        "age_band",
        "channel_signature",
        "policy_type_signature",
    ]
    numeric_features = [
        "entry_age",
        "benefit",
        "substandard_risk",
        "number_of_advance_premium",
        "initial_benefit",
        "policy_year_decimal",
        "policy_year",
        "premium",
        "benefit_missing_flag",
        "premium_missing_flag",
        "policy_months_in_force",
        "advance_premium_flag",
        "substandard_flag",
        "has_initial_benefit",
        "premium_per_1k_benefit",
        "benefit_change_ratio",
    ]

    feature_frame = prepared[categorical_features + numeric_features + ["target_lapse"]].copy()
    imputations = {
        "benefit_median": benefit_median,
        "premium_median": premium_median,
    }
    metadata = {
        "categorical_features": categorical_features,
        "numeric_features": numeric_features,
        "target_column": "target_lapse",
        "positive_status": POSITIVE_STATUS,
        "primary_metric_weights": PRIMARY_METRIC_WEIGHTS,
        "top_decile_fraction": TOP_DECILE_FRACTION,
        "validation_fraction": VALIDATION_FRACTION,
        "random_seed": RANDOM_SEED,
        "imputations": imputations,
    }
    return feature_frame, metadata


def write_metadata(metadata: dict[str, object]) -> None:
    METADATA_PATH.write_text(json.dumps(metadata, indent=2), encoding="utf-8")


def prepare_dataset() -> dict[str, object]:
    ensure_directories()
    raw_frame = load_raw_frame()
    prepared_frame, metadata = build_domain_features(raw_frame)

    train_frame, val_frame = train_test_split(
        prepared_frame,
        test_size=VALIDATION_FRACTION,
        stratify=prepared_frame["target_lapse"],
        random_state=RANDOM_SEED,
    )

    train_frame = train_frame.sort_index().reset_index(drop=True)
    val_frame = val_frame.sort_index().reset_index(drop=True)

    train_frame.to_csv(TRAIN_PATH, index=False)
    val_frame.to_csv(VAL_PATH, index=False)
    write_metadata(metadata)

    return {
        "train_rows": len(train_frame),
        "validation_rows": len(val_frame),
        "positive_rate": float(raw_frame["target_lapse"].mean()),
        "metadata_path": str(METADATA_PATH),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Prepare cached data artifacts for lapse autoresearch.")
    return parser.parse_args()


def main() -> None:
    parse_args()
    summary = prepare_dataset()
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()