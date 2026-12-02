"""Persist small per-user preferences independently from project data."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from prentice.platform.paths import config_dir

SUPPORTED_LANGUAGES = {"tr", "en", "de", "ru"}


def settings_path() -> Path:
    return config_dir() / "settings.json"


def load_language() -> str:
    try:
        value = json.loads(settings_path().read_text(encoding="utf-8"))
    except (FileNotFoundError, OSError, json.JSONDecodeError):
        return "tr"
    language = value.get("language", "tr") if isinstance(value, dict) else "tr"
    return language if language in SUPPORTED_LANGUAGES else "tr"


def save_language(language: str) -> None:
    if language not in SUPPORTED_LANGUAGES:
        raise ValueError(f"Unsupported language: {language}")
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        current = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(current, dict):
            current = {}
    except (FileNotFoundError, OSError, json.JSONDecodeError):
        current = {}
    current["language"] = language
    fd, temporary = tempfile.mkstemp(prefix="settings-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(current, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temporary, path)
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
