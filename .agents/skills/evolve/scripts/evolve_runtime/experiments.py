"""Single experiment execution."""
from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .baseline import load_baseline
from .evaluators import hash_protected_files, run_evaluators, verify_protected_files
from .execution import load_run_state, next_experiment_id, resolve_run_directory, save_run_state
from .memory import is_equivalent_experiment, load_search_memory, update_memory_after_experiment
from .policies import validate_patch_policy
from .repository import RepositoryInfo
from .selection import compare_metrics
from .worktrees import cleanup_worktree, create_worktree, get_worktree_diff


def run_single_experiment(
    config: dict,
    repo: RepositoryInfo,
    hypothesis: str,
    patch_path: Path | None = None,
) -> dict[str, Any]:
    """Run one complete isolated experiment.

    1. Create worktree
    2. Apply patch (if provided) or expect changes already in worktree
    3. Validate patch against policies
    4. Hash protected files
    5. Run evaluators
    6. Verify protected files unchanged
    7. Compare metrics
    8. Record result
    9. Cleanup

    Returns structured experiment record.
    """
    run_dir = resolve_run_directory(config, create=True)
    experiment_id = next_experiment_id(run_dir)
    state = load_run_state(run_dir)

    worktree_path = run_dir / "worktrees" / experiment_id
    experiment_dir = run_dir / "experiments" / experiment_id
    experiment_dir.mkdir(parents=True, exist_ok=True)

    parent_id = state.get("current_best_experiment")
    started_at = datetime.now(timezone.utc).isoformat()

    record: dict[str, Any] = {
        "experiment_id": experiment_id,
        "run_id": run_dir.name,
        "parent_experiment_id": parent_id,
        "parent_commit": repo.head_commit,
        "hypothesis": {"statement": hypothesis},
        "status": "preparing",
        "timestamps": {"started": started_at},
    }

    try:
        # Step 0: Check search memory for equivalent failed experiments
        search_memory = load_search_memory(run_dir)
        if is_equivalent_experiment(search_memory, hypothesis):
            record["status"] = "rejected"
            record["rejection_reason"] = (
                "Hypothesis is materially equivalent to a previously failed experiment. "
                "Provide new justification or a substantially different approach."
            )
            record["timestamps"]["completed"] = datetime.now(timezone.utc).isoformat()
            _save_record(experiment_dir, record)

            update_memory_after_experiment(
                run_dir,
                experiment_id=experiment_id,
                parent_id=parent_id,
                status="rejected",
                description=hypothesis,
                lessons=["Blocked by equivalence check"],
            )
            state["experiments_rejected"] = state.get("experiments_rejected", 0) + 1
            state["consecutive_failures"] = state.get("consecutive_failures", 0) + 1
            state["generation"] = state.get("generation", 0) + 1
            state["experiments_run"] = state.get("experiments_run", 0) + 1
            save_run_state(run_dir, state)
            return record

        # Step 1: Create worktree
        record["status"] = "preparing"
        _save_record(experiment_dir, record)

        create_worktree(repo.root, worktree_path, experiment_id)

        # Step 2: Apply patch if provided
        if patch_path is not None:
            from .worktrees import apply_patch_to_worktree
            apply_result = apply_patch_to_worktree(worktree_path, patch_path)
            if apply_result["status"] != "applied":
                record["status"] = "invalid"
                record["rejection_reason"] = f"Patch apply failed: {apply_result.get('error', 'unknown')}"
                record["timestamps"]["completed"] = datetime.now(timezone.utc).isoformat()
                _save_record(experiment_dir, record)
                return record

        # Step 3: Get diff and validate policies
        diff_info = get_worktree_diff(worktree_path)
        record["files_changed"] = diff_info.get("files_changed", [])

        if diff_info.get("files_changed"):
            policy_result = validate_patch_policy(
                config,
                diff_info["files_changed"],
                diff_info.get("additions", 0),
                diff_info.get("deletions", 0),
            )
            if policy_result["verdict"] == "fail":
                record["status"] = "invalid"
                record["rejection_reason"] = f"Policy violation: {policy_result['violations']}"
                record["timestamps"]["completed"] = datetime.now(timezone.utc).isoformat()
                _save_record(experiment_dir, record)
                return record

            # Save patch
            if diff_info.get("diff"):
                patch_save_path = experiment_dir / "patch.diff"
                patch_save_path.write_text(diff_info["diff"], encoding="utf-8")
                record["patch_hash"] = hashlib.sha256(
                    diff_info["diff"].encode("utf-8")
                ).hexdigest()

        # Step 4: Hash protected files
        protected_hashes_before = hash_protected_files(config, worktree_path)

        # Step 5: Run evaluators
        record["status"] = "evaluating"
        _save_record(experiment_dir, record)

        evaluator_results = run_evaluators(config, worktree_path)
        record["evaluator_results"] = evaluator_results

        # Step 6: Verify protected files
        protected_hashes_after = hash_protected_files(config, worktree_path)
        modified_protected = verify_protected_files(protected_hashes_before, protected_hashes_after)
        if modified_protected:
            record["status"] = "rejected"
            record["rejection_reason"] = f"Protected files modified: {modified_protected}"
            record["timestamps"]["completed"] = datetime.now(timezone.utc).isoformat()
            _save_record(experiment_dir, record)
            return record

        # Step 7: Compare metrics
        baseline = load_baseline(config)
        comparison = compare_metrics(
            baseline,
            evaluator_results,
            config,
        )
        record["comparison"] = comparison
        record["primary_metric"] = comparison.get("primary_metric")

        # Set status based on comparison
        decision = comparison.get("decision", "rejected")
        record["status"] = decision
        if decision == "rejected":
            record["rejection_reason"] = comparison.get("reason", "")

        record["timestamps"]["completed"] = datetime.now(timezone.utc).isoformat()

        # Step 8: Record result and update memory
        _save_record(experiment_dir, record)

        lessons = []
        if record.get("rejection_reason"):
            lessons.append(record["rejection_reason"])

        update_memory_after_experiment(
            run_dir,
            experiment_id=experiment_id,
            parent_id=parent_id,
            status=decision,
            description=hypothesis,
            lessons=lessons,
            primary_metric=record.get("primary_metric"),
        )

        # Update run state
        state["experiments_run"] = state.get("experiments_run", 0) + 1
        if decision == "retained":
            state["experiments_retained"] = state.get("experiments_retained", 0) + 1
            state["current_best_experiment"] = experiment_id
            if record.get("primary_metric"):
                state["current_best_metric"] = record["primary_metric"].get("candidate")
            state["consecutive_failures"] = 0
        elif decision == "rejected":
            state["experiments_rejected"] = state.get("experiments_rejected", 0) + 1
            state["consecutive_failures"] = state.get("consecutive_failures", 0) + 1
        elif decision == "neutral":
            state["consecutive_failures"] = state.get("consecutive_failures", 0) + 1
        else:
            state["experiments_failed"] = state.get("experiments_failed", 0) + 1
            state["consecutive_failures"] = state.get("consecutive_failures", 0) + 1

        state["generation"] = state.get("generation", 0) + 1
        save_run_state(run_dir, state)

        return record

    except Exception as e:
        record["status"] = "failed"
        record["rejection_reason"] = f"{type(e).__name__}: {e}"
        record["timestamps"]["completed"] = datetime.now(timezone.utc).isoformat()
        _save_record(experiment_dir, record)

        # Update failure count
        state["experiments_failed"] = state.get("experiments_failed", 0) + 1
        state["consecutive_failures"] = state.get("consecutive_failures", 0) + 1
        state["generation"] = state.get("generation", 0) + 1
        save_run_state(run_dir, state)

        return record

    finally:
        # Step 9: Cleanup worktree
        try:
            cleanup_worktree(repo.root, worktree_path)
        except Exception:
            pass


def _save_record(experiment_dir: Path, record: dict[str, Any]) -> None:
    """Persist experiment record to disk."""
    record_path = experiment_dir / "record.json"
    record_path.write_text(
        json.dumps(record, indent=2, default=str),
        encoding="utf-8",
    )
