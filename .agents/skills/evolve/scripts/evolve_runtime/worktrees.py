"""Git worktree management for isolated experiments."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any


def create_worktree(
    repo_root: Path,
    worktree_path: Path,
    experiment_id: str,
) -> dict[str, Any]:
    """Create an isolated Git worktree for an experiment.

    Args:
        repo_root: Path to the main repository.
        worktree_path: Target path for the worktree.
        experiment_id: Identifier for the experiment.

    Returns:
        Dict with worktree info.
    """
    if worktree_path.exists():
        # Clean up stale worktree
        cleanup_worktree(repo_root, worktree_path)

    worktree_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        subprocess.run(
            ["git", "worktree", "add", "--detach", str(worktree_path), "HEAD"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            check=True,
        )
    except subprocess.CalledProcessError as e:
        raise RuntimeError(
            f"Failed to create worktree at {worktree_path}: {e.stderr}"
        ) from e

    # Verify worktree is usable
    if not (worktree_path / ".git").exists():
        raise RuntimeError(f"Worktree creation succeeded but .git not found at {worktree_path}")

    return {
        "worktree_path": str(worktree_path),
        "experiment_id": experiment_id,
        "status": "created",
    }


def cleanup_worktree(repo_root: Path, worktree_path: Path) -> dict[str, Any]:
    """Remove a Git worktree safely.

    Args:
        repo_root: Path to the main repository.
        worktree_path: Path of the worktree to remove.

    Returns:
        Dict with cleanup status.
    """
    removed = False
    errors: list[str] = []

    # Try git worktree remove first
    if worktree_path.exists():
        try:
            subprocess.run(
                ["git", "worktree", "remove", "--force", str(worktree_path)],
                cwd=str(repo_root),
                capture_output=True,
                text=True,
                check=True,
            )
            removed = True
        except subprocess.CalledProcessError:
            # Fallback: manual removal
            try:
                shutil.rmtree(worktree_path)
                removed = True
            except OSError as e:
                errors.append(f"Failed to remove worktree directory: {e}")

    # Prune stale worktree entries
    try:
        subprocess.run(
            ["git", "worktree", "prune"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            check=True,
        )
    except subprocess.CalledProcessError as e:
        errors.append(f"Worktree prune failed: {e.stderr}")

    return {
        "worktree_path": str(worktree_path),
        "removed": removed,
        "errors": errors,
    }


def cleanup_all_worktrees(repo_root: Path, worktrees_dir: Path) -> dict[str, Any]:
    """Remove all worktrees in the given directory.

    Returns summary of cleanup.
    """
    cleaned = 0
    errors: list[str] = []

    if not worktrees_dir.exists():
        return {"cleaned": 0, "errors": []}

    for entry in worktrees_dir.iterdir():
        if entry.is_dir():
            result = cleanup_worktree(repo_root, entry)
            if result["removed"]:
                cleaned += 1
            errors.extend(result["errors"])

    return {"cleaned": cleaned, "errors": errors}


def apply_patch_to_worktree(worktree_path: Path, patch_path: Path) -> dict[str, Any]:
    """Apply a patch file to a worktree.

    Returns dict with apply status and changed files.
    """
    if not patch_path.exists():
        raise FileNotFoundError(f"Patch file not found: {patch_path}")

    try:
        result = subprocess.run(
            ["git", "apply", "--stat", str(patch_path)],
            cwd=str(worktree_path),
            capture_output=True,
            text=True,
            check=True,
        )
        stat_output = result.stdout

        # Actually apply
        subprocess.run(
            ["git", "apply", str(patch_path)],
            cwd=str(worktree_path),
            capture_output=True,
            text=True,
            check=True,
        )

        # Get list of changed files
        diff_result = subprocess.run(
            ["git", "diff", "--name-only"],
            cwd=str(worktree_path),
            capture_output=True,
            text=True,
            check=True,
        )
        changed_files = [f for f in diff_result.stdout.splitlines() if f.strip()]

        return {
            "status": "applied",
            "files_changed": changed_files,
            "stat": stat_output,
        }

    except subprocess.CalledProcessError as e:
        return {
            "status": "failed",
            "error": e.stderr,
            "files_changed": [],
        }


def get_worktree_diff(worktree_path: Path) -> dict[str, Any]:
    """Get the diff of changes in a worktree.

    Returns dict with diff info, changed files, and line counts.
    """
    try:
        # Changed files
        result = subprocess.run(
            ["git", "diff", "--name-only"],
            cwd=str(worktree_path),
            capture_output=True,
            text=True,
            check=True,
        )
        changed_files = [f for f in result.stdout.splitlines() if f.strip()]

        # Stat
        stat_result = subprocess.run(
            ["git", "diff", "--stat"],
            cwd=str(worktree_path),
            capture_output=True,
            text=True,
            check=True,
        )

        # Full diff
        diff_result = subprocess.run(
            ["git", "diff"],
            cwd=str(worktree_path),
            capture_output=True,
            text=True,
            check=True,
        )

        # Count additions and deletions
        additions = 0
        deletions = 0
        for line in diff_result.stdout.splitlines():
            if line.startswith("+") and not line.startswith("+++"):
                additions += 1
            elif line.startswith("-") and not line.startswith("---"):
                deletions += 1

        return {
            "files_changed": changed_files,
            "files_count": len(changed_files),
            "additions": additions,
            "deletions": deletions,
            "total_lines": additions + deletions,
            "stat": stat_result.stdout,
            "diff": diff_result.stdout,
        }

    except subprocess.CalledProcessError as e:
        return {
            "files_changed": [],
            "files_count": 0,
            "additions": 0,
            "deletions": 0,
            "total_lines": 0,
            "error": str(e),
        }
