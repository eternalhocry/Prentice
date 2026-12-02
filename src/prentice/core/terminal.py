"""Cross-platform subprocess helpers for Prentice's local command terminal."""
from __future__ import annotations

import os
import signal
import subprocess
from pathlib import Path


def start_command(command: str, cwd: str | Path) -> subprocess.Popen[str]:
    """Start a user-entered command in the host OS shell, without blocking the UI."""
    working_directory = Path(cwd).expanduser().resolve(strict=True)
    if not working_directory.is_dir():
        raise NotADirectoryError(str(working_directory))
    if os.name == "nt":
        shell = os.environ.get("COMSPEC", "cmd.exe")
        args = [shell, "/d", "/s", "/c", command]
        flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
        return subprocess.Popen(
            args, cwd=working_directory, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
            bufsize=1, creationflags=flags,
        )
    shell = os.environ.get("SHELL", "/bin/sh")
    return subprocess.Popen(
        [shell, "-c", command], cwd=working_directory, stdin=subprocess.PIPE,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        encoding="utf-8", errors="replace", bufsize=1, start_new_session=True,
    )


def send_input(process: subprocess.Popen[str], text: str) -> None:
    if process.poll() is not None or process.stdin is None:
        raise BrokenPipeError("The command is no longer accepting input.")
    process.stdin.write(text + "\n")
    process.stdin.flush()


def stop_process_tree(process: subprocess.Popen[str]) -> None:
    """Stop a running command and its children where the host OS supports it."""
    if process.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            check=False, timeout=5,
        )
    else:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
