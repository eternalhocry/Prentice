"""Small local registry for folders the user chooses to track."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from prentice.core.projects import inspect_project
from prentice.platform.paths import data_dir


class ProjectRegistry:
    def __init__(self, file_path: Path | None = None) -> None:
        self.file_path = file_path or data_dir() / "projects.json"

    def _load(self) -> list[dict[str, object]]:
        try:
            value = json.loads(self.file_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return []
        except (json.JSONDecodeError, OSError) as exc:
            raise RuntimeError(f"Could not read Prentice project registry: {exc}") from exc
        if not isinstance(value, list):
            raise RuntimeError("Project registry has an unexpected format.")
        return [item for item in value if isinstance(item, dict)]

    def _save(self, projects: list[dict[str, object]]) -> None:
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(prefix="projects-", suffix=".tmp", dir=self.file_path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
                json.dump(projects, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
            os.replace(temp_name, self.file_path)
        finally:
            try:
                os.unlink(temp_name)
            except FileNotFoundError:
                pass

    def list(self) -> list[dict[str, object]]:
        return self._load()

    def add(self, path: str | Path) -> tuple[dict[str, object], bool]:
        info = inspect_project(path).to_dict()
        current = self._load()
        key = os.path.normcase(str(info["path"]))
        if any(os.path.normcase(str(item.get("path", ""))) == key for item in current):
            return info, False
        current.append(info)
        current.sort(key=lambda item: str(item.get("name", "")).casefold())
        self._save(current)
        return info, True

    def remove(self, path: str | Path) -> dict[str, object] | None:
        target = Path(path).expanduser().resolve(strict=False)
        key = os.path.normcase(str(target))
        current = self._load()
        kept = [item for item in current if os.path.normcase(str(item.get("path", ""))) != key]
        removed = next((item for item in current if os.path.normcase(str(item.get("path", ""))) == key), None)
        if removed is not None:
            self._save(kept)
        return removed
