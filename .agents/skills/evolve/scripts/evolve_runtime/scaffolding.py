"""Scaffold .evolve/ directory in the target repository."""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from .repository import RepositoryInfo

# Location of asset templates: evolve_runtime/ → scripts/ → evolve/ → assets/
ASSETS_DIR = Path(__file__).resolve().parent.parent.parent / "assets"


def scaffold_evolve_directory(repo: RepositoryInfo, force: bool = False) -> dict[str, Any]:
    """Create .evolve/ directory structure from templates.

    Returns a summary of created files.
    """
    evolve_dir = repo.root / ".evolve"
    created: list[str] = []
    skipped: list[str] = []

    # Directory structure
    dirs_to_create = [
        evolve_dir,
        evolve_dir / "objectives",
        evolve_dir / "evaluators",
        evolve_dir / "adapters",
        evolve_dir / "policies",
        evolve_dir / "fixtures",
    ]
    for d in dirs_to_create:
        d.mkdir(parents=True, exist_ok=True)

    # Copy template files
    file_mappings = [
        ("evolve.yaml", evolve_dir / "evolve.yaml"),
        ("charter.md", evolve_dir / "charter.md"),
        ("objective.yaml", evolve_dir / "objectives" / "primary.yaml"),
        ("scope.yaml", evolve_dir / "policies" / "scope.yaml"),
        ("evaluator.yaml", evolve_dir / "evaluators" / "correctness.yaml"),
        ("promotion.yaml", evolve_dir / "policies" / "promotion.yaml"),
    ]

    for asset_name, target_path in file_mappings:
        asset_path = ASSETS_DIR / asset_name
        if not asset_path.exists():
            continue

        if target_path.exists() and not force:
            skipped.append(str(target_path.relative_to(repo.root)))
            continue

        shutil.copy2(asset_path, target_path)
        created.append(str(target_path.relative_to(repo.root)))

    # Customize evolve.yaml with repository information
    evolve_yaml_path = evolve_dir / "evolve.yaml"
    if evolve_yaml_path.exists():
        _customize_config(evolve_yaml_path, repo)

    # Create adapter stubs
    _create_adapter_stubs(evolve_dir / "adapters", repo, force)

    # Create README
    readme_path = evolve_dir / "README.md"
    if not readme_path.exists() or force:
        readme_path.write_text(_generate_readme(repo), encoding="utf-8")
        created.append(str(readme_path.relative_to(repo.root)))

    return {
        "evolve_directory": str(evolve_dir.relative_to(repo.root)),
        "files_created": created,
        "files_skipped": skipped,
        "message": (
            f"Scaffolded .evolve/ with {len(created)} files. "
            f"Skipped {len(skipped)} existing files."
        ),
    }


def _customize_config(config_path: Path, repo: RepositoryInfo) -> None:
    """Replace placeholder values in the config with repository-specific values."""
    text = config_path.read_text(encoding="utf-8")
    text = text.replace('name: ""  # Repository name', f'name: "{repo.name}"', 1)
    config_path.write_text(text, encoding="utf-8")


def _create_adapter_stubs(adapters_dir: Path, repo: RepositoryInfo, force: bool) -> None:
    """Create thin adapter scripts for build, test, and benchmark."""
    build_cmd = _guess_build_command(repo)
    test_cmd = _guess_test_command(repo)

    adapters = {
        "build.sh": f"#!/usr/bin/env bash\nset -euo pipefail\n\n{build_cmd}\n",
        "test.sh": f"#!/usr/bin/env bash\nset -euo pipefail\n\n{test_cmd}\n",
        "benchmark.sh": "#!/usr/bin/env bash\nset -euo pipefail\n\n# TODO: Add benchmark command\necho '{\"status\": \"not_configured\"}'\n",
    }

    if repo.root.drive:  # Windows
        adapters["build.bat"] = f"@echo off\n{build_cmd}\n"
        adapters["test.bat"] = f"@echo off\n{test_cmd}\n"

    for name, content in adapters.items():
        path = adapters_dir / name
        if path.exists() and not force:
            continue
        path.write_text(content, encoding="utf-8")


def _guess_build_command(repo: RepositoryInfo) -> str:
    """Guess the build command based on repository analysis."""
    if "Python" in repo.languages:
        if (repo.root / "pyproject.toml").exists():
            return "pip install -e . --quiet"
    if "JavaScript" in repo.languages or "TypeScript" in repo.languages:
        return "npm run build"
    return "echo 'No build step configured'"


def _guess_test_command(repo: RepositoryInfo) -> str:
    """Guess the test command based on repository analysis."""
    if "Python" in repo.languages:
        return "python -m pytest"
    if "JavaScript" in repo.languages or "TypeScript" in repo.languages:
        return "npm test"
    return "echo 'No test command configured'"


def _generate_readme(repo: RepositoryInfo) -> str:
    """Generate a README for the .evolve/ directory."""
    return f"""# Evolution Configuration

This directory contains the configuration contract for the Evolve skill.

## Repository: {repo.name}

## Structure

```
.evolve/
├── evolve.yaml         # Main configuration
├── charter.md          # Evolution charter and constraints
├── objectives/         # Measurable improvement targets
│   └── primary.yaml
├── evaluators/         # Evaluation definitions
│   └── correctness.yaml
├── adapters/           # Build/test/benchmark wrappers
│   ├── build.sh
│   ├── test.sh
│   └── benchmark.sh
├── policies/           # Scope, dependency, and promotion rules
│   ├── scope.yaml
│   └── promotion.yaml
└── fixtures/           # Test data for evaluators
```

## Usage

1. Edit `evolve.yaml` to configure scope, objectives, and limits
2. Customize adapter scripts for your build/test/benchmark commands
3. Define evaluators in `evaluators/`
4. Set scope policies in `policies/scope.yaml`
5. Run `evolve validate` to check configuration
6. Run `evolve baseline` to establish baseline measurements
7. Run `evolve experiment --hypothesis "..."` to run one experiment
"""
