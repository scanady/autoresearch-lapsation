"""Repository readiness assessment."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .repository import RepositoryInfo

# Directories to skip when scanning the repository tree.
_IGNORED_DIRS = {
    ".venv", "venv", "env", ".env",
    "node_modules",
    ".git",
    "__pycache__",
    ".tox", ".nox",
    ".mypy_cache", ".pytest_cache", ".ruff_cache",
    "dist", "build", ".build", ".eggs", "*.egg-info",
}


def _filtered_rglob(root: Path, pattern: str) -> list[Path]:
    """Like Path.rglob but skips ignored directories."""
    results: list[Path] = []
    for p in root.rglob(pattern):
        parts = p.relative_to(root).parts
        if any(part in _IGNORED_DIRS for part in parts):
            continue
        results.append(p)
    return results


def assess_repository(repo: RepositoryInfo) -> dict[str, Any]:
    """Analyze a repository and produce an evolution readiness assessment.

    Returns a structured assessment dictionary.
    """
    root = repo.root

    tests = _assess_tests(root)
    benchmarks = _assess_benchmarks(root)
    reproducibility = _assess_reproducibility(root)
    targets = _identify_optimization_targets(root)
    ci = _assess_ci(root)

    # Compute overall rating
    rating = _compute_rating(tests, benchmarks, reproducibility)

    gaps: list[str] = []
    recommendations: list[str] = []

    if not tests["unit_tests"]["present"]:
        gaps.append("No unit tests found")
        recommendations.append("Add a test suite before enabling autonomous evolution")

    if not benchmarks["present"]:
        gaps.append("No benchmarks found")
        recommendations.append("Create reproducible benchmarks for the optimization target")

    if not reproducibility["pinned_dependencies"]:
        gaps.append("Dependencies not pinned to exact versions")
        recommendations.append("Pin dependency versions for reproducible builds")

    if not repo.is_clean:
        gaps.append("Working directory has uncommitted changes")
        recommendations.append("Commit or stash changes before assessment")

    return {
        "repository": {
            "name": repo.name,
            "repo_id": repo.repo_id,
            "languages": repo.languages,
            "frameworks": repo.frameworks,
            "build_system": repo.build_system,
            "remote_url": repo.remote_url,
            "branch": repo.current_branch,
            "commit": repo.head_commit,
            "clean": repo.is_clean,
        },
        "tests": tests,
        "benchmarks": benchmarks,
        "reproducibility": reproducibility,
        "ci": ci,
        "optimization_targets": targets,
        "gaps": gaps,
        "recommended_actions": recommendations,
        "overall_rating": rating,
    }


def _assess_tests(root: Path) -> dict[str, Any]:
    """Assess test infrastructure."""
    test_dirs = ["tests", "test", "spec"]
    test_files: list[Path] = []

    for d in test_dirs:
        test_dir = root / d
        if test_dir.is_dir():
            test_files.extend(test_dir.rglob("test_*.py"))
            test_files.extend(test_dir.rglob("*_test.py"))
            test_files.extend(test_dir.rglob("*.test.js"))
            test_files.extend(test_dir.rglob("*.test.ts"))
            test_files.extend(test_dir.rglob("*.spec.js"))
            test_files.extend(test_dir.rglob("*.spec.ts"))

    # Also check for test files in src/
    src_dir = root / "src"
    if src_dir.is_dir():
        test_files.extend(src_dir.rglob("test_*.py"))
        test_files.extend(src_dir.rglob("*_test.py"))

    # Check for pytest.ini, setup.cfg [tool:pytest], pyproject.toml [tool.pytest]
    has_pytest_config = False
    for config_name in ["pytest.ini", "setup.cfg", "pyproject.toml"]:
        config_path = root / config_name
        if config_path.exists():
            try:
                text = config_path.read_text(encoding="utf-8")
                if "pytest" in text.lower():
                    has_pytest_config = True
            except OSError:
                pass

    unit_tests = {
        "present": len(test_files) > 0 or has_pytest_config,
        "count": len(test_files),
        "reliability": "unknown",
        "config_found": has_pytest_config,
    }

    # Check for integration/e2e test directories
    integration_dirs = ["integration_tests", "e2e", "functional_tests"]
    integration_files: list[Path] = []
    for d in integration_dirs:
        idir = root / d
        if idir.is_dir():
            integration_files.extend(idir.rglob("*"))

    integration_tests = {
        "present": len(integration_files) > 0,
        "count": len(integration_files),
        "reliability": "unknown",
    }

    return {
        "unit_tests": unit_tests,
        "integration_tests": integration_tests,
    }


def _assess_benchmarks(root: Path) -> dict[str, Any]:
    """Assess benchmark infrastructure."""
    benchmark_indicators = [
        "benchmarks",
        "bench",
        "perf",
        "benchmark.py",
        "bench.py",
    ]

    found: list[str] = []
    for indicator in benchmark_indicators:
        path = root / indicator
        if path.exists():
            found.append(str(path.relative_to(root)))

    # Check for ML evaluation patterns
    eval_files = _filtered_rglob(root, "*eval*") + _filtered_rglob(root, "*metric*")
    eval_files = [f for f in eval_files if f.is_file() and f.suffix in (".py", ".sh", ".js", ".ts")]

    # Check for results files (common in ML projects)
    results_files = _filtered_rglob(root, "results.json*") + _filtered_rglob(root, "metrics.json")

    return {
        "present": len(found) > 0 or len(eval_files) > 0 or len(results_files) > 0,
        "benchmark_dirs": found,
        "evaluation_files": [str(f.relative_to(root)) for f in eval_files[:10]],
        "results_files": [str(f.relative_to(root)) for f in results_files[:5]],
        "variability": "unknown",
    }


def _assess_reproducibility(root: Path) -> dict[str, Any]:
    """Assess reproducibility factors."""
    # Pinned dependencies
    pinned = False
    lock_files = ["poetry.lock", "Pipfile.lock", "package-lock.json", "yarn.lock", "Cargo.lock"]
    for lock_file in lock_files:
        if (root / lock_file).exists():
            pinned = True
            break

    # Check pyproject.toml for pinned versions (e.g., "==")
    pyproject = root / "pyproject.toml"
    if pyproject.exists():
        try:
            text = pyproject.read_text(encoding="utf-8")
            if "==" in text:
                pinned = True
        except OSError:
            pass

    # Seeded randomness - check for random_seed, RANDOM_SEED, seed= patterns
    seeded = False
    src_dir = root / "src"
    if src_dir.is_dir():
        for py_file in src_dir.rglob("*.py"):
            try:
                text = py_file.read_text(encoding="utf-8")
                if any(pat in text.lower() for pat in ["random_seed", "random_state", "seed="]):
                    seeded = True
                    break
            except OSError:
                pass

    return {
        "deterministic_build": (root / "pyproject.toml").exists() or (root / "package.json").exists(),
        "pinned_dependencies": pinned,
        "seeded_randomness": seeded,
    }


def _identify_optimization_targets(root: Path) -> list[dict[str, str]]:
    """Identify possible optimization targets in the repository."""
    targets: list[dict[str, str]] = []

    # ML training scripts
    for pattern in ["train*.py", "training*.py"]:
        for f in _filtered_rglob(root, pattern):
            if f.is_file():
                targets.append({
                    "type": "ml_training",
                    "path": str(f.relative_to(root)),
                    "description": "ML training script - possible metric optimization",
                })

    # Performance-sensitive code
    for pattern in ["benchmark*.py", "perf*.py"]:
        for f in _filtered_rglob(root, pattern):
            if f.is_file():
                targets.append({
                    "type": "performance",
                    "path": str(f.relative_to(root)),
                    "description": "Performance-related code",
                })

    # Existing evaluation/metric code
    for pattern in ["eval*.py", "metric*.py"]:
        for f in _filtered_rglob(root, pattern):
            if f.is_file() and ("evaluate" in f.stem.lower() or "metric" in f.stem.lower()):
                targets.append({
                    "type": "evaluation",
                    "path": str(f.relative_to(root)),
                    "description": "Evaluation or metric computation",
                })

    return targets[:10]


def _assess_ci(root: Path) -> dict[str, Any]:
    """Assess CI configuration."""
    ci_paths = {
        ".github/workflows": "GitHub Actions",
        ".gitlab-ci.yml": "GitLab CI",
        "Jenkinsfile": "Jenkins",
        ".circleci": "CircleCI",
        ".travis.yml": "Travis CI",
        "azure-pipelines.yml": "Azure Pipelines",
    }

    found: list[str] = []
    for path, name in ci_paths.items():
        if (root / path).exists():
            found.append(name)

    return {
        "present": len(found) > 0,
        "systems": found,
    }


def _compute_rating(
    tests: dict[str, Any],
    benchmarks: dict[str, Any],
    reproducibility: dict[str, Any],
) -> str:
    """Compute overall readiness rating."""
    has_tests = tests["unit_tests"]["present"]
    has_benchmarks = benchmarks["present"]
    has_repro = reproducibility["deterministic_build"] and reproducibility["seeded_randomness"]

    if has_tests and has_benchmarks and has_repro:
        return "High suitability"
    if has_tests and (has_benchmarks or has_repro):
        return "Moderate suitability with evaluator work"
    if has_tests:
        return "Low suitability for autonomous evolution"
    return "Not currently suitable"
