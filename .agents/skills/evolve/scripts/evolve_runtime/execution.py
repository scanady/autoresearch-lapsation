"""Execution environment and directory management."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def resolve_run_directory(config: dict, create: bool = False) -> Path | None:
    """Resolve the current run directory.

    If create=True, creates a new run directory if none exists.
    Returns None if no run directory exists and create=False.
    """
    data_dir = Path(config["_data_directory"])
    runs_dir = data_dir / "runs"

    if create:
        runs_dir.mkdir(parents=True, exist_ok=True)

    # Find latest run directory
    if runs_dir.exists():
        run_dirs = sorted(
            [d for d in runs_dir.iterdir() if d.is_dir()],
            key=lambda d: d.name,
            reverse=True,
        )
        if run_dirs:
            return run_dirs[0]

    if create:
        run_id = f"run-{datetime.now(timezone.utc).strftime('%Y-%m-%d-%H%M%S')}"
        run_dir = runs_dir / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        _init_run_state(run_dir, config)
        return run_dir

    return None


def create_new_run(config: dict) -> Path:
    """Create a new run directory."""
    data_dir = Path(config["_data_directory"])
    runs_dir = data_dir / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)

    run_id = f"run-{datetime.now(timezone.utc).strftime('%Y-%m-%d-%H%M%S')}"
    run_dir = runs_dir / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    _init_run_state(run_dir, config)
    return run_dir


def _init_run_state(run_dir: Path, config: dict) -> None:
    """Initialize run state file."""
    state = {
        "run_id": run_dir.name,
        "status": "idle",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "config_snapshot": {
            "strategy": config.get("search", {}).get("strategy"),
            "max_generations": config.get("search", {}).get("max_generations"),
            "maximum_consecutive_failures": config.get("search", {}).get("maximum_consecutive_failures"),
        },
        "generation": 0,
        "experiments_run": 0,
        "experiments_retained": 0,
        "experiments_rejected": 0,
        "experiments_failed": 0,
        "consecutive_failures": 0,
        "current_best_experiment": None,
        "current_best_metric": None,
        "baseline_established": False,
    }

    # Create subdirectories
    for subdir in ["baseline", "experiments", "worktrees", "logs", "artifacts", "memory", "reports"]:
        (run_dir / subdir).mkdir(exist_ok=True)

    state_path = run_dir / "state.json"
    state_path.write_text(json.dumps(state, indent=2, default=str), encoding="utf-8")


def load_run_state(run_dir: Path) -> dict[str, Any]:
    """Load run state from file."""
    state_path = run_dir / "state.json"
    if not state_path.exists():
        raise FileNotFoundError(f"Run state not found: {state_path}")
    return json.loads(state_path.read_text(encoding="utf-8"))


def save_run_state(run_dir: Path, state: dict[str, Any]) -> None:
    """Save run state to file."""
    state["updated_at"] = datetime.now(timezone.utc).isoformat()
    state_path = run_dir / "state.json"
    state_path.write_text(json.dumps(state, indent=2, default=str), encoding="utf-8")


def next_experiment_id(run_dir: Path) -> str:
    """Generate the next experiment ID for the run."""
    experiments_dir = run_dir / "experiments"
    if not experiments_dir.exists():
        return "exp-0001"
    existing = [d.name for d in experiments_dir.iterdir() if d.is_dir()]
    if not existing:
        return "exp-0001"
    numbers = []
    for name in existing:
        try:
            numbers.append(int(name.split("-")[1]))
        except (IndexError, ValueError):
            pass
    next_num = max(numbers) + 1 if numbers else 1
    return f"exp-{next_num:04d}"
