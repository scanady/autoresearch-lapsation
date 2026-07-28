"""Policy enforcement for scope, diffs, and dependencies."""
from __future__ import annotations

import fnmatch
from pathlib import Path, PurePosixPath
from typing import Any


def validate_patch_policy(
    config: dict,
    changed_files: list[str],
    additions: int,
    deletions: int,
) -> dict[str, Any]:
    """Validate a candidate patch against scope policies.

    Returns a dict with verdict ("pass" or "fail") and any violations.
    """
    violations: list[str] = []
    warnings: list[str] = []

    scope = config.get("scope", {})
    mutable_paths = scope.get("mutable_paths", [])
    protected_paths = scope.get("protected_paths", [])
    max_files = scope.get("max_changed_files", 5)
    max_lines = scope.get("max_diff_lines", 250)

    # Check file count
    if len(changed_files) > max_files:
        violations.append(
            f"Changed {len(changed_files)} files, maximum is {max_files}"
        )

    # Check diff size
    total_lines = additions + deletions
    if total_lines > max_lines:
        violations.append(
            f"Diff has {total_lines} lines ({additions}+/{deletions}-), maximum is {max_lines}"
        )

    # Check each changed file against policies
    for filepath in changed_files:
        # Check protected paths
        if _matches_any_pattern(filepath, protected_paths):
            violations.append(f"Modified protected path: {filepath}")

        # Check mutable paths (if configured)
        if mutable_paths and not _matches_any_pattern(filepath, mutable_paths):
            violations.append(f"Modified file outside mutable scope: {filepath}")

    verdict = "fail" if violations else "pass"

    return {
        "verdict": verdict,
        "violations": violations,
        "warnings": warnings,
        "files_checked": len(changed_files),
        "total_diff_lines": total_lines,
    }


def check_new_dependencies(
    config: dict,
    worktree_path: Path,
    original_path: Path,
) -> dict[str, Any]:
    """Check if a candidate introduces new dependencies.

    Returns dict with verdict and details.
    """
    allow_new = config.get("scope", {}).get("allow_new_dependencies", False)

    # Check Python dependencies
    dep_files = [
        "pyproject.toml",
        "requirements.txt",
        "setup.py",
        "setup.cfg",
        "Pipfile",
    ]

    new_deps: list[str] = []
    for dep_file in dep_files:
        original = original_path / dep_file
        candidate = worktree_path / dep_file
        if candidate.exists():
            if not original.exists():
                new_deps.append(f"New dependency file: {dep_file}")
            else:
                # Simple comparison - check if file changed
                try:
                    orig_text = original.read_text(encoding="utf-8")
                    cand_text = candidate.read_text(encoding="utf-8")
                    if orig_text != cand_text:
                        new_deps.append(f"Modified dependency file: {dep_file}")
                except OSError:
                    pass

    # Check new imports in Python files
    # (This is a heuristic, not exhaustive)

    if new_deps and not allow_new:
        return {
            "verdict": "fail",
            "new_dependencies": new_deps,
            "message": "New dependencies detected but not allowed by policy",
        }

    return {
        "verdict": "pass",
        "new_dependencies": new_deps,
    }


def _matches_any_pattern(filepath: str, patterns: list[str]) -> bool:
    """Check if a filepath matches any of the given glob patterns."""
    # Normalize to forward slashes for matching
    normalized = filepath.replace("\\", "/")

    for pattern in patterns:
        pattern = pattern.replace("\\", "/")

        # Direct prefix match (for directory patterns ending in /)
        if pattern.endswith("/") and normalized.startswith(pattern):
            return True
        if pattern.endswith("/") and normalized.startswith(pattern.rstrip("/")):
            return True

        # Glob match
        if fnmatch.fnmatch(normalized, pattern):
            return True

        # Also try matching against just the filename
        if fnmatch.fnmatch(PurePosixPath(normalized).name, pattern):
            return True

    return False
