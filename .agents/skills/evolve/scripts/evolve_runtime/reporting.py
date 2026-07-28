"""Report generation."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .execution import load_run_state, resolve_run_directory
from .memory import load_lineage, load_search_memory
from .repository import RepositoryInfo


def generate_report(
    config: dict,
    repo: RepositoryInfo,
    run_id: str | None = None,
) -> dict[str, Any]:
    """Generate a human-readable evolution report.

    Returns structured report data and a markdown report path.
    """
    run_dir = resolve_run_directory(config, create=False)
    if run_dir is None:
        return {"error": "No run directory found"}

    state = load_run_state(run_dir)
    memory = load_search_memory(run_dir)
    lineage = load_lineage(run_dir)

    # Collect all experiment records
    experiments = _collect_experiments(run_dir)

    # Build report data
    objective = config.get("objective", {})
    primary = objective.get("primary", {})

    # Find baseline
    baseline_path = run_dir / "baseline" / "baseline.json"
    baseline_data = None
    if baseline_path.exists():
        baseline_data = json.loads(baseline_path.read_text(encoding="utf-8"))

    # Find best experiment
    best_experiment = None
    best_metric = None
    direction = primary.get("direction", "minimize")
    for exp in experiments:
        metric = exp.get("primary_metric")
        if metric and exp.get("status") == "retained":
            value = metric.get("candidate") or metric.get("value")
            if value is not None:
                if best_metric is None:
                    best_metric = value
                    best_experiment = exp
                elif direction == "maximize" and value > best_metric:
                    best_metric = value
                    best_experiment = exp
                elif direction == "minimize" and value < best_metric:
                    best_metric = value
                    best_experiment = exp

    # Compute statistics
    status_counts = {}
    for exp in experiments:
        status = exp.get("status", "unknown")
        status_counts[status] = status_counts.get(status, 0) + 1

    # Generate markdown report
    report_md = _render_markdown_report(
        config=config,
        repo=repo,
        state=state,
        experiments=experiments,
        baseline=baseline_data,
        best_experiment=best_experiment,
        best_metric=best_metric,
        status_counts=status_counts,
        memory=memory,
        lineage=lineage,
    )

    # Save report
    reports_dir = run_dir / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    report_path = reports_dir / f"report-{timestamp}.md"
    report_path.write_text(report_md, encoding="utf-8")

    return {
        "report_path": str(report_path),
        "run_id": run_dir.name,
        "total_experiments": len(experiments),
        "status_counts": status_counts,
        "best_experiment": best_experiment.get("experiment_id") if best_experiment else None,
        "best_metric": best_metric,
        "report_markdown": report_md,
    }


def _collect_experiments(run_dir: Path) -> list[dict[str, Any]]:
    """Collect all experiment records from the run directory."""
    experiments_dir = run_dir / "experiments"
    if not experiments_dir.exists():
        return []

    records: list[dict[str, Any]] = []
    for exp_dir in sorted(experiments_dir.iterdir()):
        if not exp_dir.is_dir():
            continue
        record_path = exp_dir / "record.json"
        if record_path.exists():
            try:
                records.append(json.loads(record_path.read_text(encoding="utf-8")))
            except (json.JSONDecodeError, OSError):
                pass

    return records


def _render_markdown_report(
    config: dict,
    repo: RepositoryInfo,
    state: dict,
    experiments: list[dict],
    baseline: dict | None,
    best_experiment: dict | None,
    best_metric: float | None,
    status_counts: dict,
    memory: dict,
    lineage: dict,
) -> str:
    """Render a markdown report."""
    primary = config.get("objective", {}).get("primary", {})
    lines: list[str] = []

    lines.append(f"# Evolution Report\n")
    lines.append(f"## Run: {state.get('run_id', 'unknown')}\n")
    lines.append(f"Generated: {datetime.now(timezone.utc).isoformat()}\n")
    lines.append(f"Repository: {repo.name} ({repo.current_branch} @ {repo.head_commit})\n")
    lines.append("")

    # Objective
    lines.append("## Objective\n")
    lines.append(f"- **Primary Metric**: {primary.get('name', 'not configured')}")
    lines.append(f"- **Direction**: {primary.get('direction', 'minimize')}")
    lines.append(f"- **Minimum Improvement**: {config.get('validation', {}).get('minimum_improvement_percent', 2)}%")
    lines.append("")

    # Summary
    lines.append("## Summary\n")
    lines.append(f"| Stat | Value |")
    lines.append(f"|------|-------|")
    lines.append(f"| Total Experiments | {len(experiments)} |")
    for status, count in sorted(status_counts.items()):
        lines.append(f"| {status.capitalize()} | {count} |")
    lines.append(f"| Consecutive Failures | {state.get('consecutive_failures', 0)} |")
    lines.append("")

    # Baseline
    if baseline:
        lines.append("## Baseline\n")
        bp = baseline.get("primary_metric")
        if bp:
            lines.append(f"- **{bp.get('name', 'primary')}**: {bp.get('value', 'N/A')} {bp.get('unit', '')}")
        lines.append(f"- **Commit**: {baseline.get('commit', 'unknown')}")
        lines.append(f"- **Timestamp**: {baseline.get('timestamp', 'unknown')}")
        lines.append("")

    # Best Candidate
    if best_experiment:
        lines.append("## Best Candidate\n")
        lines.append(f"- **Experiment**: {best_experiment.get('experiment_id', 'unknown')}")
        lines.append(f"- **Metric Value**: {best_metric}")
        hyp = best_experiment.get("hypothesis", {})
        if hyp:
            lines.append(f"- **Hypothesis**: {hyp.get('statement', 'N/A')}")
        pm = best_experiment.get("primary_metric", {})
        if pm:
            lines.append(f"- **Improvement**: {pm.get('improvement_percent', 'N/A')}%")
        lines.append("")

    # Experiment History
    lines.append("## Experiment History\n")
    lines.append("| ID | Status | Hypothesis | Metric |")
    lines.append("|----|--------|-----------|--------|")
    for exp in experiments[-20:]:  # Last 20
        exp_id = exp.get("experiment_id", "?")
        status = exp.get("status", "?")
        hyp = (exp.get("hypothesis", {}).get("statement", "")[:60] + "...") if exp.get("hypothesis", {}).get("statement", "") else ""
        pm = exp.get("primary_metric", {})
        metric_str = str(pm.get("candidate", pm.get("value", "")))[:10] if pm else ""
        lines.append(f"| {exp_id} | {status} | {hyp} | {metric_str} |")
    lines.append("")

    # Failed Approaches
    failed = memory.get("failed_approaches", [])
    if failed:
        lines.append("## Failed Approaches\n")
        for entry in failed[-10:]:
            lines.append(f"- **{entry.get('approach', 'unknown')}**: {entry.get('reason', entry.get('outcome', ''))}")
        lines.append("")

    # Confirmed Improvements
    improvements = memory.get("confirmed_improvements", [])
    if improvements:
        lines.append("## Confirmed Improvements\n")
        for entry in improvements:
            lines.append(f"- **{entry.get('approach', 'unknown')}** ({entry.get('experiment', '')}): {entry.get('improvement', '')}")
        lines.append("")

    # Confidence and Variance
    lines.append("## Confidence and Variance\n")
    repeated_trials = config.get("validation", {}).get("repeated_trials", 1)
    max_variance = config.get("validation", {}).get("maximum_variance_percent", 3)
    lines.append(f"- **Repeated Trials per Experiment**: {repeated_trials}")
    lines.append(f"- **Maximum Acceptable Variance**: {max_variance}%")
    if best_experiment:
        best_pm = best_experiment.get("primary_metric", {})
        best_var = best_pm.get("variance_percent")
        if best_var is not None:
            lines.append(f"- **Best Candidate Variance**: {best_var}%")
            if best_var <= max_variance:
                lines.append(f"- **Confidence**: High (variance within bounds)")
            else:
                lines.append(f"- **Confidence**: Low (variance exceeds maximum)")
        else:
            lines.append(f"- **Confidence**: Unknown (no variance data)")
    else:
        lines.append("- **Confidence**: N/A (no retained candidates)")
    lines.append("")

    # Tradeoffs
    tradeoffs = memory.get("known_tradeoffs", [])
    if tradeoffs:
        lines.append("## Tradeoffs\n")
        for t in tradeoffs:
            lines.append(f"- {t}")
        lines.append("")

    # Unresolved Risks
    lines.append("## Unresolved Risks\n")
    unresolved = memory.get("unresolved_questions", [])
    if unresolved:
        for q in unresolved:
            lines.append(f"- {q}")
    consecutive = state.get("consecutive_failures", 0)
    if consecutive >= 3:
        lines.append(f"- High consecutive failure count ({consecutive}) suggests search may be stuck")
    if not best_experiment:
        lines.append("- No retained candidate found yet")
    if not unresolved and consecutive < 3 and best_experiment:
        lines.append("- None identified")
    lines.append("")

    # Recommended Next Action
    lines.append("## Recommended Next Action\n")
    max_gen = state.get("config_snapshot", {}).get("max_generations", 20)
    gen = state.get("generation", 0)
    max_fail = state.get("config_snapshot", {}).get("maximum_consecutive_failures", 5)

    if state.get("status") == "completed":
        if best_experiment:
            lines.append("Run completed with a retained candidate. Consider promotion via `evolve promote`.")
        else:
            lines.append("Run completed without improvements. Review failed approaches and consider a different objective or search strategy.")
    elif consecutive >= max_fail:
        lines.append(f"Consecutive failures ({consecutive}) reached limit ({max_fail}). Pivot to a different approach or model family.")
    elif gen >= max_gen:
        lines.append(f"Generation limit ({max_gen}) reached. Review results and either promote the best candidate or start a new run with adjusted parameters.")
    elif state.get("status") == "stopped":
        lines.append("Run is stopped. Use `evolve resume` to continue the search.")
    elif best_experiment:
        lines.append("Continue iterating. Current best candidate shows promise; explore nearby parameter space.")
    else:
        lines.append("Continue iterating. No retained candidate yet; try broader changes or a different model family.")
    lines.append("")

    # Status
    lines.append("## Run Status\n")
    if state.get("status") == "running":
        lines.append("Run is currently active.")
    elif state.get("status") == "stopped":
        lines.append("Run is stopped. Use `evolve resume` to continue.")
    elif state.get("status") == "completed":
        lines.append("Run is completed.")
    else:
        lines.append(f"Run state: {state.get('status', 'unknown')}")
    lines.append("")

    return "\n".join(lines)
