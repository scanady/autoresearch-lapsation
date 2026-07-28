"""CLI interface for the Evolve runtime."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .configuration import load_and_validate_config
from .repository import RepositoryInfo
from .assessment import assess_repository
from .scaffolding import scaffold_evolve_directory
from .baseline import establish_baseline
from .controller import RunController
from .experiments import run_single_experiment
from .reporting import generate_report
from .promotion import promote_candidate


def _output(data: dict) -> None:
    """Emit structured JSON to stdout."""
    json.dump(data, sys.stdout, indent=2, default=str)
    sys.stdout.write("\n")
    sys.stdout.flush()


def cmd_assess(args: argparse.Namespace) -> int:
    repo = RepositoryInfo.from_path(args.repo_root)
    result = assess_repository(repo)
    _output({"command": "assess", "status": "success", "data": result})
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    repo = RepositoryInfo.from_path(args.repo_root)
    result = scaffold_evolve_directory(repo, force=args.force)
    _output({"command": "init", "status": "success", "data": result})
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    try:
        config = load_and_validate_config(args.repo_root)
        _output({"command": "validate", "status": "success", "data": {"valid": True, "config_version": config["version"]}})
        return 0
    except Exception as e:
        _output({"command": "validate", "status": "error", "errors": [str(e)]})
        return 1


def cmd_baseline(args: argparse.Namespace) -> int:
    try:
        config = load_and_validate_config(args.repo_root)
        repo = RepositoryInfo.from_path(args.repo_root)
        result = establish_baseline(config, repo)
        _output({"command": "baseline", "status": "success", "data": result})
        return 0
    except Exception as e:
        _output({"command": "baseline", "status": "error", "errors": [str(e)]})
        return 1


def cmd_experiment(args: argparse.Namespace) -> int:
    try:
        config = load_and_validate_config(args.repo_root)
        repo = RepositoryInfo.from_path(args.repo_root)
        result = run_single_experiment(
            config, repo,
            hypothesis=args.hypothesis,
            patch_path=args.patch if hasattr(args, "patch") else None,
        )
        status = result.get("status", "failed")
        _output({"command": "experiment", "status": status, "data": result})
        return 0 if status in ("retained", "rejected", "neutral") else 1
    except Exception as e:
        _output({"command": "experiment", "status": "error", "errors": [str(e)]})
        return 1


def cmd_run(args: argparse.Namespace) -> int:
    try:
        config = load_and_validate_config(args.repo_root)
        repo = RepositoryInfo.from_path(args.repo_root)
        controller = RunController(config, repo)
        result = controller.run(
            max_generations=args.max_generations,
            max_minutes=args.max_minutes,
        )
        _output({"command": "run", "status": result.get("status", "completed"), "data": result})
        return 0
    except Exception as e:
        _output({"command": "run", "status": "error", "errors": [str(e)]})
        return 1


def cmd_status(args: argparse.Namespace) -> int:
    try:
        config = load_and_validate_config(args.repo_root)
        repo = RepositoryInfo.from_path(args.repo_root)
        controller = RunController(config, repo)
        result = controller.status()
        _output({"command": "status", "status": "success", "data": result})
        return 0
    except Exception as e:
        _output({"command": "status", "status": "error", "errors": [str(e)]})
        return 1


def cmd_stop(args: argparse.Namespace) -> int:
    try:
        config = load_and_validate_config(args.repo_root)
        repo = RepositoryInfo.from_path(args.repo_root)
        controller = RunController(config, repo)
        result = controller.stop()
        _output({"command": "stop", "status": "stopped", "data": result})
        return 0
    except Exception as e:
        _output({"command": "stop", "status": "error", "errors": [str(e)]})
        return 1


def cmd_resume(args: argparse.Namespace) -> int:
    try:
        config = load_and_validate_config(args.repo_root)
        repo = RepositoryInfo.from_path(args.repo_root)
        controller = RunController(config, repo)
        result = controller.resume()
        _output({"command": "resume", "status": result.get("status", "completed"), "data": result})
        return 0
    except Exception as e:
        _output({"command": "resume", "status": "error", "errors": [str(e)]})
        return 1


def cmd_history(args: argparse.Namespace) -> int:
    try:
        config = load_and_validate_config(args.repo_root)
        repo = RepositoryInfo.from_path(args.repo_root)
        controller = RunController(config, repo)
        result = controller.history(last_n=args.last)
        _output({"command": "history", "status": "success", "data": result})
        return 0
    except Exception as e:
        _output({"command": "history", "status": "error", "errors": [str(e)]})
        return 1


def cmd_report(args: argparse.Namespace) -> int:
    try:
        config = load_and_validate_config(args.repo_root)
        repo = RepositoryInfo.from_path(args.repo_root)
        result = generate_report(config, repo, run_id=args.run_id)
        _output({"command": "report", "status": "success", "data": result})
        return 0
    except Exception as e:
        _output({"command": "report", "status": "error", "errors": [str(e)]})
        return 1


def cmd_promote(args: argparse.Namespace) -> int:
    try:
        config = load_and_validate_config(args.repo_root)
        repo = RepositoryInfo.from_path(args.repo_root)
        result = promote_candidate(config, repo, experiment_id=args.experiment_id)
        _output({"command": "promote", "status": result.get("status", "error"), "data": result})
        return 0
    except Exception as e:
        _output({"command": "promote", "status": "error", "errors": [str(e)]})
        return 1


def cmd_clean(args: argparse.Namespace) -> int:
    try:
        config = load_and_validate_config(args.repo_root)
        repo = RepositoryInfo.from_path(args.repo_root)
        controller = RunController(config, repo)
        result = controller.clean(remove_records=args.remove_records)
        _output({"command": "clean", "status": "success", "data": result})
        return 0
    except Exception as e:
        _output({"command": "clean", "status": "error", "errors": [str(e)]})
        return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="evolve",
        description="Evolve: autonomous code improvement runtime",
    )
    parser.add_argument("--version", action="version", version=f"evolve {__version__}")
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path.cwd(),
        help="Repository root directory (default: current directory)",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # assess
    subparsers.add_parser("assess", help="Analyze repository readiness")

    # init
    init_p = subparsers.add_parser("init", help="Scaffold .evolve/ directory")
    init_p.add_argument("--force", action="store_true", help="Overwrite existing files")

    # validate
    subparsers.add_parser("validate", help="Validate .evolve/ configuration")

    # baseline
    subparsers.add_parser("baseline", help="Establish immutable baseline")

    # experiment
    exp_p = subparsers.add_parser("experiment", help="Run one experiment")
    exp_p.add_argument("--hypothesis", required=True, help="Hypothesis description")
    exp_p.add_argument("--patch", type=Path, help="Path to a patch file to apply")

    # run
    run_p = subparsers.add_parser("run", help="Run bounded experiment loop")
    run_p.add_argument("--max-generations", type=int, default=None, help="Override max generations")
    run_p.add_argument("--max-minutes", type=int, default=None, help="Override max run minutes")

    # status
    subparsers.add_parser("status", help="Show current run state")

    # stop
    subparsers.add_parser("stop", help="Request safe stop")

    # resume
    subparsers.add_parser("resume", help="Resume stopped run")

    # history
    hist_p = subparsers.add_parser("history", help="Show experiment history")
    hist_p.add_argument("--last", type=int, default=20, help="Number of recent experiments")

    # report
    report_p = subparsers.add_parser("report", help="Generate report")
    report_p.add_argument("--run-id", default=None, help="Specific run ID (default: latest)")

    # promote
    prom_p = subparsers.add_parser("promote", help="Promote candidate to branch")
    prom_p.add_argument("--experiment-id", required=True, help="Experiment ID to promote")

    # clean
    clean_p = subparsers.add_parser("clean", help="Clean temporary artifacts")
    clean_p.add_argument("--remove-records", action="store_true", help="Also remove experiment records")

    return parser


COMMAND_MAP = {
    "assess": cmd_assess,
    "init": cmd_init,
    "validate": cmd_validate,
    "baseline": cmd_baseline,
    "experiment": cmd_experiment,
    "run": cmd_run,
    "status": cmd_status,
    "stop": cmd_stop,
    "resume": cmd_resume,
    "history": cmd_history,
    "report": cmd_report,
    "promote": cmd_promote,
    "clean": cmd_clean,
}


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    handler = COMMAND_MAP.get(args.command)
    if handler is None:
        parser.print_help()
        sys.exit(1)
    sys.exit(handler(args))
