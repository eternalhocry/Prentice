"""Optional Rust scanner with a behavior-compatible Python fallback."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

from prentice.platform.paths import data_dir
from prentice.platform.resources import resource_path

IGNORED_DIRS = {".git", ".venv", "venv", "node_modules", "target", "build", "dist", "__pycache__", ".idea", ".vscode"}


def helper_path() -> Path | None:
    name = "prentice-rust-core.exe" if os.name == "nt" else "prentice-rust-core"
    if getattr(sys, "frozen", False):
        bundled = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "rust" / "bin" / name
        if bundled.is_file():
            return bundled
    persistent = data_dir() / "rust-build" / "release" / name
    if persistent.is_file():
        return persistent
    local = resource_path(f"rust/target/release/{name}")
    return local if local.is_file() else None


def status() -> dict[str, object]:
    cargo = shutil.which("cargo")
    binary = helper_path()
    return {
        "cargo": cargo,
        "binary": str(binary) if binary else None,
        "ready": binary is not None,
        "source": resource_path("rust/src/main.rs"),
    }


def scan_project(path: str | Path) -> dict[str, object]:
    root = Path(path).expanduser().resolve(strict=True)
    if not root.is_dir():
        raise NotADirectoryError(str(root))
    binary = helper_path()
    if binary:
        try:
            result = subprocess.run(
                [str(binary), "scan", str(root)], capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=60, check=False,
            )
            if result.returncode == 0:
                return _parse_rust_output(result.stdout)
        except (OSError, subprocess.TimeoutExpired, ValueError):
            pass
    return _scan_python(root)


def _parse_rust_output(output: str) -> dict[str, object]:
    fields: dict[str, str] = {}
    extensions: list[tuple[str, int]] = []
    for line in output.splitlines():
        if line.startswith("extension|"):
            parts = line.split("|", 2)
            if len(parts) == 3:
                try:
                    extensions.append((parts[1], int(parts[2])))
                except ValueError:
                    continue
        elif "=" in line:
            key, value = line.split("=", 1)
            fields[key] = value
    return {
        "engine": "Rust",
        "files": int(fields.get("files", "0")),
        "directories": int(fields.get("directories", "0")),
        "bytes": int(fields.get("bytes", "0")),
        "extensions": extensions,
    }


def _scan_python(root: Path) -> dict[str, object]:
    started = time.monotonic()
    files = directories = total_bytes = 0
    extensions: Counter[str] = Counter()
    for current, names, filenames in os.walk(root, topdown=True, followlinks=False):
        names[:] = [name for name in names if name not in IGNORED_DIRS]
        directories += len(names)
        for filename in filenames:
            file_path = Path(current) / filename
            try:
                if file_path.is_symlink():
                    continue
                size = file_path.stat().st_size
            except OSError:
                continue
            files += 1
            total_bytes += size
            suffix = file_path.suffix.lower() or "(no extension)"
            extensions[suffix] += 1
    top_extensions = sorted(extensions.items(), key=lambda item: (-item[1], item[0]))[:12]
    return {
        "engine": "Python",
        "files": files,
        "directories": directories,
        "bytes": total_bytes,
        "extensions": top_extensions,
        "elapsed_ms": round((time.monotonic() - started) * 1000),
    }
