"""Experiment memory management."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_search_memory(run_dir: Path) -> dict[str, Any]:
    """Load search memory from the run directory."""
    memory_path = run_dir / "memory" / "search_memory.json"
    if not memory_path.exists():
        return _empty_memory()
    try:
        return json.loads(memory_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return _empty_memory()


def save_search_memory(run_dir: Path, memory: dict[str, Any]) -> None:
    """Persist search memory."""
    memory_dir = run_dir / "memory"
    memory_dir.mkdir(parents=True, exist_ok=True)
    memory_path = memory_dir / "search_memory.json"
    memory_path.write_text(
        json.dumps(memory, indent=2, default=str),
        encoding="utf-8",
    )


def load_lineage(run_dir: Path) -> dict[str, dict[str, Any]]:
    """Load experiment lineage graph."""
    lineage_path = run_dir / "memory" / "lineage.json"
    if not lineage_path.exists():
        return {}
    try:
        return json.loads(lineage_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def save_lineage(run_dir: Path, lineage: dict[str, dict[str, Any]]) -> None:
    """Persist experiment lineage graph."""
    memory_dir = run_dir / "memory"
    memory_dir.mkdir(parents=True, exist_ok=True)
    lineage_path = memory_dir / "lineage.json"
    lineage_path.write_text(
        json.dumps(lineage, indent=2, default=str),
        encoding="utf-8",
    )


def update_memory_after_experiment(
    run_dir: Path,
    experiment_id: str,
    parent_id: str | None,
    status: str,
    description: str,
    lessons: list[str] | None = None,
    primary_metric: dict | None = None,
) -> None:
    """Update search memory and lineage after an experiment completes."""
    # Update lineage
    lineage = load_lineage(run_dir)
    lineage[experiment_id] = {
        "parent": parent_id,
        "status": status,
        "description": description,
    }
    save_lineage(run_dir, lineage)

    # Update search memory
    memory = load_search_memory(run_dir)

    approach_entry = {
        "approach": description,
        "experiments": [experiment_id],
        "outcome": status,
    }

    if status == "retained" and primary_metric:
        improvement = primary_metric.get("improvement_percent", 0)
        memory["confirmed_improvements"].append({
            "approach": description,
            "experiment": experiment_id,
            "improvement": f"+{improvement:.4f}%",
        })
    elif status == "rejected":
        reason = ""
        if lessons:
            reason = "; ".join(lessons)
        approach_entry["reason"] = reason
        memory["failed_approaches"].append(approach_entry)
    elif status == "neutral":
        approach_entry["lesson"] = "No meaningful improvement"
        memory["approaches_tried"].append(approach_entry)
    elif status == "failed":
        approach_entry["lesson"] = lessons[0] if lessons else "Execution failure"
        memory["failed_approaches"].append(approach_entry)

    if lessons:
        for lesson in lessons:
            if lesson not in memory.get("equivalent_experiments_to_avoid", []):
                memory.setdefault("approaches_tried", [])

    # Trim memory if too large
    _trim_memory(memory, max_entries=100)

    save_search_memory(run_dir, memory)


def is_equivalent_experiment(
    memory: dict[str, Any],
    description: str,
) -> bool:
    """Check if a proposed experiment is materially equivalent to a failed one.

    Returns True if the experiment should be avoided.
    """
    description_lower = description.lower()

    # Check failed approaches
    for entry in memory.get("failed_approaches", []):
        approach = entry.get("approach", "").lower()
        # Simple string similarity check
        if approach and _is_similar(description_lower, approach):
            return True

    # Check explicit avoid list
    for avoid in memory.get("equivalent_experiments_to_avoid", []):
        if isinstance(avoid, str) and _is_similar(description_lower, avoid.lower()):
            return True

    return False


def _is_similar(a: str, b: str) -> bool:
    """Simple similarity check based on word overlap."""
    words_a = set(a.split())
    words_b = set(b.split())
    if not words_a or not words_b:
        return False
    overlap = len(words_a & words_b)
    smaller = min(len(words_a), len(words_b))
    return overlap / smaller > 0.8 if smaller > 0 else False


def _trim_memory(memory: dict[str, Any], max_entries: int = 100) -> None:
    """Trim memory lists to stay within size limits."""
    for key in ["approaches_tried", "confirmed_improvements", "failed_approaches"]:
        if key in memory and len(memory[key]) > max_entries:
            memory[key] = memory[key][-max_entries:]


def _empty_memory() -> dict[str, Any]:
    """Return an empty search memory structure."""
    return {
        "approaches_tried": [],
        "confirmed_improvements": [],
        "known_bottlenecks": [],
        "failed_approaches": [],
        "known_tradeoffs": [],
        "equivalent_experiments_to_avoid": [],
        "unresolved_questions": [],
    }
