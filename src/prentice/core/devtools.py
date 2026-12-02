"""Local developer utilities that do not require network services."""
from __future__ import annotations

import fnmatch
import json
import os
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

IGNORED_SEARCH_DIRS = {
    ".git", ".hg", ".svn", ".venv", "venv", "env", "node_modules",
    "target", "dist", "build", "__pycache__", ".mypy_cache", ".pytest_cache",
    ".ruff_cache", ".idea", ".vscode", ".next", ".nuxt", "coverage",
}
MAX_SEARCH_FILE_BYTES = 1_000_000
MAX_SEARCH_RESULTS = 500


@dataclass(frozen=True)
class ProjectTask:
    name: str
    description: str
    command: str
    group: str


@dataclass(frozen=True)
class SearchMatch:
    path: str
    relative_path: str
    line: int
    text: str


def project_python(root: Path) -> str:
    windows = root / ".venv" / "Scripts" / "python.exe"
    posix = root / ".venv" / "bin" / "python"
    if windows.is_file():
        return r".\.venv\Scripts\python.exe"
    if posix.is_file():
        return "./.venv/bin/python"
    return "python"


def suggest_project_tasks(path: str | Path) -> list[ProjectTask]:
    root = Path(path).expanduser().resolve(strict=True)
    if not root.is_dir():
        raise NotADirectoryError(str(root))
    tasks: list[ProjectTask] = []

    python_files = any((root / name).is_file() for name in ("pyproject.toml", "setup.py", "requirements.txt", "Pipfile"))
    if python_files:
        python = project_python(root)
        tasks.extend((
            ProjectTask("Run Python tests", "Run the project's pytest suite.", f"{python} -m pytest", "Python"),
            ProjectTask("Check Python dependencies", "Report broken or incompatible installed packages.", f"{python} -m pip check", "Python"),
        ))
        source_root = root / "src"
        if source_root.is_dir():
            compile_target = "src"
        else:
            top_level_python = sorted(
                item.name for item in root.iterdir()
                if item.is_file() and item.suffix == ".py" and re.fullmatch(r"[A-Za-z0-9_.-]+", item.name)
            )
            compile_target = " ".join(f'\"{name}\"' for name in top_level_python)
        if compile_target:
            tasks.append(ProjectTask("Compile Python source", "Find syntax errors without running the program.", f"{python} -m compileall -q {compile_target}", "Python"))

    package_file = root / "package.json"
    if package_file.is_file():
        try:
            package = json.loads(package_file.read_text(encoding="utf-8"))
            scripts = package.get("scripts", {}) if isinstance(package, dict) else {}
        except (OSError, json.JSONDecodeError):
            scripts = {}
        manager = next((
            manager for filename, manager in (
                ("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"),
                ("bun.lockb", "bun"), ("bun.lock", "bun"),
            ) if (root / filename).is_file()
        ), "npm")
        if isinstance(scripts, dict):
            added = 0
            for name in sorted(scripts):
                if isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9:_-]+", name) and isinstance(scripts[name], str) and name not in {"preinstall", "postinstall"}:
                    command = f"{manager} run {name}" if name != "test" or manager != "npm" else "npm test"
                    tasks.append(ProjectTask(f"Run {name}", str(scripts[name]), command, "Node.js"))
                    added += 1
                    if added == 12:
                        break

    if (root / "Cargo.toml").is_file():
        tasks.extend((
            ProjectTask("Check Rust", "Compile checks without producing a release binary.", "cargo check", "Rust"),
            ProjectTask("Run Rust tests", "Run the crate's test suite.", "cargo test", "Rust"),
            ProjectTask("Check Rust formatting", "Verify rustfmt formatting.", "cargo fmt --check", "Rust"),
        ))
    if (root / "go.mod").is_file():
        tasks.extend((
            ProjectTask("Run Go tests", "Run tests in all Go packages.", "go test ./...", "Go"),
            ProjectTask("Vet Go code", "Run go vet across the module.", "go vet ./...", "Go"),
        ))
    if (root / "pom.xml").is_file():
        wrapper = "mvnw.cmd" if os.name == "nt" and (root / "mvnw.cmd").is_file() else ("./mvnw" if (root / "mvnw").is_file() else "mvn")
        tasks.append(ProjectTask("Run Maven tests", "Run the Maven test lifecycle.", f"{wrapper} test", "Java"))
    elif any((root / name).is_file() for name in ("build.gradle", "build.gradle.kts")):
        wrapper = "gradlew.bat" if os.name == "nt" and (root / "gradlew.bat").is_file() else ("./gradlew" if (root / "gradlew").is_file() else "gradle")
        tasks.append(ProjectTask("Run Gradle tests", "Run the Gradle test task.", f"{wrapper} test", "Java"))
    dotnet_projects = sorted((*root.glob("*.sln"), *root.glob("*.csproj"), *root.glob("*.fsproj")))
    if dotnet_projects:
        tasks.append(ProjectTask("Run .NET tests", "Run dotnet test for this workspace.", "dotnet test", ".NET"))

    makefile = next((root / name for name in ("Makefile", "makefile", "GNUmakefile") if (root / name).is_file()), None)
    if makefile:
        try:
            content = makefile.read_text(encoding="utf-8", errors="replace")
        except OSError:
            content = ""
        targets = sorted({
            match.group(1) for match in re.finditer(r"^([A-Za-z0-9_.-]+):(?:\s|$)", content, re.MULTILINE)
            if match.group(1) in {"test", "check", "lint", "build", "format", "fmt"}
        })
        tasks.extend(ProjectTask(f"Make {target}", f"Run the {target} Make target.", f"make {target}", "Make") for target in targets)
    return tasks


def search_project(
    path: str | Path,
    query: str,
    *,
    file_pattern: str = "*",
    regex: bool = False,
    case_sensitive: bool = False,
    limit: int = MAX_SEARCH_RESULTS,
) -> list[SearchMatch]:
    root = Path(path).expanduser().resolve(strict=True)
    if not root.is_dir():
        raise NotADirectoryError(str(root))
    if not query:
        return []
    flags = 0 if case_sensitive else re.IGNORECASE
    pattern = re.compile(query if regex else re.escape(query), flags)
    matches: list[SearchMatch] = []
    safe_limit = max(1, min(limit, MAX_SEARCH_RESULTS))
    for current, directories, filenames in os.walk(root, topdown=True, followlinks=False):
        directories[:] = [name for name in directories if name not in IGNORED_SEARCH_DIRS and not name.startswith(".git")]
        for filename in filenames:
            if not fnmatch.fnmatch(filename, file_pattern):
                continue
            item = Path(current) / filename
            try:
                if item.is_symlink() or item.stat().st_size > MAX_SEARCH_FILE_BYTES:
                    continue
                with item.open("rb") as stream:
                    raw = stream.read(MAX_SEARCH_FILE_BYTES + 1)
                if b"\0" in raw:
                    continue
                content = raw.decode("utf-8-sig")
            except (OSError, UnicodeError):
                continue
            for number, line in enumerate(content.splitlines(), start=1):
                if pattern.search(line):
                    matches.append(SearchMatch(
                        str(item), str(item.relative_to(root)), number, line.strip()[:240],
                    ))
                    if len(matches) >= safe_limit:
                        return matches
    return matches


def validate_data(text: str, format_name: str) -> str:
    mode = format_name.strip().casefold()
    if mode == "json":
        value = json.loads(text)
        return json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    if mode == "toml":
        tomllib.loads(text)
        return text if text.endswith("\n") else text + "\n"
    raise ValueError(f"Unsupported format: {format_name}")


_GITIGNORE: dict[str, tuple[str, ...]] = {
    "Python": ("__pycache__/", "*.py[cod]", "*.egg-info/", ".venv/", "venv/", ".pytest_cache/", ".mypy_cache/", ".ruff_cache/"),
    "Node.js": ("node_modules/", "dist/", ".next/", ".nuxt/", "coverage/", "npm-debug.log*"),
    "Rust": ("target/",),
    "Go": ("*.test", "*.out", "vendor/"),
    "Java": ("target/", "build/", ".gradle/"),
    ".NET": ("bin/", "obj/", "*.user", "*.suo"),
}
_GITIGNORE_OS: dict[str, tuple[str, ...]] = {
    "Windows": ("Thumbs.db", "Desktop.ini", "*.lnk"),
    "macOS": (".DS_Store", ".AppleDouble", ".LSOverride"),
    "Linux": (".directory", "*~"),
}
_GITIGNORE_TOOLS = (".idea/", ".vscode/", "*.swp", "*.swo", ".env", ".env.*", "!.env.example")


def generate_gitignore(languages: Iterable[str], operating_systems: Iterable[str] = ()) -> str:
    lines = ["# Generated by Prentice", "# Local developer files and build output"]
    selected_languages = set(languages)
    selected_os = set(operating_systems)
    for language in ("Python", "Node.js", "Rust", "Go", "Java", ".NET"):
        if language in selected_languages:
            lines.extend(_GITIGNORE[language])
    for name in ("Windows", "macOS", "Linux"):
        if name in selected_os:
            lines.extend(_GITIGNORE_OS[name])
    lines.extend(_GITIGNORE_TOOLS)
    return "\n".join(dict.fromkeys(lines)) + "\n"
