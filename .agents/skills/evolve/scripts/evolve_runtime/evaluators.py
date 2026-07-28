"""Evaluator execution engine."""
from __future__ import annotations

import hashlib
import json
import subprocess
import time
from pathlib import Path
from typing import Any


def run_evaluators(
    config: dict,
    working_dir: Path,
    stage_filter: str | None = None,
) -> list[dict[str, Any]]:
    """Run configured evaluators against code in working_dir.

    Args:
        config: Validated evolve configuration.
        working_dir: Directory to run evaluators in (repo root or worktree).
        stage_filter: If set, only run evaluators at this stage or earlier.

    Returns:
        List of evaluator result dicts.
    """
    results: list[dict[str, Any]] = []

    # Run hard gates
    for gate in config.get("objective", {}).get("hard_gates", []):
        result = _run_gate_evaluator(gate, working_dir, config)
        results.append(result)
        if result["status"] == "failed":
            # Early termination on gate failure
            break

    # Run primary metric evaluator
    primary = config.get("objective", {}).get("primary", {})
    if primary.get("command"):
        result = _run_metric_evaluator(primary, working_dir, config)
        results.append(result)

    # Run secondary metrics
    for metric in config.get("objective", {}).get("secondary_metrics", []):
        if metric.get("command"):
            result = _run_metric_evaluator(metric, working_dir, config)
            results.append(result)

    return results


def run_single_evaluator(
    evaluator_config: dict,
    working_dir: Path,
    config: dict,
) -> dict[str, Any]:
    """Run a single evaluator."""
    eval_type = evaluator_config.get("type", "gate")
    if eval_type == "gate":
        return _run_gate_evaluator(evaluator_config, working_dir, config)
    elif eval_type == "metric":
        return _run_metric_evaluator(evaluator_config, working_dir, config)
    else:
        return _run_check_evaluator(evaluator_config, working_dir, config)


def _run_gate_evaluator(
    gate_config: dict,
    working_dir: Path,
    config: dict,
) -> dict[str, Any]:
    """Run a gate evaluator (pass/fail)."""
    name = gate_config.get("name", "unnamed_gate")
    command = gate_config.get("command", "")
    expected = gate_config.get("expected", "exit_code_0")
    timeout = config.get("execution", {}).get("timeout_minutes", 15) * 60

    if not command:
        return {
            "evaluator": name,
            "type": "gate",
            "status": "skipped",
            "reason": "No command configured",
        }

    start = time.monotonic()
    try:
        result = subprocess.run(
            command,
            shell=True,
            cwd=str(working_dir),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        duration = time.monotonic() - start

        if expected == "exit_code_0":
            passed = result.returncode == 0
        elif expected.startswith("output_contains:"):
            pattern = expected[len("output_contains:"):]
            passed = pattern in result.stdout
        else:
            passed = result.returncode == 0

        return {
            "evaluator": name,
            "type": "gate",
            "status": "passed" if passed else "failed",
            "exit_code": result.returncode,
            "duration_seconds": round(duration, 3),
            "stdout_tail": result.stdout[-500:] if result.stdout else "",
            "stderr_tail": result.stderr[-500:] if result.stderr else "",
        }

    except subprocess.TimeoutExpired:
        return {
            "evaluator": name,
            "type": "gate",
            "status": "failed",
            "reason": f"Timeout after {timeout}s",
            "duration_seconds": timeout,
        }
    except Exception as e:
        return {
            "evaluator": name,
            "type": "gate",
            "status": "failed",
            "reason": str(e),
            "duration_seconds": time.monotonic() - start,
        }


def _run_metric_evaluator(
    metric_config: dict,
    working_dir: Path,
    config: dict,
) -> dict[str, Any]:
    """Run a metric evaluator (produces a numeric value)."""
    name = metric_config.get("name", "unnamed_metric")
    command = metric_config.get("command", "")
    result_path = metric_config.get("result_path", "")
    result_key = metric_config.get("result_key", "")
    timeout = config.get("execution", {}).get("timeout_minutes", 15) * 60
    repeated_trials = config.get("validation", {}).get("repeated_trials", 1)

    if not command:
        return {
            "evaluator": name,
            "type": "metric",
            "status": "skipped",
            "reason": "No command configured",
        }

    trials: list[float] = []
    total_duration = 0.0

    for trial in range(repeated_trials):
        start = time.monotonic()
        try:
            result = subprocess.run(
                command,
                shell=True,
                cwd=str(working_dir),
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            duration = time.monotonic() - start
            total_duration += duration

            if result.returncode != 0:
                return {
                    "evaluator": name,
                    "type": "metric",
                    "status": "failed",
                    "reason": f"Command exited with code {result.returncode}",
                    "stderr_tail": result.stderr[-500:] if result.stderr else "",
                    "duration_seconds": round(total_duration, 3),
                }

            # Extract metric value
            value = _extract_metric_value(
                result.stdout, working_dir, result_path, result_key
            )
            if value is not None:
                trials.append(value)

        except subprocess.TimeoutExpired:
            return {
                "evaluator": name,
                "type": "metric",
                "status": "failed",
                "reason": f"Timeout after {timeout}s",
                "duration_seconds": timeout,
            }
        except Exception as e:
            return {
                "evaluator": name,
                "type": "metric",
                "status": "failed",
                "reason": str(e),
                "duration_seconds": round(total_duration, 3),
            }

    if not trials:
        return {
            "evaluator": name,
            "type": "metric",
            "status": "failed",
            "reason": "No metric value extracted",
            "duration_seconds": round(total_duration, 3),
        }

    avg_value = sum(trials) / len(trials)
    variance = 0.0
    if len(trials) > 1 and avg_value != 0:
        from statistics import stdev
        variance = (stdev(trials) / abs(avg_value)) * 100

    return {
        "evaluator": name,
        "type": "metric",
        "status": "completed",
        "value": round(avg_value, 6),
        "unit": metric_config.get("unit", ""),
        "direction": metric_config.get("direction", "minimize"),
        "trials": [round(t, 6) for t in trials],
        "variance_percent": round(variance, 4),
        "duration_seconds": round(total_duration, 3),
    }


def _run_check_evaluator(
    check_config: dict,
    working_dir: Path,
    config: dict,
) -> dict[str, Any]:
    """Run a check evaluator (informational)."""
    name = check_config.get("name", "unnamed_check")
    command = check_config.get("command", "")
    timeout = config.get("execution", {}).get("timeout_minutes", 15) * 60

    if not command:
        return {
            "evaluator": name,
            "type": "check",
            "status": "skipped",
            "reason": "No command configured",
        }

    start = time.monotonic()
    try:
        result = subprocess.run(
            command,
            shell=True,
            cwd=str(working_dir),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        duration = time.monotonic() - start

        return {
            "evaluator": name,
            "type": "check",
            "status": "completed",
            "exit_code": result.returncode,
            "duration_seconds": round(duration, 3),
            "output": result.stdout[-2000:] if result.stdout else "",
        }
    except Exception as e:
        return {
            "evaluator": name,
            "type": "check",
            "status": "failed",
            "reason": str(e),
            "duration_seconds": time.monotonic() - start,
        }


def _extract_metric_value(
    stdout: str,
    working_dir: Path,
    result_path: str,
    result_key: str,
) -> float | None:
    """Extract a metric value from command output or result file."""
    # Try result file first
    if result_path:
        file_path = working_dir / result_path
        if file_path.exists():
            try:
                data = json.loads(file_path.read_text(encoding="utf-8"))
                if result_key:
                    # Support dotted keys
                    for key in result_key.split("."):
                        data = data[key]
                return float(data)
            except (json.JSONDecodeError, KeyError, TypeError, ValueError):
                pass

    # Try parsing stdout as JSON
    if stdout.strip():
        try:
            data = json.loads(stdout.strip())
            if isinstance(data, (int, float)):
                return float(data)
            if isinstance(data, dict):
                if result_key and result_key in data:
                    return float(data[result_key])
                # Look for common metric keys
                for key in ["value", "metric", "score", "result"]:
                    if key in data:
                        return float(data[key])
        except (json.JSONDecodeError, ValueError):
            pass

        # Try parsing last numeric value from stdout
        lines = stdout.strip().splitlines()
        for line in reversed(lines):
            line = line.strip()
            try:
                return float(line)
            except ValueError:
                # Try key: value format
                if ":" in line:
                    _, _, value_part = line.rpartition(":")
                    try:
                        return float(value_part.strip())
                    except ValueError:
                        pass

    return None


def hash_protected_files(config: dict, working_dir: Path) -> dict[str, str]:
    """Compute SHA-256 hashes of protected files for tamper detection."""
    protected_paths = config.get("scope", {}).get("protected_paths", [])
    hashes: dict[str, str] = {}

    for pattern in protected_paths:
        path = working_dir / pattern
        if path.is_file():
            hashes[pattern] = _sha256(path)
        elif path.is_dir():
            for f in sorted(path.rglob("*")):
                if f.is_file():
                    rel = str(f.relative_to(working_dir))
                    hashes[rel] = _sha256(f)

    return hashes


def verify_protected_files(
    before: dict[str, str],
    after: dict[str, str],
) -> list[str]:
    """Check if any protected files were modified.

    Returns list of modified file paths.
    """
    modified: list[str] = []
    for path, hash_before in before.items():
        hash_after = after.get(path)
        if hash_after is None:
            modified.append(f"{path} (deleted)")
        elif hash_after != hash_before:
            modified.append(path)

    for path in after:
        if path not in before:
            modified.append(f"{path} (new)")

    return modified


def _sha256(path: Path) -> str:
    """Compute SHA-256 hash of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
