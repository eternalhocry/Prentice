"""Developer entry point for source runs and the packaged desktop app."""
from __future__ import annotations

import os
import sys
import tempfile
import traceback
from pathlib import Path

# PyInstaller's windowed bootloader sets stdout/stderr to None. Some GUI dependencies
# write optional rendering warnings during import, so route those streams safely.
if getattr(sys, "frozen", False) and (sys.stdout is None or sys.stderr is None):
    _devnull = open(os.devnull, "w", encoding="utf-8", errors="replace")
    if sys.stdout is None:
        sys.stdout = _devnull
    if sys.stderr is None:
        sys.stderr = _devnull

if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))


def _show_startup_error(exc: BaseException) -> None:
    message = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    base = Path(os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()) / "Prentice" / "logs"
    try:
        base.mkdir(parents=True, exist_ok=True)
        log_path = base / "startup.log"
        log_path.write_text(message, encoding="utf-8")
    except OSError:
        log_path = None
    detail = f"Prentice başlatılamadı.\n\n{exc}"
    if log_path:
        detail += f"\n\nAyrıntı kaydı:\n{log_path}"
    try:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Prentice", detail, parent=root)
        root.destroy()
    except Exception:
        pass


try:
    from prentice.app import main
    raise SystemExit(main())
except SystemExit:
    raise
except Exception as exc:
    _show_startup_error(exc)
    raise SystemExit(1) from exc

