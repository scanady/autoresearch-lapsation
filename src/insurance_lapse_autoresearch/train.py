from __future__ import annotations

import argparse
import json
import shutil
import time
import hashlib
from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OrdinalEncoder

from insurance_lapse_autoresearch import PROJECT_SLUG
from insurance_lapse_autoresearch.prepare import evaluate_predictions

ROOT = Path(__file__).resolve().parents[2]
PROJECT_DATA_DIR = ROOT / "data" / PROJECT_SLUG
OUTPUT_DIR = ROOT / "output" / PROJECT_SLUG
RESULTS_PATH = OUTPUT_DIR / "results.jsonl"
CHECKPOINT_DIR = OUTPUT_DIR / "checkpoints"
CURRENT_MODEL_PATH = CHECKPOINT_DIR / "current_model.joblib"
BEST_MODEL_PATH = CHECKPOINT_DIR / "best_model.joblib"

EXPERIMENT_CONFIG = {
    "description": "HistGradientBoosting with an even smaller early-stopping holdout at the experiment-21 setting.",
    "model_family": "hist_gradient_boosting",
    "random_seed": 42,
    "train_fraction": 1.0,
    "min_keep_improvement": 0.0005,
    "snapshot_every": 25,
    "hist_gradient_boosting": {
        "learning_rate": 0.04,
        "max_depth": None,
        "max_iter": 650,
        "max_leaf_nodes": 110,
        "min_samples_leaf": 30,
        "l2_regularization": 0.25,
        "validation_fraction": 0.03,
        "n_iter_no_change": 30,
    },
    "random_forest": {
        "n_estimators": 350,
        "max_depth": 18,
        "min_samples_leaf": 20,
        "n_jobs": -1,
    },
    "extra_trees": {
        "n_estimators": 450,
        "max_depth": 18,
        "min_samples_leaf": 10,
        "n_jobs": -1,
    },
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train a lapse model from cached autoresearch artifacts.")
    parser.add_argument("--description", default=None, help="Optional experiment description override.")
    parser.add_argument("--no-log", action="store_true", help="Skip results.jsonl append for dry runs.")
    parser.add_argument(
        "--allow-direct-run",
        action="store_true",
        help="Bypass the autoresearch runner guard. Intended only for manual debugging.",
    )
    return parser.parse_args()


def load_split(name: str) -> pd.DataFrame:
    return pd.read_csv(PROJECT_DATA_DIR / f"{name}.csv")


def load_metadata() -> dict[str, object]:
    metadata_path = PROJECT_DATA_DIR / "metadata.json"
    return json.loads(metadata_path.read_text(encoding="utf-8"))


def build_preprocessor(metadata: dict[str, object]) -> ColumnTransformer:
    numeric_features = metadata["numeric_features"]
    categorical_features = metadata["categorical_features"]
    return ColumnTransformer(
        transformers=[
            (
                "numeric",
                Pipeline([
                    ("imputer", SimpleImputer(strategy="median")),
                ]),
                numeric_features,
            ),
            (
                "categorical",
                Pipeline([
                    ("imputer", SimpleImputer(strategy="most_frequent")),
                    (
                        "encoder",
                        OrdinalEncoder(
                            handle_unknown="use_encoded_value",
                            unknown_value=-1,
                            encoded_missing_value=-1,
                        ),
                    ),
                ]),
                categorical_features,
            ),
        ],
        remainder="drop",
        verbose_feature_names_out=False,
    )


def build_model(model_family: str, random_seed: int):
    if model_family == "hist_gradient_boosting":
        return HistGradientBoostingClassifier(
            random_state=random_seed,
            **EXPERIMENT_CONFIG["hist_gradient_boosting"],
        )
    if model_family == "random_forest":
        return RandomForestClassifier(
            random_state=random_seed,
            **EXPERIMENT_CONFIG[model_family],
        )
    if model_family == "extra_trees":
        return ExtraTreesClassifier(
            random_state=random_seed,
            **EXPERIMENT_CONFIG[model_family],
        )
    raise ValueError(f"Unsupported model family: {model_family}")


def maybe_subsample_train_frame(train_frame: pd.DataFrame, target_column: str) -> pd.DataFrame:
    train_fraction = EXPERIMENT_CONFIG["train_fraction"]
    if train_fraction >= 1.0:
        return train_frame
    sampled, _ = train_test_split(
        train_frame,
        train_size=train_fraction,
        random_state=EXPERIMENT_CONFIG["random_seed"],
        stratify=train_frame[target_column],
    )
    return sampled.reset_index(drop=True)


def load_results() -> list[dict[str, object]]:
    if not RESULTS_PATH.exists():
        return []
    return [json.loads(line) for line in RESULTS_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]


def compute_train_script_sha256() -> str:
    path = Path(__file__)
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def append_result(result: dict[str, object]) -> None:
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS_PATH.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(result) + "\n")


def latest_best_metric(results: list[dict[str, object]]) -> float:
    if not results:
        return float("-inf")
    successful_results = [
        float(result["primary_metric"])
        for result in results
        if result.get("status") == "keep"
    ]
    if not successful_results:
        successful_results = [
            float(result["primary_metric"])
            for result in results
            if result.get("status") != "crash"
        ]
    if not successful_results:
        return float("-inf")
    return max(successful_results)


def save_checkpoints(bundle: dict[str, object], experiment_number: int, is_best: bool) -> int:
    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, CURRENT_MODEL_PATH)
    if is_best:
        shutil.copy2(CURRENT_MODEL_PATH, BEST_MODEL_PATH)
    if experiment_number % int(EXPERIMENT_CONFIG["snapshot_every"]) == 0:
        snapshot_path = CHECKPOINT_DIR / f"snapshot_exp{experiment_number:04d}.joblib"
        shutil.copy2(CURRENT_MODEL_PATH, snapshot_path)
        snapshots = sorted(CHECKPOINT_DIR.glob("snapshot_exp*.joblib"))
        for old_snapshot in snapshots[:-3]:
            old_snapshot.unlink()
    return CURRENT_MODEL_PATH.stat().st_size


def train_and_evaluate(
    description_override: str | None = None,
    no_log: bool = False,
    extra_result_fields: dict[str, object] | None = None,
) -> dict[str, object]:
    train_frame = load_split("train")
    val_frame = load_split("val")
    metadata = load_metadata()
    target_column = metadata["target_column"]
    train_frame = maybe_subsample_train_frame(train_frame, target_column)

    X_train = train_frame.drop(columns=[target_column])
    y_train = train_frame[target_column]
    X_val = val_frame.drop(columns=[target_column])
    y_val = val_frame[target_column]

    pipeline = Pipeline(
        steps=[
            ("preprocessor", build_preprocessor(metadata)),
            (
                "model",
                build_model(
                    EXPERIMENT_CONFIG["model_family"],
                    EXPERIMENT_CONFIG["random_seed"],
                ),
            ),
        ]
    )

    start = time.perf_counter()
    pipeline.fit(X_train, y_train)
    probabilities = pipeline.predict_proba(X_val)[:, 1]
    training_seconds = time.perf_counter() - start
    metrics = evaluate_predictions(y_val, probabilities)

    existing_results = load_results()
    best_before_run = latest_best_metric(existing_results)
    min_improvement = float(EXPERIMENT_CONFIG["min_keep_improvement"])
    is_best = metrics["primary_metric"] > (best_before_run + min_improvement)
    experiment_number = len(existing_results) + 1
    description = description_override or EXPERIMENT_CONFIG["description"]

    bundle = {
        "pipeline": pipeline,
        "metadata": metadata,
        "metrics": metrics,
        "experiment_config": EXPERIMENT_CONFIG,
    }
    model_bytes = save_checkpoints(bundle, experiment_number, is_best)

    result = {
        "experiment": experiment_number,
        "primary_metric": round(metrics["primary_metric"], 6),
        "auc_roc": round(metrics["auc_roc"], 6),
        "precision_at_top_decile": round(metrics["precision_at_top_decile"], 6),
        "model_family": EXPERIMENT_CONFIG["model_family"],
        "training_seconds": round(training_seconds, 3),
        "rows_used_for_training": int(len(train_frame)),
        "rows_used_for_validation": int(len(val_frame)),
        "memory_gb": 0.0,
        "gpu_util_pct": 0.0,
        "throughput_rows_per_second": round(len(train_frame) / max(training_seconds, 1e-6), 2),
        "model_artifact_mb": round(model_bytes / (1024 * 1024), 3),
        "status": "keep" if is_best or not existing_results else "discard",
        "description": description,
        "train_script_sha256": compute_train_script_sha256(),
    }

    if extra_result_fields:
        result.update(extra_result_fields)

    if not no_log:
        append_result(result)

    print(f"primary_metric: {result['primary_metric']:.6f}")
    print(f"auc_roc: {result['auc_roc']:.6f}")
    print(f"precision_at_top_decile: {result['precision_at_top_decile']:.6f}")
    print(f"training_seconds: {result['training_seconds']:.3f}")
    print(json.dumps(result, indent=2))
    return result


def main() -> None:
    args = parse_args()
    if not args.allow_direct_run:
        raise SystemExit(
            "Direct runs of train.py are blocked for autoresearch discipline. "
            "Use `PYTHONPATH=src python -m insurance_lapse_autoresearch.run_experiment --description \"...\"` instead, "
            "or pass --allow-direct-run for manual debugging."
        )
    train_and_evaluate(description_override=args.description, no_log=args.no_log)


if __name__ == "__main__":
    main()
