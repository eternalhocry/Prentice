"""Prentice command-line entry point."""
from __future__ import annotations

import argparse
import platform
import shutil
import sys
from pathlib import Path
from typing import Sequence

from prentice import __version__
from prentice.core.projects import inspect_project
from prentice.core.registry import ProjectRegistry
from prentice.platform.paths import config_dir, data_dir


def _print_project(info: dict[str, object]) -> None:
    print(f"{info.get('name')}  [{', '.join(info.get('languages', []))}]")
    print(f"  Path: {info.get('path')}")
    if info.get("is_git_repository"):
        print(f"  Git:  {info.get('git_branch') or 'branch unavailable'}; {info.get('changed_files')} changed file(s)")
    else:
        print("  Git:  not a repository (or Git is unavailable)")


def _doctor() -> int:
    print(f"Prentice {__version__} - workstation check")
    print(f"Operating system: {platform.system()} {platform.release()} ({platform.machine()})")
    print(f"Python: {platform.python_version()}")
    git = shutil.which("git")
    print(f"Git: {git or 'not found in PATH'}")
    print(f"Configuration directory: {config_dir()}")
    print(f"Data directory: {data_dir()}")
    if sys.version_info < (3, 11):
        print("Note: Prentice requires Python 3.11 or newer.")
        return 1
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="prentice", description="Prentice local developer workbench")
    parser.add_argument("--version", action="version", version=f"Prentice {__version__}")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("doctor", help="Show Python, Git, and platform information")
    projects = commands.add_parser("projects", help="Discover and manage tracked project folders")
    actions = projects.add_subparsers(dest="action", required=True)
    add = actions.add_parser("add", help="Add a folder to the local project list")
    add.add_argument("path", type=Path)
    actions.add_parser("list", help="List tracked projects")
    inspect = actions.add_parser("inspect", help="Inspect a project folder without changing it")
    inspect.add_argument("path", type=Path)
    remove = actions.add_parser("remove", help="Remove a folder from the local list (does not delete it)")
    remove.add_argument("path", type=Path)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    try:
        if args.command == "doctor":
            return _doctor()
        registry = ProjectRegistry()
        if args.action == "add":
            info, added = registry.add(args.path)
            _print_project(info)
            print("Added to Prentice." if added else "Already tracked.")
            return 0
        if args.action == "list":
            items = registry.list()
            if not items:
                print("No projects tracked yet. Use: prentice projects add <folder>")
                return 0
            for index, item in enumerate(items, start=1):
                print(f"{index:>2}. {item.get('name')} - {item.get('path')}")
                print(f"    {', '.join(item.get('languages', []))}; Git branch: {item.get('git_branch') or 'n/a'}")
            return 0
        if args.action == "inspect":
            _print_project(inspect_project(args.path).to_dict())
            return 0
        if args.action == "remove":
            removed = registry.remove(args.path)
            if removed is None:
                print("Project was not in the Prentice list.")
                return 1
            print(f"Removed {removed.get('name')} from the list. The project folder was not changed.")
            return 0
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"Prentice: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


