"""Repository identity and Git operations."""
from __future__ import annotations

import hashlib
import subprocess
from dataclasses import dataclass, field
from pathlib import Path


def _git(repo_root: Path, *args: str) -> str:
    """Run a git command and return stdout, or 'unknown' on failure."""
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            check=True,
        )
        return result.stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "unknown"


def compute_repo_id(repo_root: Path) -> str:
    """Compute a stable repository identifier.

    Uses remote URL + repo name + first commit hash to create a deterministic ID.
    """
    remote = _git(repo_root, "remote", "get-url", "origin")
    first_commit = _git(repo_root, "rev-list", "--max-parents=0", "HEAD")
    repo_name = repo_root.name

    identity_string = f"{remote}:{repo_name}:{first_commit}"
    return hashlib.sha256(identity_string.encode()).hexdigest()[:16]


@dataclass
class RepositoryInfo:
    """Information about the target repository."""

    root: Path
    repo_id: str
    name: str
    remote_url: str
    current_branch: str
    head_commit: str
    is_clean: bool
    has_staged: bool
    languages: list[str] = field(default_factory=list)
    frameworks: list[str] = field(default_factory=list)
    build_system: str = ""

    @classmethod
    def from_path(cls, repo_root: Path) -> RepositoryInfo:
        """Create RepositoryInfo by inspecting the repository at the given path."""
        repo_root = repo_root.resolve()

        if not (repo_root / ".git").exists():
            raise ValueError(f"Not a Git repository: {repo_root}")

        remote_url = _git(repo_root, "remote", "get-url", "origin")
        current_branch = _git(repo_root, "rev-parse", "--abbrev-ref", "HEAD")
        head_commit = _git(repo_root, "rev-parse", "--short", "HEAD")

        # Check working tree cleanliness
        status_output = _git(repo_root, "status", "--porcelain")
        is_clean = len(status_output) == 0
        has_staged = any(
            line[0] in "ACDMR" for line in status_output.splitlines() if line
        ) if status_output else False

        # Detect rebase/merge in progress
        if (repo_root / ".git" / "rebase-merge").exists() or (repo_root / ".git" / "MERGE_HEAD").exists():
            raise ValueError("Git rebase or merge in progress. Complete or abort before using Evolve.")

        # Detect languages
        languages = _detect_languages(repo_root)
        frameworks = _detect_frameworks(repo_root)
        build_system = _detect_build_system(repo_root)

        return cls(
            root=repo_root,
            repo_id=compute_repo_id(repo_root),
            name=repo_root.name,
            remote_url=remote_url,
            current_branch=current_branch,
            head_commit=head_commit,
            is_clean=is_clean,
            has_staged=has_staged,
            languages=languages,
            frameworks=frameworks,
            build_system=build_system,
        )

    def validate_clean(self) -> None:
        """Raise if the working directory is not clean."""
        if not self.is_clean:
            raise ValueError(
                "Working directory is not clean. Commit or stash changes before running experiments.\n"
                "Run 'git status' to see uncommitted changes."
            )


def _detect_languages(repo_root: Path) -> list[str]:
    """Detect programming languages used in the repository."""
    langs: list[str] = []
    extensions = {
        ".py": "Python",
        ".js": "JavaScript",
        ".ts": "TypeScript",
        ".java": "Java",
        ".go": "Go",
        ".rs": "Rust",
        ".rb": "Ruby",
        ".cs": "C#",
        ".cpp": "C++",
        ".c": "C",
    }
    found: set[str] = set()
    for ext, lang in extensions.items():
        # Check src/ first, then root (limit search depth)
        for pattern in [f"src/**/*{ext}", f"*{ext}"]:
            if list(repo_root.glob(pattern))[:1]:
                found.add(lang)
                break
    return sorted(found)


def _detect_frameworks(repo_root: Path) -> list[str]:
    """Detect frameworks used in the repository."""
    frameworks: list[str] = []

    # Python frameworks
    if (repo_root / "pyproject.toml").exists():
        try:
            text = (repo_root / "pyproject.toml").read_text(encoding="utf-8")
            if "scikit-learn" in text or "sklearn" in text:
                frameworks.append("scikit-learn")
            if "torch" in text or "pytorch" in text:
                frameworks.append("PyTorch")
            if "tensorflow" in text:
                frameworks.append("TensorFlow")
            if "pandas" in text:
                frameworks.append("pandas")
            if "flask" in text:
                frameworks.append("Flask")
            if "django" in text:
                frameworks.append("Django")
            if "fastapi" in text:
                frameworks.append("FastAPI")
        except OSError:
            pass

    # Node.js
    if (repo_root / "package.json").exists():
        frameworks.append("Node.js")

    return frameworks


def _detect_build_system(repo_root: Path) -> str:
    """Detect the primary build system."""
    checks = [
        ("pyproject.toml", "setuptools/pip"),
        ("Makefile", "make"),
        ("build.gradle", "Gradle"),
        ("pom.xml", "Maven"),
        ("Cargo.toml", "Cargo"),
        ("package.json", "npm"),
        ("CMakeLists.txt", "CMake"),
    ]
    for filename, system in checks:
        if (repo_root / filename).exists():
            return system
    return "unknown"
