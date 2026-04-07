from __future__ import annotations

import argparse
import contextlib
import json
import subprocess
import traceback
from datetime import UTC, datetime
from pathlib import Path

from insurance_lapse_autoresearch import PROJECT_SLUG
from insurance_lapse_autoresearch.train import OUTPUT_DIR, append_result, load_results, train_and_evaluate
from insurance_lapse_autoresearch.visualize_results import main as visualize_results_main

ROOT = Path(__file__).resolve().parents[2]
RUN_LOG_PATH = OUTPUT_DIR / "run.log"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run one logged autoresearch experiment.")
    parser.add_argument("--description", required=True, help="Short summary of the experiment idea.")
    return parser.parse_args()


def git_value(*args: str) -> str:
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout.strip()
    except Exception:
        return "unknown"


def runner_metadata() -> dict[str, object]:
    return {
        "runner": "insurance_lapse_autoresearch.run_experiment",
        "git_commit": git_value("rev-parse", "--short", "HEAD"),
        "git_branch": git_value("rev-parse", "--abbrev-ref", "HEAD"),
        "started_at_utc": datetime.now(UTC).isoformat(),
    }


def crash_result(description: str, metadata: dict[str, object], error: Exception) -> dict[str, object]:
    existing_results = load_results()
    return {
        "experiment": len(existing_results) + 1,
        "primary_metric": 0.0,
        "auc_roc": 0.0,
        "precision_at_top_decile": 0.0,
        "model_family": "crash",
        "training_seconds": 0.0,
        "rows_used_for_training": 0,
        "rows_used_for_validation": 0,
        "memory_gb": 0.0,
        "gpu_util_pct": 0.0,
        "throughput_rows_per_second": 0.0,
        "model_artifact_mb": 0.0,
        "status": "crash",
        "description": description,
        "error": f"{type(error).__name__}: {error}",
        **metadata,
    }


def main() -> None:
    args = parse_args()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    metadata = runner_metadata()

    with RUN_LOG_PATH.open("w", encoding="utf-8") as run_log:
        run_log.write(f"run started: {metadata['started_at_utc']}\n")
        run_log.write(f"git branch: {metadata['git_branch']}\n")
        run_log.write(f"git commit: {metadata['git_commit']}\n")
        run_log.write(f"description: {args.description}\n\n")
        try:
            with contextlib.redirect_stdout(run_log), contextlib.redirect_stderr(run_log):
                result = train_and_evaluate(
                    description_override=args.description,
                    no_log=False,
                    extra_result_fields=metadata,
                )
                visualize_results_main()
            print(json.dumps(result, indent=2))
        except Exception as error:
            traceback.print_exc(file=run_log)
            result = crash_result(args.description, metadata, error)
            append_result(result)
            try:
                with contextlib.redirect_stdout(run_log), contextlib.redirect_stderr(run_log):
                    visualize_results_main()
            except Exception:
                pass
            print(json.dumps(result, indent=2))
            raise SystemExit(1)


if __name__ == "__main__":
    main()