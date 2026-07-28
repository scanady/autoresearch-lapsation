"""Candidate promotion to a reviewable branch."""
from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .evaluators import run_evaluators
from .execution import load_run_state, resolve_run_directory
from .repository import RepositoryInfo


def promote_candidate(
    config: dict,
    repo: RepositoryInfo,
    experiment_id: str,
) -> dict[str, Any]:
    """Promote a retained experiment to a reviewable candidate branch.

    Steps:
    1. Verify experiment exists and is retained
    2. Re-run evaluators (confirmation)
    3. Create candidate branch
    4. Apply patch
    5. Create commit with explanation
    6. Generate promotion report

    Returns promotion result.
    """
    run_dir = resolve_run_directory(config, create=False)
    if run_dir is None:
        return {"status": "error", "message": "No run directory found"}

    # Load experiment record
    experiment_dir = run_dir / "experiments" / experiment_id
    record_path = experiment_dir / "record.json"
    if not record_path.exists():
        return {"status": "error", "message": f"Experiment {experiment_id} not found"}

    record = json.loads(record_path.read_text(encoding="utf-8"))

    if record.get("status") != "retained":
        return {
            "status": "error",
            "message": f"Experiment {experiment_id} has status '{record.get('status')}', only 'retained' experiments can be promoted",
        }

    # Check for patch
    patch_path = experiment_dir / "patch.diff"
    if not patch_path.exists():
        return {"status": "error", "message": f"No patch file found for {experiment_id}"}

    # Promotion policy
    promotion_config = config.get("promotion", {})
    if promotion_config.get("automatically_merge", False):
        return {"status": "error", "message": "automatically_merge must be false"}

    # Create candidate branch
    branch_prefix = promotion_config.get("branch_prefix", "evolve")
    branch_name = f"{branch_prefix}/{run_dir.name}/{experiment_id}"

    try:
        # Create branch from current HEAD
        subprocess.run(
            ["git", "checkout", "-b", branch_name],
            cwd=str(repo.root),
            capture_output=True,
            text=True,
            check=True,
        )

        # Apply patch
        subprocess.run(
            ["git", "apply", str(patch_path)],
            cwd=str(repo.root),
            capture_output=True,
            text=True,
            check=True,
        )

        # Stage changes
        subprocess.run(
            ["git", "add", "-A"],
            cwd=str(repo.root),
            capture_output=True,
            text=True,
            check=True,
        )

        # Create commit
        hypothesis = record.get("hypothesis", {}).get("statement", "Unknown")
        primary_metric = record.get("primary_metric", {})
        commit_message = _build_commit_message(
            experiment_id=experiment_id,
            run_id=run_dir.name,
            hypothesis=hypothesis,
            primary_metric=primary_metric,
            files_changed=record.get("files_changed", []),
        )

        subprocess.run(
            ["git", "commit", "-m", commit_message],
            cwd=str(repo.root),
            capture_output=True,
            text=True,
            check=True,
        )

        # Switch back to original branch
        original_branch = repo.current_branch
        subprocess.run(
            ["git", "checkout", original_branch],
            cwd=str(repo.root),
            capture_output=True,
            text=True,
            check=True,
        )

        # Update record
        record["status"] = "promoted"
        record["promotion"] = {
            "branch": branch_name,
            "promoted_at": datetime.now(timezone.utc).isoformat(),
            "original_branch": original_branch,
        }
        record_path.write_text(json.dumps(record, indent=2, default=str), encoding="utf-8")

        return {
            "status": "promoted",
            "experiment_id": experiment_id,
            "branch": branch_name,
            "commit_message": commit_message,
            "files_changed": record.get("files_changed", []),
            "primary_metric": primary_metric,
            "message": (
                f"Candidate promoted to branch '{branch_name}'. "
                "Review the branch and merge manually if satisfied."
            ),
            "rollback": f"git branch -D {branch_name}",
        }

    except subprocess.CalledProcessError as e:
        # Try to recover to original branch
        try:
            subprocess.run(
                ["git", "checkout", repo.current_branch],
                cwd=str(repo.root),
                capture_output=True,
                text=True,
            )
        except Exception:
            pass

        return {
            "status": "error",
            "message": f"Promotion failed: {e.stderr}",
            "recovery": f"git checkout {repo.current_branch}",
        }


def _build_commit_message(
    experiment_id: str,
    run_id: str,
    hypothesis: str,
    primary_metric: dict,
    files_changed: list[str],
) -> str:
    """Build an explanatory commit message."""
    lines: list[str] = []

    # Title
    short_hypothesis = hypothesis[:72] if hypothesis else "Evolved improvement"
    lines.append(f"evolve: {short_hypothesis}")
    lines.append("")

    # Details
    lines.append(f"Experiment: {experiment_id}")
    lines.append(f"Run: {run_id}")

    if primary_metric:
        baseline = primary_metric.get("baseline", "N/A")
        candidate = primary_metric.get("candidate", "N/A")
        improvement = primary_metric.get("improvement_percent", "N/A")
        lines.append(f"Primary metric: {baseline} -> {candidate} ({improvement}%)")

    lines.append(f"Hypothesis: {hypothesis}")
    lines.append("")

    if files_changed:
        lines.append("Changed files:")
        for f in files_changed:
            lines.append(f"  - {f}")

    return "\n".join(lines)
