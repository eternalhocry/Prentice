"""Project detection and read-only repository inspection."""
from __future__ import annotations

import shutil
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path


MARKERS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Python", ("pyproject.toml", "setup.py", "requirements.txt", "Pipfile")),
    ("Node.js", ("package.json", "pnpm-workspace.yaml")),
    ("Rust", ("Cargo.toml",)),
    ("Go", ("go.mod",)),
    ("Java", ("pom.xml", "build.gradle", "build.gradle.kts")),
    (".NET", ("*.sln", "*.csproj", "*.fsproj")),
)


@dataclass(frozen=True)
class ProjectInfo:
    name: str
    path: str
    languages: tuple[str, ...]
    is_git_repository: bool
    git_branch: str | None = None
    changed_files: int | None = None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def detect_languages(root: Path) -> tuple[str, ...]:
    found: list[str] = []
    for language, markers in MARKERS:
        if any(any(root.glob(marker)) for marker in markers):
            found.append(language)
    return tuple(found) or ("Unknown",)


def _git_value(root: Path, *args: str) -> str | None:
    git = shutil.which("git")
    if not git:
        return None
    try:
        result = subprocess.run(
            [git, *args], cwd=root, capture_output=True, text=True,
            timeout=3, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip()


def inspect_project(path: str | Path) -> ProjectInfo:
    root = Path(path).expanduser().resolve(strict=True)
    if not root.is_dir():
        raise NotADirectoryError(f"Project path is not a directory: {root}")
    top = _git_value(root, "rev-parse", "--show-toplevel")
    is_git = top is not None
    branch = _git_value(root, "rev-parse", "--abbrev-ref", "HEAD") if is_git else None
    status = _git_value(root, "status", "--porcelain") if is_git else None
    changed = len(status.splitlines()) if status is not None else None
    return ProjectInfo(
        name=root.name or str(root),
        path=str(root),
        languages=detect_languages(root),
        is_git_repository=is_git,
        git_branch=branch,
        changed_files=changed,
    )

