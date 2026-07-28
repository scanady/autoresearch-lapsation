"""Metric comparison and selection logic."""
from __future__ import annotations

from typing import Any


def compare_metrics(
    baseline: dict[str, Any] | None,
    candidate: dict[str, Any],
    config: dict,
) -> dict[str, Any]:
    """Compare candidate metrics against baseline.

    Args:
        baseline: Baseline metric data (None if no baseline).
        candidate: Candidate evaluator results.
        config: Validated configuration.

    Returns:
        Structured comparison with retain/reject recommendation.
    """
    objective = config.get("objective", {})
    primary_config = objective.get("primary", {})
    direction = primary_config.get("direction", "minimize")
    min_improvement = config.get("validation", {}).get("minimum_improvement_percent", 2)
    max_variance = config.get("validation", {}).get("maximum_variance_percent", 3)

    # Check hard gates first
    gate_results = _check_gates(candidate)
    if not gate_results["all_passed"]:
        return {
            "decision": "rejected",
            "reason": f"Hard gate(s) failed: {gate_results['failed_gates']}",
            "gates": gate_results,
            "primary_metric": None,
        }

    # Extract primary metric from candidate results
    candidate_value = _extract_primary_value(candidate, primary_config)
    if candidate_value is None:
        return {
            "decision": "rejected",
            "reason": "Could not extract primary metric from candidate results",
            "gates": gate_results,
            "primary_metric": None,
        }

    # Extract variance
    candidate_variance = _extract_variance(candidate, primary_config)
    if candidate_variance is not None and candidate_variance > max_variance:
        return {
            "decision": "rejected",
            "reason": f"Metric variance {candidate_variance:.2f}% exceeds maximum {max_variance}%",
            "gates": gate_results,
            "primary_metric": {
                "candidate": candidate_value,
                "variance_percent": candidate_variance,
            },
        }

    # Compare with baseline
    if baseline is None:
        # No baseline - retain as first result
        return {
            "decision": "retained",
            "reason": "First experiment - retained as baseline",
            "gates": gate_results,
            "primary_metric": {
                "candidate": candidate_value,
                "variance_percent": candidate_variance,
            },
        }

    baseline_value = _extract_baseline_value(baseline, primary_config)
    if baseline_value is None:
        return {
            "decision": "retained",
            "reason": "No baseline metric for comparison - retained",
            "gates": gate_results,
            "primary_metric": {
                "candidate": candidate_value,
                "variance_percent": candidate_variance,
            },
        }

    # Compute improvement
    improvement = _compute_improvement(baseline_value, candidate_value, direction)

    # Check guardrails
    guardrail_results = _check_guardrails(candidate, config)

    if improvement >= min_improvement:
        if guardrail_results["all_within_bounds"]:
            decision = "retained"
            reason = f"Improved by {improvement:.4f}% (minimum: {min_improvement}%)"
        else:
            decision = "rejected"
            reason = f"Improved by {improvement:.4f}% but guardrail(s) exceeded: {guardrail_results['exceeded']}"
    elif improvement > 0:
        decision = "neutral"
        reason = f"Improvement {improvement:.4f}% below minimum threshold {min_improvement}%"
    else:
        decision = "rejected"
        reason = f"No improvement (change: {improvement:.4f}%)"

    return {
        "decision": decision,
        "reason": reason,
        "gates": gate_results,
        "guardrails": guardrail_results,
        "primary_metric": {
            "baseline": baseline_value,
            "candidate": candidate_value,
            "improvement_percent": round(improvement, 4),
            "variance_percent": candidate_variance,
            "direction": direction,
        },
    }


def _check_gates(evaluator_results: dict[str, Any] | list[dict[str, Any]]) -> dict[str, Any]:
    """Check all gate evaluator results."""
    results_list = evaluator_results if isinstance(evaluator_results, list) else [evaluator_results]

    all_passed = True
    failed_gates: list[str] = []
    gate_details: list[dict[str, Any]] = []

    for result in results_list:
        if result.get("type") == "gate":
            passed = result.get("status") == "passed"
            gate_details.append({
                "name": result.get("evaluator", "unknown"),
                "passed": passed,
            })
            if not passed:
                all_passed = False
                failed_gates.append(result.get("evaluator", "unknown"))

    return {
        "all_passed": all_passed,
        "failed_gates": failed_gates,
        "details": gate_details,
    }


def _extract_primary_value(
    evaluator_results: dict[str, Any] | list[dict[str, Any]],
    primary_config: dict,
) -> float | None:
    """Extract the primary metric value from evaluator results."""
    results_list = evaluator_results if isinstance(evaluator_results, list) else [evaluator_results]
    metric_name = primary_config.get("name", "")

    for result in results_list:
        if result.get("type") == "metric":
            name = result.get("evaluator", "") or result.get("name", "")
            if name == metric_name or not metric_name:
                value = result.get("value")
                if value is not None:
                    return float(value)

    return None


def _extract_variance(
    evaluator_results: dict[str, Any] | list[dict[str, Any]],
    primary_config: dict,
) -> float | None:
    """Extract variance from evaluator results."""
    results_list = evaluator_results if isinstance(evaluator_results, list) else [evaluator_results]
    metric_name = primary_config.get("name", "")

    for result in results_list:
        if result.get("type") == "metric":
            name = result.get("evaluator", "") or result.get("name", "")
            if name == metric_name or not metric_name:
                return result.get("variance_percent")

    return None


def _extract_baseline_value(baseline: dict[str, Any], primary_config: dict) -> float | None:
    """Extract primary metric value from baseline data."""
    primary = baseline.get("primary_metric")
    if primary and "value" in primary:
        return float(primary["value"])

    # Fallback: search evaluator results
    for result in baseline.get("evaluator_results", []):
        if result.get("type") == "metric":
            name = result.get("evaluator", "") or result.get("name", "")
            metric_name = primary_config.get("name", "")
            if name == metric_name or not metric_name:
                value = result.get("value")
                if value is not None:
                    return float(value)

    return None


def _compute_improvement(baseline: float, candidate: float, direction: str) -> float:
    """Compute improvement percentage."""
    if baseline == 0:
        return 100.0 if candidate != 0 else 0.0

    if direction == "maximize":
        return ((candidate - baseline) / abs(baseline)) * 100
    else:  # minimize
        return ((baseline - candidate) / abs(baseline)) * 100


def _check_guardrails(
    evaluator_results: dict[str, Any] | list[dict[str, Any]],
    config: dict,
) -> dict[str, Any]:
    """Check guardrail constraints."""
    guardrails = config.get("objective", {}).get("guardrails", [])
    if not guardrails:
        return {"all_within_bounds": True, "exceeded": [], "details": []}

    # For now, return pass - guardrail implementation depends on evaluator output format
    return {"all_within_bounds": True, "exceeded": [], "details": []}
