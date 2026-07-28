"""Baseline establishment and management."""
from __future__ import annotations

import json
import platform
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .repository import RepositoryInfo
from .evaluators import run_evaluators
from .execution import resolve_run_directory


def establish_baseline(config: dict, repo: RepositoryInfo) -> dict[str, Any]:
    """Run all evaluators on the current code to establish an immutable baseline.

    Returns structured baseline data.
    Raises ValueError if evaluators fail.
    """
    repo.validate_clean()

    run_dir = resolve_run_directory(config, create=True)
    baseline_dir = run_dir / "baseline"
    baseline_dir.mkdir(parents=True, exist_ok=True)

    baseline_path = baseline_dir / "baseline.json"
    if baseline_path.exists():
        existing = json.loads(baseline_path.read_text(encoding="utf-8"))
        return {
            "message": "Baseline already exists for this run",
            "baseline": existing,
            "path": str(baseline_path),
        }

    start = time.monotonic()

    # Collect environment info
    environment = _collect_environment(repo)

    # Run all evaluators against current code
    evaluator_results = run_evaluators(config, repo.root, stage_filter=None)

    duration = time.monotonic() - start

    # Extract primary metric if configured
    primary_metric = _extract_primary_metric(config, evaluator_results)

    baseline = {
        "run_id": run_dir.name,
        "commit": repo.head_commit,
        "branch": repo.current_branch,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "environment": environment,
        "evaluator_results": evaluator_results,
        "primary_metric": primary_metric,
        "duration_seconds": round(duration, 3),
    }

    # Write immutable baseline
    baseline_path.write_text(
        json.dumps(baseline, indent=2, default=str),
        encoding="utf-8",
    )

    return {
        "message": "Baseline established successfully",
        "baseline": baseline,
        "path": str(baseline_path),
    }


def load_baseline(config: dict) -> dict[str, Any] | None:
    """Load the baseline for the current run, or None if not established."""
    run_dir = resolve_run_directory(config, create=False)
    if run_dir is None:
        return None
    baseline_path = run_dir / "baseline" / "baseline.json"
    if not baseline_path.exists():
        return None
    return json.loads(baseline_path.read_text(encoding="utf-8"))


def _collect_environment(repo: RepositoryInfo) -> dict[str, Any]:
    """Collect environment metadata for reproducibility."""
    env: dict[str, Any] = {
        "platform": platform.platform(),
        "python_version": platform.python_version(),
        "machine": platform.machine(),
        "git_commit": repo.head_commit,
        "git_branch": repo.current_branch,
    }

    # Collect Python package versions if available
    try:
        result = subprocess.run(
            ["pip", "list", "--format=json"],
            capture_output=True,
            text=True,
            check=True,
            cwd=str(repo.root),
        )
        packages = json.loads(result.stdout)
        env["packages"] = {p["name"]: p["version"] for p in packages}
    except (subprocess.CalledProcessError, FileNotFoundError, json.JSONDecodeError):
        env["packages"] = {}

    return env


def _extract_primary_metric(config: dict, evaluator_results: list[dict]) -> dict[str, Any] | None:
    """Extract the primary metric value from evaluator results."""
    primary_config = config.get("objective", {}).get("primary", {})
    metric_name = primary_config.get("name")

    if not metric_name:
        return None

    for result in evaluator_results:
        if result.get("evaluator") == metric_name or result.get("name") == metric_name:
            return {
                "name": metric_name,
                "value": result.get("value"),
                "unit": primary_config.get("unit", ""),
                "direction": primary_config.get("direction", "minimize"),
            }

    return None
