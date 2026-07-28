"""Run controller: manages bounded experiment loops, stop, resume, status, history, and cleanup."""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .execution import (
    create_new_run,
    load_run_state,
    resolve_run_directory,
    save_run_state,
)
from .memory import load_lineage, load_search_memory
from .repository import RepositoryInfo
from .worktrees import cleanup_all_worktrees


class RunController:
    """Manages the lifecycle of an evolution run."""

    def __init__(self, config: dict, repo: RepositoryInfo):
        self.config = config
        self.repo = repo

    def run(
        self,
        max_generations: int | None = None,
        max_minutes: int | None = None,
    ) -> dict[str, Any]:
        """Execute a bounded experiment loop.

        This method manages the loop state but does NOT autonomously generate
        hypotheses or patches. It provides the scaffolding for the SKILL.md
        orchestrator to drive the loop.

        Returns run summary when the loop completes or is stopped.
        """
        run_dir = resolve_run_directory(self.config, create=True)
        state = load_run_state(run_dir)

        search_config = self.config.get("search", {})
        gen_limit = max_generations or search_config.get("max_generations", 20)
        time_limit_minutes = max_minutes or search_config.get("maximum_run_minutes", 360)
        max_consecutive_failures = search_config.get("maximum_consecutive_failures", 5)

        state["status"] = "running"
        state["config_snapshot"]["max_generations"] = gen_limit
        state["config_snapshot"]["maximum_run_minutes"] = time_limit_minutes
        save_run_state(run_dir, state)

        start_time = time.monotonic()

        # Return the run state for the orchestrator to drive
        return {
            "status": "running",
            "run_id": run_dir.name,
            "run_dir": str(run_dir),
            "generation_limit": gen_limit,
            "time_limit_minutes": time_limit_minutes,
            "max_consecutive_failures": max_consecutive_failures,
            "current_generation": state.get("generation", 0),
            "experiments_run": state.get("experiments_run", 0),
            "consecutive_failures": state.get("consecutive_failures", 0),
            "current_best_experiment": state.get("current_best_experiment"),
            "current_best_metric": state.get("current_best_metric"),
            "message": (
                f"Run initialized. Generation limit: {gen_limit}, "
                f"Time limit: {time_limit_minutes} min, "
                f"Max consecutive failures: {max_consecutive_failures}. "
                "Use 'evolve experiment' to drive individual experiments."
            ),
        }

    def status(self) -> dict[str, Any]:
        """Get current run status."""
        run_dir = resolve_run_directory(self.config, create=False)
        if run_dir is None:
            return {
                "status": "no_run",
                "message": "No run directory found. Use 'evolve baseline' to start.",
            }

        state = load_run_state(run_dir)
        memory = load_search_memory(run_dir)

        # Count experiment statuses
        experiments_dir = run_dir / "experiments"
        experiment_count = 0
        if experiments_dir.exists():
            experiment_count = len([d for d in experiments_dir.iterdir() if d.is_dir()])

        return {
            "status": state.get("status", "unknown"),
            "run_id": run_dir.name,
            "generation": state.get("generation", 0),
            "experiments_run": state.get("experiments_run", 0),
            "experiments_retained": state.get("experiments_retained", 0),
            "experiments_rejected": state.get("experiments_rejected", 0),
            "experiments_failed": state.get("experiments_failed", 0),
            "consecutive_failures": state.get("consecutive_failures", 0),
            "current_best_experiment": state.get("current_best_experiment"),
            "current_best_metric": state.get("current_best_metric"),
            "baseline_established": state.get("baseline_established", False),
            "total_experiment_dirs": experiment_count,
            "confirmed_improvements": len(memory.get("confirmed_improvements", [])),
            "failed_approaches": len(memory.get("failed_approaches", [])),
            "created_at": state.get("created_at"),
            "updated_at": state.get("updated_at"),
        }

    def stop(self) -> dict[str, Any]:
        """Request a safe stop."""
        run_dir = resolve_run_directory(self.config, create=False)
        if run_dir is None:
            return {"status": "no_run", "message": "No active run to stop"}

        state = load_run_state(run_dir)
        if state.get("status") not in ("running", "idle"):
            return {
                "status": state.get("status"),
                "message": f"Run is already in state: {state.get('status')}",
            }

        state["status"] = "stopped"
        state["stopped_at"] = datetime.now(timezone.utc).isoformat()
        save_run_state(run_dir, state)

        return {
            "status": "stopped",
            "run_id": run_dir.name,
            "message": "Run stopped safely. Use 'evolve resume' to continue.",
            "generation": state.get("generation", 0),
            "experiments_run": state.get("experiments_run", 0),
        }

    def resume(self) -> dict[str, Any]:
        """Resume a stopped run."""
        run_dir = resolve_run_directory(self.config, create=False)
        if run_dir is None:
            return {"status": "error", "message": "No run directory found"}

        state = load_run_state(run_dir)
        if state.get("status") == "completed":
            return {"status": "error", "message": "Run is completed and cannot be resumed. Start a new run."}

        state["status"] = "running"
        state["resumed_at"] = datetime.now(timezone.utc).isoformat()
        save_run_state(run_dir, state)

        return {
            "status": "running",
            "run_id": run_dir.name,
            "message": "Run resumed.",
            "generation": state.get("generation", 0),
            "experiments_run": state.get("experiments_run", 0),
            "current_best_experiment": state.get("current_best_experiment"),
            "current_best_metric": state.get("current_best_metric"),
        }

    def history(self, last_n: int = 20) -> dict[str, Any]:
        """Get experiment history."""
        run_dir = resolve_run_directory(self.config, create=False)
        if run_dir is None:
            return {"experiments": [], "message": "No run directory found"}

        experiments_dir = run_dir / "experiments"
        if not experiments_dir.exists():
            return {"experiments": [], "message": "No experiments found"}

        records: list[dict[str, Any]] = []
        for exp_dir in sorted(experiments_dir.iterdir(), reverse=True):
            if not exp_dir.is_dir():
                continue
            record_path = exp_dir / "record.json"
            if record_path.exists():
                try:
                    record = json.loads(record_path.read_text(encoding="utf-8"))
                    # Return a summary, not the full record
                    records.append({
                        "experiment_id": record.get("experiment_id"),
                        "status": record.get("status"),
                        "hypothesis": record.get("hypothesis", {}).get("statement", ""),
                        "primary_metric": record.get("primary_metric"),
                        "rejection_reason": record.get("rejection_reason"),
                        "parent_experiment_id": record.get("parent_experiment_id"),
                        "started": record.get("timestamps", {}).get("started"),
                        "completed": record.get("timestamps", {}).get("completed"),
                    })
                except (json.JSONDecodeError, OSError):
                    pass

            if len(records) >= last_n:
                break

        lineage = load_lineage(run_dir)

        return {
            "experiments": records,
            "total": len(records),
            "lineage": lineage,
            "run_id": run_dir.name,
        }

    def clean(self, remove_records: bool = False) -> dict[str, Any]:
        """Clean up temporary artifacts."""
        run_dir = resolve_run_directory(self.config, create=False)
        if run_dir is None:
            return {"cleaned": False, "message": "No run directory found"}

        cleaned_items: list[str] = []

        # Clean worktrees
        worktrees_dir = run_dir / "worktrees"
        if worktrees_dir.exists():
            result = cleanup_all_worktrees(self.repo.root, worktrees_dir)
            if result["cleaned"] > 0:
                cleaned_items.append(f"Removed {result['cleaned']} worktrees")

        # Clean logs
        logs_dir = run_dir / "logs"
        if logs_dir.exists():
            log_count = 0
            for f in logs_dir.iterdir():
                if f.is_file():
                    f.unlink()
                    log_count += 1
            if log_count:
                cleaned_items.append(f"Removed {log_count} log files")

        # Clean artifacts
        artifacts_dir = run_dir / "artifacts"
        if artifacts_dir.exists():
            import shutil
            artifact_count = len(list(artifacts_dir.iterdir()))
            if artifact_count:
                shutil.rmtree(artifacts_dir)
                artifacts_dir.mkdir()
                cleaned_items.append(f"Removed {artifact_count} artifacts")

        if remove_records:
            experiments_dir = run_dir / "experiments"
            if experiments_dir.exists():
                import shutil
                exp_count = len(list(experiments_dir.iterdir()))
                shutil.rmtree(experiments_dir)
                experiments_dir.mkdir()
                cleaned_items.append(f"Removed {exp_count} experiment records")

        return {
            "cleaned": True,
            "items": cleaned_items,
            "run_id": run_dir.name,
        }
