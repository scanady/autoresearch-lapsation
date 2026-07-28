"""Fixture tests for the Evolve runtime.

Run with: python -m pytest .agents/skills/evolve/tests/ -v
Or simply: python .agents/skills/evolve/tests/test_runtime.py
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

from evolve_runtime.configuration import load_and_validate_config, _deep_merge, DEFAULTS
from evolve_runtime.repository import RepositoryInfo, compute_repo_id
from evolve_runtime.policies import validate_patch_policy, _matches_any_pattern
from evolve_runtime.selection import compare_metrics, _compute_improvement
from evolve_runtime.memory import (
    _empty_memory,
    is_equivalent_experiment,
    load_search_memory,
    save_search_memory,
    update_memory_after_experiment,
)
from evolve_runtime.execution import (
    next_experiment_id,
    resolve_run_directory,
    load_run_state,
    save_run_state,
)
from evolve_runtime.evaluators import hash_protected_files, verify_protected_files
from evolve_runtime.worktrees import create_worktree, cleanup_worktree, get_worktree_diff


class FixtureRepo:
    """Create and manage a temporary Git repository for testing."""

    def __init__(self):
        self.tempdir = tempfile.mkdtemp(prefix="evolve_test_")
        self.root = Path(self.tempdir)
        self._setup_git()
        self._setup_project()
        self._setup_evolve_config()

    def _setup_git(self):
        subprocess.run(["git", "init"], cwd=self.tempdir, capture_output=True, check=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=self.tempdir, capture_output=True, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=self.tempdir, capture_output=True, check=True)

    def _setup_project(self):
        # Create a simple Python project with a measurable metric
        src_dir = self.root / "src"
        src_dir.mkdir()

        # Main file that the evolution targets
        (src_dir / "solver.py").write_text(
            'def compute(x):\n    """A function to optimize."""\n    return x * 2\n',
            encoding="utf-8",
        )

        # Test file
        tests_dir = self.root / "tests"
        tests_dir.mkdir()
        (tests_dir / "test_solver.py").write_text(
            'from src.solver import compute\n\ndef test_compute():\n    assert compute(5) == 10\n',
            encoding="utf-8",
        )

        # Protected evaluator
        (self.root / "benchmark.py").write_text(
            'import json\nresult = {"value": 42.0, "unit": "score"}\nprint(json.dumps(result))\n',
            encoding="utf-8",
        )

        # pyproject.toml
        (self.root / "pyproject.toml").write_text(
            '[project]\nname = "test-fixture"\nversion = "0.1.0"\n',
            encoding="utf-8",
        )

        subprocess.run(["git", "add", "-A"], cwd=self.tempdir, capture_output=True, check=True)
        subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=self.tempdir, capture_output=True, check=True)

    def _setup_evolve_config(self):
        evolve_dir = self.root / ".evolve"
        evolve_dir.mkdir()

        config = {
            "version": 1,
            "project": {"name": "test-fixture"},
            "scope": {
                "mutable_paths": ["src/solver.py"],
                "protected_paths": [".evolve/", ".git/", "benchmark.py", "tests/"],
                "max_changed_files": 3,
                "max_diff_lines": 100,
                "allow_new_dependencies": False,
            },
            "commands": {
                "build": "echo build ok",
                "test": "echo test ok",
            },
            "objective": {
                "primary": {
                    "name": "score",
                    "command": "python benchmark.py",
                    "direction": "maximize",
                    "unit": "score",
                    "minimum_improvement_percent": 2,
                },
                "hard_gates": [
                    {"name": "tests_pass", "command": "echo test ok", "expected": "exit_code_0"},
                ],
            },
            "search": {
                "strategy": "hill_climb",
                "max_generations": 5,
                "maximum_consecutive_failures": 3,
            },
            "validation": {
                "repeated_trials": 1,
                "minimum_improvement_percent": 2,
                "maximum_variance_percent": 5,
            },
            "execution": {
                "timeout_minutes": 5,
                "sandbox": "none",
            },
            "promotion": {
                "automatically_merge": False,
                "require_human_review": True,
            },
        }

        try:
            import yaml
            (evolve_dir / "evolve.yaml").write_text(
                yaml.dump(config, default_flow_style=False),
                encoding="utf-8",
            )
        except ImportError:
            (evolve_dir / "evolve.yaml").write_text(
                json.dumps(config, indent=2),
                encoding="utf-8",
            )

        subprocess.run(["git", "add", "-A"], cwd=self.tempdir, capture_output=True, check=True)
        subprocess.run(["git", "commit", "-m", "Add evolve config"], cwd=self.tempdir, capture_output=True, check=True)

    def cleanup(self):
        try:
            # Prune worktrees first
            subprocess.run(["git", "worktree", "prune"], cwd=self.tempdir, capture_output=True)
            shutil.rmtree(self.tempdir, ignore_errors=True)
        except Exception:
            pass


def test_configuration_valid():
    """Test that a valid configuration loads without errors."""
    repo = FixtureRepo()
    try:
        config = load_and_validate_config(repo.root)
        assert config["version"] == 1
        assert config["project"]["name"] == "test-fixture"
        assert "src/solver.py" in config["scope"]["mutable_paths"]
        print("PASS: test_configuration_valid")
    finally:
        repo.cleanup()


def test_configuration_missing():
    """Test that missing configuration raises FileNotFoundError."""
    with tempfile.TemporaryDirectory() as tmpdir:
        try:
            load_and_validate_config(Path(tmpdir))
            assert False, "Should have raised FileNotFoundError"
        except FileNotFoundError:
            print("PASS: test_configuration_missing")


def test_configuration_invalid_version():
    """Test that invalid version raises ValueError."""
    repo = FixtureRepo()
    try:
        config_path = repo.root / ".evolve" / "evolve.yaml"
        text = config_path.read_text(encoding="utf-8")
        text = text.replace("version: 1", "version: 99")
        config_path.write_text(text, encoding="utf-8")
        try:
            load_and_validate_config(repo.root)
            assert False, "Should have raised ValueError"
        except ValueError as e:
            assert "version" in str(e).lower()
            print("PASS: test_configuration_invalid_version")
    finally:
        repo.cleanup()


def test_configuration_auto_merge_rejected():
    """Test that automatically_merge=true is rejected."""
    repo = FixtureRepo()
    try:
        config_path = repo.root / ".evolve" / "evolve.yaml"
        text = config_path.read_text(encoding="utf-8")
        text = text.replace("automatically_merge: false", "automatically_merge: true")
        config_path.write_text(text, encoding="utf-8")
        try:
            load_and_validate_config(repo.root)
            assert False, "Should have raised ValueError"
        except ValueError as e:
            assert "automatically_merge" in str(e)
            print("PASS: test_configuration_auto_merge_rejected")
    finally:
        repo.cleanup()


def test_repository_identity():
    """Test repository identity computation."""
    repo = FixtureRepo()
    try:
        info = RepositoryInfo.from_path(repo.root)
        assert info.name == repo.root.name
        assert info.is_clean
        assert len(info.repo_id) == 16
        assert "Python" in info.languages
        print("PASS: test_repository_identity")
    finally:
        repo.cleanup()


def test_repository_dirty_detection():
    """Test that dirty repos are detected."""
    repo = FixtureRepo()
    try:
        (repo.root / "newfile.txt").write_text("dirty", encoding="utf-8")
        info = RepositoryInfo.from_path(repo.root)
        assert not info.is_clean
        try:
            info.validate_clean()
            assert False, "Should have raised ValueError"
        except ValueError:
            pass
        print("PASS: test_repository_dirty_detection")
    finally:
        repo.cleanup()


def test_policy_mutable_paths():
    """Test mutable path enforcement."""
    config = {
        "scope": {
            "mutable_paths": ["src/solver.py"],
            "protected_paths": [".evolve/", ".git/"],
            "max_changed_files": 5,
            "max_diff_lines": 250,
        }
    }

    # Allowed change
    result = validate_patch_policy(config, ["src/solver.py"], 5, 3)
    assert result["verdict"] == "pass"

    # Disallowed: outside mutable scope
    result = validate_patch_policy(config, ["README.md"], 1, 0)
    assert result["verdict"] == "fail"
    assert any("outside mutable" in v for v in result["violations"])

    print("PASS: test_policy_mutable_paths")


def test_policy_protected_paths():
    """Test protected path enforcement."""
    config = {
        "scope": {
            "mutable_paths": [],
            "protected_paths": [".evolve/", "tests/"],
            "max_changed_files": 5,
            "max_diff_lines": 250,
        }
    }

    result = validate_patch_policy(config, [".evolve/evolve.yaml"], 1, 1)
    assert result["verdict"] == "fail"
    assert any("protected" in v.lower() for v in result["violations"])

    result = validate_patch_policy(config, ["tests/test_solver.py"], 2, 1)
    assert result["verdict"] == "fail"

    print("PASS: test_policy_protected_paths")


def test_policy_file_limit():
    """Test max changed files enforcement."""
    config = {
        "scope": {
            "mutable_paths": [],
            "protected_paths": [],
            "max_changed_files": 2,
            "max_diff_lines": 250,
        }
    }

    result = validate_patch_policy(config, ["a.py", "b.py", "c.py"], 3, 0)
    assert result["verdict"] == "fail"
    assert any("3 files" in v for v in result["violations"])

    print("PASS: test_policy_file_limit")


def test_policy_diff_limit():
    """Test max diff lines enforcement."""
    config = {
        "scope": {
            "mutable_paths": [],
            "protected_paths": [],
            "max_changed_files": 10,
            "max_diff_lines": 50,
        }
    }

    result = validate_patch_policy(config, ["a.py"], 30, 25)
    assert result["verdict"] == "fail"
    assert any("55 lines" in v for v in result["violations"])

    print("PASS: test_policy_diff_limit")


def test_selection_gates_fail():
    """Test that gate failures cause rejection."""
    results = [
        {"evaluator": "tests", "type": "gate", "status": "failed"},
        {"evaluator": "score", "type": "metric", "status": "completed", "value": 100.0},
    ]
    config = {
        "objective": {"primary": {"name": "score", "direction": "maximize"}},
        "validation": {"minimum_improvement_percent": 2, "maximum_variance_percent": 5},
    }

    comparison = compare_metrics(None, results, config)
    assert comparison["decision"] == "rejected"
    assert "gate" in comparison["reason"].lower()

    print("PASS: test_selection_gates_fail")


def test_selection_retained():
    """Test that a candidate with improvement is retained."""
    baseline = {
        "primary_metric": {"name": "score", "value": 100.0},
        "evaluator_results": [],
    }
    results = [
        {"evaluator": "tests", "type": "gate", "status": "passed"},
        {"evaluator": "score", "type": "metric", "status": "completed", "value": 105.0, "variance_percent": 0.5},
    ]
    config = {
        "objective": {
            "primary": {"name": "score", "direction": "maximize"},
            "guardrails": [],
        },
        "validation": {"minimum_improvement_percent": 2, "maximum_variance_percent": 5},
    }

    comparison = compare_metrics(baseline, results, config)
    assert comparison["decision"] == "retained"

    print("PASS: test_selection_retained")


def test_selection_rejected_no_improvement():
    """Test that a candidate without improvement is rejected."""
    baseline = {
        "primary_metric": {"name": "score", "value": 100.0},
        "evaluator_results": [],
    }
    results = [
        {"evaluator": "tests", "type": "gate", "status": "passed"},
        {"evaluator": "score", "type": "metric", "status": "completed", "value": 99.0, "variance_percent": 0.5},
    ]
    config = {
        "objective": {
            "primary": {"name": "score", "direction": "maximize"},
            "guardrails": [],
        },
        "validation": {"minimum_improvement_percent": 2, "maximum_variance_percent": 5},
    }

    comparison = compare_metrics(baseline, results, config)
    assert comparison["decision"] == "rejected"

    print("PASS: test_selection_rejected_no_improvement")


def test_selection_neutral():
    """Test that a small improvement below threshold is neutral."""
    baseline = {
        "primary_metric": {"name": "score", "value": 100.0},
        "evaluator_results": [],
    }
    results = [
        {"evaluator": "tests", "type": "gate", "status": "passed"},
        {"evaluator": "score", "type": "metric", "status": "completed", "value": 100.5, "variance_percent": 0.2},
    ]
    config = {
        "objective": {
            "primary": {"name": "score", "direction": "maximize"},
            "guardrails": [],
        },
        "validation": {"minimum_improvement_percent": 2, "maximum_variance_percent": 5},
    }

    comparison = compare_metrics(baseline, results, config)
    assert comparison["decision"] == "neutral"

    print("PASS: test_selection_neutral")


def test_improvement_computation():
    """Test improvement percentage calculation."""
    # Maximize: 100 -> 110 = +10%
    assert abs(_compute_improvement(100, 110, "maximize") - 10.0) < 0.01
    # Maximize: 100 -> 90 = -10%
    assert abs(_compute_improvement(100, 90, "maximize") - (-10.0)) < 0.01
    # Minimize: 100 -> 90 = +10%
    assert abs(_compute_improvement(100, 90, "minimize") - 10.0) < 0.01
    # Minimize: 100 -> 110 = -10%
    assert abs(_compute_improvement(100, 110, "minimize") - (-10.0)) < 0.01

    print("PASS: test_improvement_computation")


def test_memory_empty():
    """Test empty memory structure."""
    m = _empty_memory()
    assert isinstance(m["approaches_tried"], list)
    assert isinstance(m["failed_approaches"], list)
    assert len(m["approaches_tried"]) == 0

    print("PASS: test_memory_empty")


def test_memory_equivalent_detection():
    """Test duplicate experiment detection."""
    memory = _empty_memory()
    memory["failed_approaches"].append({
        "approach": "increase learning rate to 0.1",
        "experiments": ["exp-0001"],
        "outcome": "rejected",
        "reason": "diverged",
    })

    # Same approach should be detected
    assert is_equivalent_experiment(memory, "increase learning rate to 0.1")

    # Different approach should not
    assert not is_equivalent_experiment(memory, "reduce max_depth to 10")

    print("PASS: test_memory_equivalent_detection")


def test_memory_persistence():
    """Test that memory saves and loads correctly."""
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = Path(tmpdir)
        (run_dir / "memory").mkdir()

        memory = _empty_memory()
        memory["confirmed_improvements"].append({"approach": "test", "experiment": "exp-0001"})
        save_search_memory(run_dir, memory)

        loaded = load_search_memory(run_dir)
        assert len(loaded["confirmed_improvements"]) == 1
        assert loaded["confirmed_improvements"][0]["approach"] == "test"

        print("PASS: test_memory_persistence")


def test_experiment_id_generation():
    """Test experiment ID generation."""
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = Path(tmpdir)
        experiments_dir = run_dir / "experiments"
        experiments_dir.mkdir()

        assert next_experiment_id(run_dir) == "exp-0001"

        (experiments_dir / "exp-0001").mkdir()
        assert next_experiment_id(run_dir) == "exp-0002"

        (experiments_dir / "exp-0002").mkdir()
        (experiments_dir / "exp-0005").mkdir()
        assert next_experiment_id(run_dir) == "exp-0006"

        print("PASS: test_experiment_id_generation")


def test_protected_file_hashing():
    """Test protected file tamper detection."""
    with tempfile.TemporaryDirectory() as tmpdir:
        root = Path(tmpdir)
        protected_dir = root / ".evolve"
        protected_dir.mkdir()
        (protected_dir / "config.yaml").write_text("version: 1", encoding="utf-8")

        config = {"scope": {"protected_paths": [".evolve/"]}}
        hashes_before = hash_protected_files(config, root)
        assert len(hashes_before) > 0

        # No modification: should match
        hashes_after = hash_protected_files(config, root)
        modified = verify_protected_files(hashes_before, hashes_after)
        assert len(modified) == 0

        # Modify a protected file
        (protected_dir / "config.yaml").write_text("version: 2", encoding="utf-8")
        hashes_after = hash_protected_files(config, root)
        modified = verify_protected_files(hashes_before, hashes_after)
        assert len(modified) > 0

        print("PASS: test_protected_file_hashing")


def test_worktree_lifecycle():
    """Test worktree creation and cleanup."""
    repo = FixtureRepo()
    try:
        with tempfile.TemporaryDirectory() as state_dir:
            wt_path = Path(state_dir) / "worktrees" / "exp-test"

            # Create
            result = create_worktree(repo.root, wt_path, "exp-test")
            assert result["status"] == "created"
            assert wt_path.exists()
            assert (wt_path / "src" / "solver.py").exists()

            # Get diff (should be empty)
            diff = get_worktree_diff(wt_path)
            assert diff["files_count"] == 0

            # Modify a file in the worktree
            solver = wt_path / "src" / "solver.py"
            solver.write_text('def compute(x):\n    return x * 3\n', encoding="utf-8")

            diff = get_worktree_diff(wt_path)
            assert diff["files_count"] == 1
            assert "src/solver.py" in diff["files_changed"]
            assert diff["additions"] > 0 or diff["deletions"] > 0

            # Cleanup
            result = cleanup_worktree(repo.root, wt_path)
            assert result["removed"]
            assert not wt_path.exists()

            print("PASS: test_worktree_lifecycle")
    finally:
        repo.cleanup()


def test_run_state_lifecycle():
    """Test run state creation, save, load."""
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = Path(tmpdir)
        for subdir in ["baseline", "experiments", "worktrees", "logs", "artifacts", "memory", "reports"]:
            (run_dir / subdir).mkdir(parents=True)

        state = {
            "run_id": "test-run",
            "status": "idle",
            "generation": 0,
            "experiments_run": 0,
        }
        save_run_state(run_dir, state)

        loaded = load_run_state(run_dir)
        assert loaded["run_id"] == "test-run"
        assert loaded["status"] == "idle"
        assert "updated_at" in loaded

        # Update and reload
        loaded["status"] = "running"
        loaded["generation"] = 5
        save_run_state(run_dir, loaded)

        reloaded = load_run_state(run_dir)
        assert reloaded["status"] == "running"
        assert reloaded["generation"] == 5

        print("PASS: test_run_state_lifecycle")


def test_deep_merge():
    """Test configuration deep merge."""
    base = {"a": 1, "b": {"c": 2, "d": 3}}
    override = {"b": {"c": 99}, "e": 4}
    result = _deep_merge(base, override)
    assert result["a"] == 1
    assert result["b"]["c"] == 99
    assert result["b"]["d"] == 3
    assert result["e"] == 4

    print("PASS: test_deep_merge")


def test_pattern_matching():
    """Test glob pattern matching for policy paths."""
    assert _matches_any_pattern(".evolve/config.yaml", [".evolve/"])
    assert _matches_any_pattern("tests/test_solver.py", ["tests/"])
    assert _matches_any_pattern("src/solver.py", ["src/*.py"])
    assert not _matches_any_pattern("README.md", ["src/"])
    assert not _matches_any_pattern("other/file.py", [".evolve/", "tests/"])

    print("PASS: test_pattern_matching")


def test_equivalence_blocks_experiment():
    """Test that equivalent experiments are rejected before worktree creation."""
    repo = FixtureRepo()
    try:
        config = load_and_validate_config(repo.root)
        # Override data directory to a temp location
        data_dir = tempfile.mkdtemp(prefix="evolve_equiv_")
        config["_data_directory"] = data_dir

        info = RepositoryInfo.from_path(repo.root)

        from evolve_runtime.experiments import run_single_experiment
        from evolve_runtime.memory import save_search_memory, _empty_memory
        from evolve_runtime.execution import resolve_run_directory

        # Seed the memory with a known failed approach
        run_dir = resolve_run_directory(config, create=True)
        memory = _empty_memory()
        memory["failed_approaches"].append({
            "approach": "increase multiplier to 5",
            "experiments": ["exp-prior"],
            "outcome": "rejected",
            "reason": "No improvement",
        })
        save_search_memory(run_dir, memory)

        # Now running the same hypothesis should be blocked
        result = run_single_experiment(config, info, hypothesis="increase multiplier to 5")
        assert result["status"] == "rejected", f"Expected rejected, got {result['status']}"
        assert "equivalent" in result.get("rejection_reason", "").lower(), \
            f"Expected equivalence rejection, got: {result.get('rejection_reason')}"

        import shutil
        shutil.rmtree(data_dir, ignore_errors=True)
        print("PASS: test_equivalence_blocks_experiment")
    finally:
        repo.cleanup()


def run_all_tests():
    """Run all tests and report results."""
    tests = [
        test_deep_merge,
        test_pattern_matching,
        test_configuration_valid,
        test_configuration_missing,
        test_configuration_invalid_version,
        test_configuration_auto_merge_rejected,
        test_repository_identity,
        test_repository_dirty_detection,
        test_policy_mutable_paths,
        test_policy_protected_paths,
        test_policy_file_limit,
        test_policy_diff_limit,
        test_selection_gates_fail,
        test_selection_retained,
        test_selection_rejected_no_improvement,
        test_selection_neutral,
        test_improvement_computation,
        test_memory_empty,
        test_memory_equivalent_detection,
        test_memory_persistence,
        test_experiment_id_generation,
        test_protected_file_hashing,
        test_worktree_lifecycle,
        test_run_state_lifecycle,
        test_equivalence_blocks_experiment,
    ]

    passed = 0
    failed = 0
    errors: list[str] = []

    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            failed += 1
            errors.append(f"FAIL: {test.__name__}: {e}")
            import traceback
            traceback.print_exc()

    print(f"\n{'='*60}")
    print(f"Results: {passed} passed, {failed} failed, {passed + failed} total")
    if errors:
        print("\nFailures:")
        for error in errors:
            print(f"  {error}")
    print(f"{'='*60}")

    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
