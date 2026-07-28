"""Configuration loading and validation for the Evolve runtime."""
from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:
    yaml = None  # type: ignore[assignment]


REQUIRED_FIELDS = {
    "version": int,
    "project.name": str,
    "scope.mutable_paths": list,
    "scope.protected_paths": list,
    "scope.max_changed_files": int,
    "scope.max_diff_lines": int,
}

DEFAULTS = {
    "version": 1,
    "runtime": {"data_directory": "auto"},
    "scope": {
        "mutable_paths": [],
        "protected_paths": [".evolve/", ".git/"],
        "max_changed_files": 5,
        "max_diff_lines": 250,
        "allow_new_dependencies": False,
    },
    "commands": {"build": "", "test": ""},
    "objective": {
        "primary": {
            "name": "",
            "command": "",
            "result_path": "",
            "result_key": "",
            "direction": "minimize",
            "unit": "",
            "minimum_improvement_percent": 2,
        },
        "hard_gates": [],
        "secondary_metrics": [],
        "guardrails": [],
    },
    "search": {
        "strategy": "hill_climb",
        "candidates_per_generation": 1,
        "max_generations": 20,
        "maximum_consecutive_failures": 5,
        "maximum_run_minutes": 360,
    },
    "validation": {
        "repeated_trials": 3,
        "minimum_improvement_percent": 2,
        "maximum_variance_percent": 3,
    },
    "execution": {
        "sandbox": "none",
        "network_access": False,
        "timeout_minutes": 15,
        "cpu_limit": 0,
        "memory_limit_gb": 0,
    },
    "promotion": {
        "create_candidate_branch": True,
        "create_pull_request": False,
        "automatically_merge": False,
        "require_human_review": True,
        "branch_prefix": "evolve",
    },
}


def _deep_merge(base: dict, override: dict) -> dict:
    """Merge override into base recursively. Override wins on conflicts."""
    result = copy.deepcopy(base)
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


def _get_nested(data: dict, dotted_key: str) -> Any:
    """Get a nested value using dot notation."""
    keys = dotted_key.split(".")
    current = data
    for key in keys:
        if not isinstance(current, dict) or key not in current:
            return None
        current = current[key]
    return current


def _parse_yaml(text: str) -> dict:
    """Parse YAML text, falling back to a simple parser if PyYAML is not installed."""
    if yaml is not None:
        return yaml.safe_load(text) or {}
    # Minimal fallback: parse simple key-value YAML (not production-grade)
    import json
    # Try JSON first (YAML is a superset of JSON)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    raise ImportError(
        "PyYAML is required for YAML configuration files. "
        "Install it with: pip install pyyaml"
    )


def load_and_validate_config(repo_root: Path) -> dict:
    """Load and validate .evolve/evolve.yaml from the repository root.

    Returns the merged configuration with defaults applied.
    Raises ValueError on validation failures.
    """
    config_path = repo_root / ".evolve" / "evolve.yaml"
    if not config_path.exists():
        raise FileNotFoundError(
            f"Configuration file not found: {config_path}\n"
            "Run 'evolve init' to scaffold the .evolve/ directory."
        )

    raw_text = config_path.read_text(encoding="utf-8")
    raw_config = _parse_yaml(raw_text)

    if not isinstance(raw_config, dict):
        raise ValueError(f"Configuration must be a YAML mapping, got {type(raw_config).__name__}")

    # Merge with defaults
    config = _deep_merge(DEFAULTS, raw_config)

    # Validate version
    if config.get("version") != 1:
        raise ValueError(f"Unsupported configuration version: {config.get('version')}. Expected 1.")

    # Validate required fields
    errors: list[str] = []
    for dotted_key, expected_type in REQUIRED_FIELDS.items():
        value = _get_nested(config, dotted_key)
        if value is None:
            errors.append(f"Missing required field: {dotted_key}")
        elif not isinstance(value, expected_type):
            errors.append(f"Field {dotted_key} must be {expected_type.__name__}, got {type(value).__name__}")

    # Validate no overlap between mutable and protected paths
    mutable = set(config["scope"]["mutable_paths"])
    protected = set(config["scope"]["protected_paths"])
    overlap = mutable & protected
    if overlap:
        errors.append(f"Paths cannot be both mutable and protected: {overlap}")

    # Validate positive numeric limits
    if config["scope"]["max_changed_files"] < 1:
        errors.append("scope.max_changed_files must be >= 1")
    if config["scope"]["max_diff_lines"] < 1:
        errors.append("scope.max_diff_lines must be >= 1")

    # Validate search strategy
    valid_strategies = {"hill_climb"}
    if config["search"]["strategy"] not in valid_strategies:
        errors.append(f"Unknown search strategy: {config['search']['strategy']}. Valid: {valid_strategies}")

    # Validate direction
    valid_directions = {"minimize", "maximize"}
    direction = config.get("objective", {}).get("primary", {}).get("direction", "minimize")
    if direction not in valid_directions:
        errors.append(f"Invalid objective direction: {direction}. Valid: {valid_directions}")

    # Promotion safety: auto-merge must be false
    if config.get("promotion", {}).get("automatically_merge", False):
        errors.append("promotion.automatically_merge must be false")

    if errors:
        raise ValueError("Configuration validation failed:\n" + "\n".join(f"  - {e}" for e in errors))

    # Resolve data directory
    config["_repo_root"] = str(repo_root)
    config["_data_directory"] = _resolve_data_directory(config, repo_root)

    return config


def _resolve_data_directory(config: dict, repo_root: Path) -> str:
    """Resolve the runtime data directory path."""
    data_dir = config.get("runtime", {}).get("data_directory", "auto")

    if data_dir != "auto":
        return str(Path(data_dir).resolve())

    import platform as _platform
    system = _platform.system()

    if system == "Windows":
        base = Path.home() / "AppData" / "Local" / "evolve"
    elif system == "Darwin":
        base = Path.home() / "Library" / "Application Support" / "evolve"
    else:
        xdg = Path.home() / ".local" / "share"
        base = xdg / "evolve"

    from .repository import compute_repo_id
    repo_id = compute_repo_id(repo_root)
    return str(base / "repositories" / repo_id)
