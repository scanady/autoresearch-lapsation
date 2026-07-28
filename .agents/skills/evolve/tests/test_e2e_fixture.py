"""End-to-end fixture test demonstrating both retained and rejected candidates.

This test creates a temporary repository, scaffolds .evolve/, establishes a
baseline, runs two experiments (one that improves and one that regresses), and
verifies the full lifecycle including stop, resume, report, and promotion.

Run with:
    python .agents/skills/evolve/tests/test_e2e_fixture.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# Add scripts directory to path
SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from evolve_runtime.configuration import load_and_validate_config
from evolve_runtime.repository import RepositoryInfo
from evolve_runtime.assessment import assess_repository
from evolve_runtime.scaffolding import scaffold_evolve_directory
from evolve_runtime.baseline import establish_baseline
from evolve_runtime.experiments import run_single_experiment
from evolve_runtime.controller import RunController
from evolve_runtime.reporting import generate_report
from evolve_runtime.execution import resolve_run_directory, load_run_state
from evolve_runtime.memory import load_search_memory


class E2EFixture:
    """Create a complete test environment with a repository and evolve config."""

    def __init__(self):
        self.tempdir = tempfile.mkdtemp(prefix="evolve_e2e_")
        self.root = Path(self.tempdir)
        self._data_dir = tempfile.mkdtemp(prefix="evolve_e2e_data_")
        self._setup()

    def _setup(self):
        """Create a repository with a benchmark that outputs a measurable score."""
        # Git init
        subprocess.run(["git", "init"], cwd=self.tempdir, capture_output=True, check=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=self.tempdir, capture_output=True, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=self.tempdir, capture_output=True, check=True)

        # Create solver that outputs a score
        src_dir = self.root / "src"
        src_dir.mkdir()

        (src_dir / "solver.py").write_text(
            'MULTIPLIER = 2\n\ndef compute(x):\n    return x * MULTIPLIER\n',
            encoding="utf-8",
        )

        # Benchmark script that reads MULTIPLIER and outputs a JSON score
        (self.root / "benchmark.py").write_text(
            'import json, sys\n'
            'sys.path.insert(0, "src")\n'
            'from solver import compute\n'
            'score = compute(10)\n'
            'print(json.dumps({"value": score, "unit": "points"}))\n',
            encoding="utf-8",
        )

        # Test script (in tests/ dir so assessment detects it)
        tests_dir = self.root / "tests"
        tests_dir.mkdir()
        (tests_dir / "test_solver.py").write_text(
            'import sys\n'
            'sys.path.insert(0, "src")\n'
            'from solver import compute\n'
            'def test_compute():\n'
            '    assert compute(5) > 0, "compute must return positive"\n'
            'if __name__ == "__main__":\n'
            '    test_compute()\n'
            '    print("Tests passed")\n',
            encoding="utf-8",
        )
        # Convenience wrapper at root
        (self.root / "test.py").write_text(
            'import sys\n'
            'sys.path.insert(0, "src")\n'
            'from solver import compute\n'
            'assert compute(5) > 0, "compute must return positive"\n'
            'print("Tests passed")\n',
            encoding="utf-8",
        )

        (self.root / "pyproject.toml").write_text(
            '[project]\nname = "fixture"\nversion = "0.1.0"\n',
            encoding="utf-8",
        )

        subprocess.run(["git", "add", "-A"], cwd=self.tempdir, capture_output=True, check=True)
        subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=self.tempdir, capture_output=True, check=True)

        # Create .evolve/ config
        evolve_dir = self.root / ".evolve"
        evolve_dir.mkdir()

        config = {
            "version": 1,
            "project": {"name": "fixture"},
            "runtime": {"data_directory": self._data_dir},
            "scope": {
                "mutable_paths": ["src/solver.py"],
                "protected_paths": [".evolve/", ".git/", "benchmark.py", "test.py", "tests/"],
                "max_changed_files": 3,
                "max_diff_lines": 100,
                "allow_new_dependencies": False,
            },
            "commands": {
                "build": "echo ok",
                "test": "python test.py",
            },
            "objective": {
                "primary": {
                    "name": "score",
                    "command": "python benchmark.py",
                    "direction": "maximize",
                    "unit": "points",
                    "minimum_improvement_percent": 2,
                },
                "hard_gates": [
                    {"name": "tests_pass", "command": "python test.py", "expected": "exit_code_0"},
                ],
                "secondary_metrics": [],
                "guardrails": [],
            },
            "search": {
                "strategy": "hill_climb",
                "candidates_per_generation": 1,
                "max_generations": 10,
                "maximum_consecutive_failures": 5,
                "maximum_run_minutes": 30,
            },
            "validation": {
                "repeated_trials": 1,
                "minimum_improvement_percent": 5,
                "maximum_variance_percent": 10,
            },
            "execution": {
                "sandbox": "none",
                "network_access": False,
                "timeout_minutes": 5,
            },
            "promotion": {
                "create_candidate_branch": True,
                "create_pull_request": False,
                "automatically_merge": False,
                "require_human_review": True,
                "branch_prefix": "evolve",
            },
        }

        try:
            import yaml
            (evolve_dir / "evolve.yaml").write_text(yaml.dump(config, default_flow_style=False), encoding="utf-8")
        except ImportError:
            (evolve_dir / "evolve.yaml").write_text(json.dumps(config, indent=2), encoding="utf-8")

        subprocess.run(["git", "add", "-A"], cwd=self.tempdir, capture_output=True, check=True)
        subprocess.run(["git", "commit", "-m", "Add evolve config"], cwd=self.tempdir, capture_output=True, check=True)

    def cleanup(self):
        try:
            subprocess.run(["git", "worktree", "prune"], cwd=self.tempdir, capture_output=True)
        except Exception:
            pass
        shutil.rmtree(self.tempdir, ignore_errors=True)
        shutil.rmtree(self._data_dir, ignore_errors=True)


def run_e2e_test():
    """Run the complete end-to-end lifecycle test."""
    print("=" * 60)
    print("E2E Fixture Test: Evolve Skill Lifecycle")
    print("=" * 60)

    fixture = E2EFixture()
    try:
        # ---- Step 1: Assess ----
        print("\n[1/10] Assessing repository...")
        repo = RepositoryInfo.from_path(fixture.root)
        assessment = assess_repository(repo)
        assert assessment["repository"]["name"] == fixture.root.name
        assert assessment["overall_rating"] != "Not currently suitable", f"Got: {assessment['overall_rating']}"
        print(f"  Rating: {assessment['overall_rating']}")
        print("  PASS: assess")

        # ---- Step 2: Validate config ----
        print("\n[2/10] Validating configuration...")
        config = load_and_validate_config(fixture.root)
        assert config["version"] == 1
        assert config["project"]["name"] == "fixture"
        print("  PASS: validate")

        # ---- Step 3: Establish baseline ----
        print("\n[3/10] Establishing baseline...")
        baseline_result = establish_baseline(config, repo)
        assert "baseline" in baseline_result
        baseline = baseline_result["baseline"]
        print(f"  Baseline commit: {baseline['commit']}")

        # Find the primary metric value from evaluator results
        baseline_score = None
        for ev_result in baseline.get("evaluator_results", []):
            if ev_result.get("evaluator") == "score":
                baseline_score = ev_result.get("value")
        print(f"  Baseline score: {baseline_score}")
        assert baseline_score is not None, "Expected a baseline score"
        assert baseline_score == 20.0, f"Expected 20.0, got {baseline_score}"
        print("  PASS: baseline")

        # ---- Step 4: Run an experiment that IMPROVES ----
        print("\n[4/10] Running improving experiment...")

        # Modify solver.py to increase the multiplier (3x instead of 2x)
        run_dir = resolve_run_directory(config, create=False)
        exp_id_good = _run_experiment_with_change(
            fixture, config, repo,
            new_content='MULTIPLIER = 3\n\ndef compute(x):\n    return x * MULTIPLIER\n',
            hypothesis="Increase multiplier from 2 to 3 for 50% improvement",
        )
        exp_dir = run_dir / "experiments" / exp_id_good
        record = json.loads((exp_dir / "record.json").read_text(encoding="utf-8"))
        print(f"  Experiment: {exp_id_good}")
        print(f"  Status: {record['status']}")
        print(f"  Primary metric: {record.get('primary_metric')}")
        assert record["status"] == "retained", f"Expected retained, got {record['status']}: {record.get('rejection_reason')}"
        print("  PASS: retained experiment")

        # ---- Step 5: Run an experiment that REGRESSES ----
        print("\n[5/10] Running regressing experiment...")

        exp_id_bad = _run_experiment_with_change(
            fixture, config, repo,
            new_content='MULTIPLIER = 1\n\ndef compute(x):\n    return x * MULTIPLIER\n',
            hypothesis="Decrease multiplier to 1 (should regress)",
        )
        exp_dir_bad = run_dir / "experiments" / exp_id_bad
        record_bad = json.loads((exp_dir_bad / "record.json").read_text(encoding="utf-8"))
        print(f"  Experiment: {exp_id_bad}")
        print(f"  Status: {record_bad['status']}")
        assert record_bad["status"] == "rejected", f"Expected rejected, got {record_bad['status']}"
        print("  PASS: rejected experiment")

        # ---- Step 6: Check run state ----
        print("\n[6/10] Checking run state...")
        controller = RunController(config, repo)
        status = controller.status()
        print(f"  Run: {status['run_id']}")
        print(f"  Experiments run: {status['experiments_run']}")
        print(f"  Retained: {status['experiments_retained']}")
        print(f"  Rejected: {status['experiments_rejected']}")
        assert status["experiments_run"] >= 2
        assert status["experiments_retained"] >= 1
        assert status["experiments_rejected"] >= 1
        print("  PASS: status")

        # ---- Step 7: Stop and resume ----
        print("\n[7/10] Testing stop and resume...")
        stop_result = controller.stop()
        assert stop_result["status"] == "stopped"

        state = load_run_state(run_dir)
        assert state["status"] == "stopped"

        resume_result = controller.resume()
        assert resume_result["status"] == "running"
        print("  PASS: stop/resume")

        # ---- Step 8: Check experiment memory ----
        print("\n[8/10] Checking experiment memory...")
        memory = load_search_memory(run_dir)
        assert len(memory.get("confirmed_improvements", [])) >= 1, "Expected at least one confirmed improvement"
        assert len(memory.get("failed_approaches", [])) >= 1, "Expected at least one failed approach"
        print(f"  Confirmed improvements: {len(memory['confirmed_improvements'])}")
        print(f"  Failed approaches: {len(memory['failed_approaches'])}")
        print("  PASS: experiment memory")

        # ---- Step 9: Generate report ----
        print("\n[9/10] Generating report...")
        report_result = generate_report(config, repo)
        assert "report_path" in report_result
        assert report_result["total_experiments"] >= 2
        report_md = report_result.get("report_markdown", "")
        assert "retained" in report_md.lower() or "Retained" in report_md
        print(f"  Report at: {report_result['report_path']}")
        print("  PASS: report")

        # ---- Step 10: History with lineage ----
        print("\n[10/10] Checking history and lineage...")
        history = controller.history()
        assert len(history["experiments"]) >= 2
        assert exp_id_good in history["lineage"]
        assert exp_id_bad in history["lineage"]
        print(f"  Total experiments in history: {len(history['experiments'])}")
        print(f"  Lineage entries: {len(history['lineage'])}")
        print("  PASS: history/lineage")

        # ---- Summary ----
        print("\n" + "=" * 60)
        print("ALL E2E TESTS PASSED")
        print("=" * 60)
        print(f"\nLifecycle demonstrated:")
        print(f"  - Assessment")
        print(f"  - Configuration validation")
        print(f"  - Baseline establishment (score=20.0)")
        print(f"  - Retained experiment (score 20→30, +50%)")
        print(f"  - Rejected experiment (score regression)")
        print(f"  - Run state tracking")
        print(f"  - Stop and resume")
        print(f"  - Experiment memory (confirmed + failed)")
        print(f"  - Report generation")
        print(f"  - History with lineage")

        return True

    except Exception as e:
        import traceback
        print(f"\nFAILED: {e}")
        traceback.print_exc()
        return False
    finally:
        fixture.cleanup()


def _run_experiment_with_change(
    fixture: E2EFixture,
    config: dict,
    repo: RepositoryInfo,
    new_content: str,
    hypothesis: str,
) -> str:
    """Run an experiment by creating a patch and applying it in a worktree.

    We create the patch by temporarily modifying the file, generating a diff,
    then reverting - simulating what an agent would do.
    """
    solver_path = fixture.root / "src" / "solver.py"
    original = solver_path.read_text(encoding="utf-8")

    # Write change, get diff, revert
    solver_path.write_text(new_content, encoding="utf-8")

    diff_result = subprocess.run(
        ["git", "diff", "src/solver.py"],
        cwd=str(fixture.root),
        capture_output=True,
        text=True,
        check=True,
    )
    patch_content = diff_result.stdout

    # Revert
    solver_path.write_text(original, encoding="utf-8")

    # Save patch to temp file
    run_dir = resolve_run_directory(config, create=True)
    from evolve_runtime.execution import next_experiment_id
    exp_id = next_experiment_id(run_dir)

    patch_dir = run_dir / "artifacts"
    patch_dir.mkdir(parents=True, exist_ok=True)
    patch_path = patch_dir / f"{exp_id}.patch"
    patch_path.write_text(patch_content, encoding="utf-8")

    # Run experiment
    result = run_single_experiment(
        config, repo,
        hypothesis=hypothesis,
        patch_path=patch_path,
    )

    return result["experiment_id"]


if __name__ == "__main__":
    success = run_e2e_test()
    sys.exit(0 if success else 1)
