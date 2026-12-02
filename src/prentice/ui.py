"""Prentice cross-platform developer workbench UI."""
from __future__ import annotations

import ctypes
import platform
import queue
import shutil
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk
from customtkinter.windows.widgets.core_rendering import DrawEngine
from PIL import Image

from prentice import __version__
from prentice.core.preferences import load_language, save_language
from prentice.core.registry import ProjectRegistry
from prentice.core.rust_core import status as rust_status
from prentice.i18n import LANGUAGE_NAMES, tr
from prentice.platform.paths import config_dir, data_dir
from prentice.platform.resources import resource_path
from prentice.ui_tools import DeveloperTools
from prentice.ui_pages import WorkspacePages
from prentice.ui_terminal import TerminalPage

# Keep rounded canvas elements crisp if Windows blocks private font registration.
DrawEngine.preferred_drawing_method = "polygon_shapes"

C = {
    "bg": "#0B1117", "sidebar": "#0E171F", "surface": "#121C24",
    "surface_2": "#17232D", "surface_hover": "#1A2B35", "border": "#263540",
    "text": "#E8F0F5", "muted": "#93A4B0", "dim": "#6F818E",
    "mint": "#24D3B1", "mint_hover": "#42E2C2", "cyan": "#48C8EB",
    "blue": "#69A8FF", "orange": "#F4A261", "red": "#FF7A86",
    "success_bg": "#12372F", "track": "#1A2A34",
}


class PrenticeWindow(TerminalPage, DeveloperTools, WorkspacePages, ctk.CTk):
    """Local-first workspace with project views, terminal, visuals, and settings."""

    def __init__(self) -> None:
        super().__init__()
        self.registry = ProjectRegistry()
        self.language = load_language()
        self.current_page = "overview"
        self.selected_project_path: str | None = None
        self.font_family = _load_brand_font()
        self.terminal_cwd = self._default_terminal_cwd()
        self.terminal_log = self.t("terminal_empty") + "\n"
        self.terminal_history: list[str] = []
        self.terminal_history_index = 0
        self.terminal_process: subprocess.Popen[str] | None = None
        self.terminal_running = False
        self.terminal_queue: queue.Queue[tuple[str, object]] = queue.Queue()
        self.scan_queue: queue.Queue[tuple[str, dict[str, object] | None, str | None]] = queue.Queue()
        self.toolbox_queue: queue.Queue[tuple[int, object, str | None]] = queue.Queue()
        self.toolbox_search_generation = 0
        self.scan_active = False
        self.scan_result: dict[str, object] | None = None
        self.scan_path: str | None = None
        self._terminal_output_widget = None
        self._terminal_entry = None
        self._scan_button = None
        self._scan_result_frame = None
        self._scan_project_map: dict[str, str] = {}

        self.title("Prentice")
        screen_width, screen_height = self.winfo_screenwidth(), self.winfo_screenheight()
        width = min(1440, max(820, screen_width - 80))
        height = min(900, max(620, screen_height - 100))
        self.minsize(min(1100, width), min(700, height))
        self.geometry(f"{width}x{height}+{max(0, (screen_width-width)//2)}+{max(0, (screen_height-height)//2)}")
        self.configure(fg_color=C["bg"])
        self._set_window_icon()
        self._build_shell()
        self.show_page(self.current_page)
        self.after(100, self._poll_background_work)

    def t(self, key: str, **values: object) -> str:
        return tr(self.language, key, **values)

    def font(self, size: int = 13, weight: str = "normal") -> ctk.CTkFont:
        return ctk.CTkFont(family=self.font_family, size=size, weight=weight)

    def mono_font(self, size: int = 11) -> ctk.CTkFont:
        family = "Cascadia Mono" if sys.platform == "win32" else ("Menlo" if sys.platform == "darwin" else "DejaVu Sans Mono")
        return ctk.CTkFont(family=family, size=size)

    def _default_terminal_cwd(self) -> str:
        try:
            for project in self.registry.list():
                folder = Path(str(project.get("path", "")))
                if folder.is_dir():
                    return str(folder)
        except RuntimeError:
            pass
        return str(Path.home())

    def _set_window_icon(self) -> None:
        icon = resource_path("Medias/Prentice.ico")
        if icon.is_file():
            try:
                self.iconbitmap(str(icon))
                return
            except tk.TclError:
                pass
        logo = resource_path("Medias/PrenticeLogoG.png")
        if logo.is_file():
            try:
                self._icon_image = tk.PhotoImage(file=str(logo))
                self.iconphoto(True, self._icon_image)
            except tk.TclError:
                pass

    def _build_shell(self) -> None:
        for child in self.winfo_children():
            child.destroy()
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        sidebar = ctk.CTkFrame(self, width=244, corner_radius=0, fg_color=C["sidebar"])
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)
        sidebar.grid_columnconfigure(0, weight=1)
        sidebar.grid_rowconfigure(4, weight=1)

        # The supplied horizontal lockup already contains the P and wordmark.
        brand = ctk.CTkFrame(sidebar, fg_color="transparent")
        brand.grid(row=0, column=0, sticky="ew", padx=17, pady=(23, 30))
        logo_path = resource_path("Medias/PrenticeLogoGFULL.png")
        if logo_path.is_file():
            source = Image.open(logo_path).convert("RGBA")
            self.brand_logo = ctk.CTkImage(light_image=source, dark_image=source, size=(205, 77))
            ctk.CTkLabel(brand, text="", image=self.brand_logo).pack(anchor="w")

        ctk.CTkLabel(sidebar, text=self.t("nav_group"), font=self.font(9, "bold"), text_color=C["dim"], anchor="w").grid(row=1, column=0, sticky="ew", padx=23, pady=(0, 8))
        nav = ctk.CTkFrame(sidebar, fg_color="transparent")
        nav.grid(row=2, column=0, sticky="ew", padx=10)
        nav.grid_columnconfigure(0, weight=1)
        nav_items = (
            ("overview", "nav_overview"), ("projects", "nav_projects"),
            ("visuals", "nav_visuals"), ("toolbox", "nav_toolbox"),
            ("terminal", "nav_terminal"),
            ("diagnostics", "nav_diagnostics"), ("settings", "nav_settings"),
        )
        self.nav_buttons: dict[str, ctk.CTkButton] = {}
        for row, (page, key) in enumerate(nav_items):
            button = ctk.CTkButton(
                nav, text=self.t(key), anchor="w", height=41, corner_radius=7,
                font=self.font(12, "bold"), text_color=C["muted"],
                fg_color="transparent", hover_color=C["surface_hover"],
                command=lambda page=page: self.show_page(page),
            )
            button.grid(row=row, column=0, sticky="ew", pady=2)
            self.nav_buttons[page] = button
        ctk.CTkFrame(sidebar, height=1, fg_color=C["border"]).grid(row=3, column=0, sticky="ew", padx=20, pady=(15, 0))
        footer = ctk.CTkFrame(sidebar, fg_color="transparent")
        footer.grid(row=5, column=0, sticky="ew", padx=21, pady=(0, 19))
        ctk.CTkLabel(footer, text=f"Prentice  ·  v{__version__}", font=self.font(10), text_color=C["muted"], anchor="w").pack(fill="x")
        ctk.CTkLabel(footer, text=self.t("footer_local"), font=self.font(9), text_color=C["dim"], anchor="w").pack(fill="x", pady=(3, 0))

        content = ctk.CTkFrame(self, corner_radius=0, fg_color=C["bg"])
        content.grid(row=0, column=1, sticky="nsew")
        content.grid_columnconfigure(0, weight=1)
        content.grid_rowconfigure(1, weight=1)
        topbar = ctk.CTkFrame(content, height=56, fg_color=C["bg"], corner_radius=0)
        topbar.grid(row=0, column=0, sticky="ew", padx=31)
        topbar.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(topbar, text=self.t("top_context"), font=self.font(9, "bold"), text_color=C["muted"], anchor="w").grid(row=0, column=0, sticky="w", pady=17)
        ready = ctk.CTkFrame(topbar, fg_color=C["success_bg"], corner_radius=14)
        ready.grid(row=0, column=1, sticky="e", pady=11)
        ctk.CTkLabel(ready, text=f"●  {self.t('ready')}", font=self.font(9, "bold"), text_color=C["mint"], padx=11, pady=6).pack()

        self.page_host = ctk.CTkFrame(content, fg_color="transparent", corner_radius=0)
        self.page_host.grid(row=1, column=0, sticky="nsew", padx=31, pady=(4, 0))
        self.page_host.grid_columnconfigure(0, weight=1)
        self.page_host.grid_rowconfigure(0, weight=1)
        status = ctk.CTkFrame(content, height=33, fg_color=C["bg"], corner_radius=0)
        status.grid(row=2, column=0, sticky="ew", padx=31, pady=(0, 9))
        self.status_label = ctk.CTkLabel(status, text=self.t("status_ready"), font=self.font(9), text_color=C["dim"], anchor="w")
        self.status_label.pack(side="left")
        ctk.CTkLabel(status, text=f"{self.t('runtime_python')}  ·  {platform.system()}", font=self.font(9), text_color=C["dim"], anchor="e").pack(side="right")

    def show_page(self, page: str) -> None:
        if page not in self.nav_buttons:
            page = "overview"
        self.current_page = page
        for key, button in self.nav_buttons.items():
            button.configure(fg_color=C["surface_hover"] if key == page else "transparent", text_color=C["mint"] if key == page else C["muted"])
        for child in self.page_host.winfo_children():
            child.destroy()
        self._terminal_output_widget = None
        self._terminal_entry = None
        self._scan_button = None
        self._scan_result_frame = None
        {
            "overview": self._overview_page,
            "projects": self._projects_page,
            "visuals": self._visuals_page,
            "toolbox": self._toolbox_page,
            "terminal": self._terminal_page,
            "diagnostics": self._diagnostics_page,
            "settings": self._settings_page,
        }[page]()

    def _heading(self, title: str, subtitle: str) -> None:
        ctk.CTkLabel(self.page_host, text=title, font=self.font(25, "bold"), text_color=C["text"], anchor="w").grid(row=0, column=0, sticky="ew", pady=(8, 3))
        ctk.CTkLabel(self.page_host, text=subtitle, font=self.font(11), text_color=C["muted"], anchor="w", wraplength=930).grid(row=1, column=0, sticky="ew", pady=(0, 17))

    def _button(self, parent, text: str, command, *, primary: bool = False, width: int = 115, state: str = "normal"):
        return ctk.CTkButton(
            parent, text=text, command=command, width=width, height=34, state=state,
            corner_radius=7, font=self.font(10, "bold"),
            fg_color=C["mint"] if primary else C["surface_2"],
            hover_color=C["mint_hover"] if primary else C["surface_hover"],
            text_color="#071711" if primary else C["text"],
            border_width=0 if primary else 1, border_color=C["border"],
        )

    def _panel(self, parent, *, corner: int = 9) -> ctk.CTkFrame:
        return ctk.CTkFrame(parent, fg_color=C["surface"], border_width=1, border_color=C["border"], corner_radius=corner)

    def _metric(self, parent, col: int, title: str, value: str, hint: str, accent: str) -> None:
        card = self._panel(parent, corner=9)
        card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 6, 0 if col == 2 else 6))
        card.grid_columnconfigure(0, weight=1)
        ctk.CTkFrame(card, height=3, fg_color=accent, corner_radius=2).grid(row=0, column=0, sticky="ew", padx=13, pady=(12, 10))
        ctk.CTkLabel(card, text=title.upper(), font=self.font(8, "bold"), text_color=C["muted"], anchor="w").grid(row=1, column=0, sticky="ew", padx=15)
        ctk.CTkLabel(card, text=value, font=self.font(21, "bold"), text_color=C["text"], anchor="w").grid(row=2, column=0, sticky="ew", padx=15, pady=(5, 1))
        ctk.CTkLabel(card, text=hint, font=self.font(9), text_color=C["dim"], anchor="w", wraplength=240).grid(row=3, column=0, sticky="ew", padx=15, pady=(0, 12))

    def _action_row(self, parent, row: int, title: str, description: str, button_text: str, command) -> None:
        panel = self._panel(parent)
        panel.grid(row=row, column=0, sticky="ew", pady=3)
        panel.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(panel, text=title, font=self.font(11, "bold"), text_color=C["text"], anchor="w").grid(row=0, column=0, sticky="ew", padx=14, pady=(8, 1))
        ctk.CTkLabel(panel, text=description, font=self.font(9), text_color=C["muted"], anchor="w", wraplength=720).grid(row=1, column=0, sticky="ew", padx=14, pady=(0, 8))
        self._button(panel, button_text, command, width=128).grid(row=0, column=1, rowspan=2, padx=11, pady=7)

    def _change_language(self, selected: str) -> None:
        language = next((code for code, name in LANGUAGE_NAMES.items() if name == selected), "tr")
        if language == self.language:
            return
        try:
            save_language(language)
        except OSError as exc:
            self._notice(self.t("settings_title"), str(exc))
            return
        self.language = language
        self._build_shell()
        self.show_page("settings")

    def _build_rust_helper(self) -> None:
        rust = rust_status()
        if not rust["cargo"]:
            self._notice(self.t("rust_status"), self.t("rust_cargo_missing"))
            return
        source = Path(str(rust["source"]))
        rust_root = source.parent.parent
        manifest = rust_root / "Cargo.toml"
        if not manifest.is_file():
            self._notice(self.t("rust_status"), self.t("rust_source_missing"))
            return
        target = data_dir() / "rust-build"
        command = f'cargo build --offline --release --manifest-path "{manifest}" --target-dir "{target}"'
        self.terminal_cwd = str(rust_root)
        self.show_page("terminal")
        self._terminal_entry.insert(0, command)
        self._run_terminal_command()

    def _set_status(self, text: str) -> None:
        if hasattr(self, "status_label") and self.status_label.winfo_exists():
            self.status_label.configure(text=text)

    def _notice(self, title: str, message: str) -> None:
        dialog = ctk.CTkToplevel(self)
        dialog.title(title)
        dialog.geometry("490x230")
        dialog.minsize(390, 180)
        dialog.configure(fg_color=C["bg"])
        dialog.transient(self)
        dialog.grab_set()
        dialog.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(dialog, text=title, font=self.font(15, "bold"), text_color=C["text"], anchor="w").grid(row=0, column=0, sticky="ew", padx=21, pady=(19, 7))
        ctk.CTkLabel(dialog, text=message, font=self.font(10), text_color=C["muted"], anchor="nw", justify="left", wraplength=445).grid(row=1, column=0, sticky="nsew", padx=21, pady=(0, 13))
        self._button(dialog, self.t("notice_ok"), dialog.destroy, primary=True, width=80).grid(row=2, column=0, sticky="e", padx=20, pady=(0, 14))
        dialog.after(20, dialog.focus_force)

    def _confirm(self, title: str, message: str, action, confirm_text: str) -> None:
        dialog = ctk.CTkToplevel(self)
        dialog.title(title)
        dialog.geometry("490x210")
        dialog.configure(fg_color=C["bg"])
        dialog.transient(self)
        dialog.grab_set()
        dialog.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(dialog, text=title, font=self.font(15, "bold"), text_color=C["text"], anchor="w").grid(row=0, column=0, sticky="ew", padx=21, pady=(19, 7))
        ctk.CTkLabel(dialog, text=message, font=self.font(10), text_color=C["muted"], anchor="nw", justify="left", wraplength=445).grid(row=1, column=0, sticky="nsew", padx=21, pady=(0, 12))
        actions = ctk.CTkFrame(dialog, fg_color="transparent")
        actions.grid(row=2, column=0, sticky="e", padx=19, pady=(0, 14))
        self._button(actions, self.t("notice_cancel"), dialog.destroy, width=88).pack(side="left", padx=(0, 7))
        self._button(actions, confirm_text, lambda: (dialog.destroy(), action()), primary=True, width=125).pack(side="left")
        dialog.after(20, dialog.focus_force)


def _load_brand_font() -> str:
    regular = resource_path("Medias/Fonts/Barlow-Regular.ttf")
    if sys.platform == "win32" and regular.is_file():
        try:
            ctypes.windll.gdi32.AddFontResourceExW(str(regular), 0x10, 0)
            for filename in ("Barlow-Bold.ttf", "Barlow-SemiBold.ttf", "Barlow-Medium.ttf"):
                path = resource_path(f"Medias/Fonts/{filename}")
                if path.is_file():
                    ctypes.windll.gdi32.AddFontResourceExW(str(path), 0x10, 0)
            return "Barlow"
        except (AttributeError, OSError):
            pass
    if sys.platform == "darwin":
        return "Helvetica Neue"
    if sys.platform.startswith("linux"):
        return "DejaVu Sans"
    return "Segoe UI"


def _set_dpi_awareness() -> None:
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except (AttributeError, OSError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            pass


def launch() -> int:
    _set_dpi_awareness()
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    PrenticeWindow().mainloop()
    return 0
