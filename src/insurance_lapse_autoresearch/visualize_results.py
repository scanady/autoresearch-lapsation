from __future__ import annotations

import json
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import matplotlib.pyplot as plt
import pandas as pd

from insurance_lapse_autoresearch import PROJECT_SLUG

ROOT = Path(__file__).resolve().parents[2]
RESULTS_PATH = ROOT / "output" / PROJECT_SLUG / "results.jsonl"
MONITORING_DIR = ROOT / "output" / PROJECT_SLUG / "monitoring"


def load_results() -> pd.DataFrame:
    if not RESULTS_PATH.exists():
        raise FileNotFoundError(f"No results log found at {RESULTS_PATH}")
    with RESULTS_PATH.open(encoding="utf-8") as handle:
        rows = [json.loads(line) for line in handle if line.strip()]
    if not rows:
        raise ValueError("results.jsonl exists but is empty")
    return pd.DataFrame(rows)


def main() -> None:
    MONITORING_DIR.mkdir(parents=True, exist_ok=True)
    results = load_results().sort_values("experiment").reset_index(drop=True)

    fig, axes = plt.subplots(1, 3, figsize=(18, 5))
    status_colors = {"keep": "#2b7a3d", "discard": "#bb3e03", "crash": "#6c757d"}
    for status, group in results.groupby("status"):
        axes[0].scatter(
            group["experiment"],
            group["primary_metric"],
            label=status,
            color=status_colors.get(status, "#264653"),
            s=40,
        )
    axes[0].plot(results["experiment"], results["primary_metric"].cummax(), color="#1d3557", linestyle="--")
    axes[0].set_title("Primary Metric Progression")
    axes[0].set_xlabel("experiment")
    axes[0].set_ylabel("primary metric")
    axes[0].legend()

    axes[1].plot(results["experiment"], results["auc_roc"], marker="o", color="#3a86ff", label="AUC-ROC")
    axes[1].plot(
        results["experiment"],
        results["precision_at_top_decile"],
        marker="o",
        color="#ff006e",
        label="Precision@Top-Decile",
    )
    axes[1].set_title("Success Metrics")
    axes[1].set_xlabel("experiment")
    axes[1].set_ylim(0.0, 1.0)
    axes[1].legend()

    axes[2].bar(results["experiment"], results["training_seconds"], color="#fb8500")
    axes[2].set_title("Training Time")
    axes[2].set_xlabel("experiment")
    axes[2].set_ylabel("seconds")

    fig.tight_layout()
    fig.savefig(MONITORING_DIR / "metric_progression.png", dpi=150, bbox_inches="tight")
    plt.close(fig)

    print(f"Wrote monitoring chart to {MONITORING_DIR / 'metric_progression.png'}")


if __name__ == "__main__":
    main()