"""Dashboard, project, visual, diagnostics, and settings pages."""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
import threading
from collections import Counter
from pathlib import Path
from tkinter import filedialog
import tkinter as tk

import customtkinter as ctk

from prentice.core.projects import inspect_project
from prentice.core.rust_core import scan_project, status as rust_status
from prentice.i18n import LANGUAGE_NAMES
from prentice.platform.paths import config_dir, data_dir
from prentice.platform.resources import resource_path


LANGUAGE_COLORS = {
    "Python": "#24D3B1", "Node.js": "#48C8EB", "Rust": "#F4A261",
    "Go": "#69A8FF", "Java": "#C792EA", ".NET": "#F78C6C",
    "Unknown": "#6F818E",
}


class WorkspacePages:
    def _overview_stats(self):
        try:
            projects = self.registry.list()
        except RuntimeError:
            projects = []
        languages: Counter[str] = Counter()
        saved_changes = 0
        for project in projects:
            for language in project.get("languages", []):
                languages[str(language)] += 1
            changes = project.get("changed_files")
            if isinstance(changes, int) and changes > 0:
                saved_changes += changes
        return projects, languages, saved_changes

    def _overview_page(self) -> None:
        self.page_host.grid_columnconfigure(0, weight=1)
        self._heading(self.t("overview_title"), self.t("overview_sub"))
        projects, _languages, changes = self._overview_stats()
        rust = rust_status()
        if rust["ready"]:
            rust_value, rust_hint = self.t("rust_ready"), self.t("rust_binary_hint")
        elif rust["cargo"]:
            rust_value, rust_hint = self.t("rust_build_needed"), self.t("rust_cargo_hint")
        else:
            rust_value, rust_hint = self.t("rust_no_cargo"), self.t("rust_source_ready")
        metrics = ctk.CTkFrame(self.page_host, fg_color="transparent")
        metrics.grid(row=2, column=0, sticky="ew")
        for col in range(3):
            metrics.grid_columnconfigure(col, weight=1, uniform="overview_metrics")
        self._metric(metrics, 0, self.t("metric_projects"), str(len(projects)), self.t("metric_projects_hint"), "#24D3B1")
        self._metric(metrics, 1, self.t("metric_changes"), str(changes), self.t("metric_changes_hint"), "#48C8EB")
        self._metric(metrics, 2, self.t("metric_rust"), rust_value, rust_hint, "#F4A261")

        ctk.CTkLabel(self.page_host, text=self.t("quick_access"), font=self.font(14, "bold"), text_color="#E8F0F5", anchor="w").grid(row=3, column=0, sticky="ew", pady=(19, 7))
        actions = ctk.CTkFrame(self.page_host, fg_color="transparent")
        actions.grid(row=4, column=0, sticky="ew")
        actions.grid_columnconfigure(0, weight=1)
        items = (
            ("action_add_title", "action_add_desc", "action_add_button", self._add_project),
            ("action_projects_title", "action_projects_desc", "action_projects_button", lambda: self.show_page("projects")),
            ("action_visuals_title", "action_visuals_desc", "action_visuals_button", lambda: self.show_page("visuals")),
            ("action_toolbox_title", "action_toolbox_desc", "action_toolbox_button", lambda: self.show_page("toolbox")),
            ("action_terminal_title", "action_terminal_desc", "action_terminal_button", lambda: self.show_page("terminal")),
        )
        for row, (title, description, button_text, command) in enumerate(items):
            self._action_row(actions, row, self.t(title), self.t(description), self.t(button_text), command)
        self.page_host.grid_rowconfigure(5, weight=1)

    def _projects_page(self) -> None:
        self.page_host.grid_columnconfigure(0, weight=1)
        self.page_host.grid_rowconfigure(3, weight=1)
        self._heading(self.t("projects_title"), self.t("projects_sub"))
        toolbar = ctk.CTkFrame(self.page_host, fg_color="transparent")
        toolbar.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        toolbar.grid_columnconfigure(0, weight=1)
        self.search = ctk.CTkEntry(
            toolbar, placeholder_text=self.t("project_search"), height=36,
            corner_radius=7, font=self.font(10), fg_color="#121C24",
            border_color="#263540", text_color="#E8F0F5",
        )
        self.search.grid(row=0, column=0, sticky="ew", padx=(0, 7))
        self.search.bind("<KeyRelease>", lambda _event: self._refresh_project_rows())
        self._button(toolbar, self.t("button_add_folder"), self._add_project, primary=True, width=100).grid(row=0, column=1, padx=3)
        self._button(toolbar, self.t("button_refresh"), self._refresh_project_rows, width=76).grid(row=0, column=2, padx=3)
        self._button(toolbar, self.t("button_open_folder"), self._open_project, width=96).grid(row=0, column=3, padx=3)
        self._button(toolbar, self.t("button_remove"), self._remove_project, width=98).grid(row=0, column=4, padx=(3, 0))

        table = self._panel(self.page_host)
        table.grid(row=3, column=0, sticky="nsew")
        table.grid_columnconfigure(0, weight=1)
        header = ctk.CTkFrame(table, fg_color="#17232D", corner_radius=0, height=37)
        header.grid(row=0, column=0, sticky="ew", padx=1, pady=(1, 0))
        weights = (2, 2, 1, 1, 4)
        keys = ("column_project", "column_languages", "column_branch", "column_changes", "column_path")
        for col, (key, weight) in enumerate(zip(keys, weights)):
            header.grid_columnconfigure(col, weight=weight, uniform="project_header")
            ctk.CTkLabel(header, text=self.t(key), font=self.font(8, "bold"), text_color="#93A4B0", anchor="w").grid(row=0, column=col, sticky="ew", padx=(12 if col == 0 else 6, 5), pady=9)
        self.project_list = ctk.CTkScrollableFrame(table, fg_color="transparent", corner_radius=0, scrollbar_button_color="#17232D", scrollbar_button_hover_color="#6F818E")
        self.project_list.grid(row=1, column=0, sticky="nsew", padx=1, pady=1)
        self.project_list.grid_columnconfigure(0, weight=1)
        table.grid_rowconfigure(1, weight=1)
        self._refresh_project_rows()

    def _refresh_project_rows(self) -> None:
        if not hasattr(self, "project_list") or not self.project_list.winfo_exists():
            return
        for child in self.project_list.winfo_children():
            child.destroy()
        try:
            projects = self.registry.list()
        except RuntimeError as exc:
            self._notice(self.t("project_add_error"), str(exc))
            return
        query = self.search.get().strip().casefold() if hasattr(self, "search") else ""
        shown = 0
        for stored in projects:
            path = str(stored.get("path", ""))
            if query and query not in str(stored.get("name", "")).casefold() and query not in path.casefold():
                continue
            shown += 1
            try:
                info = inspect_project(path).to_dict()
                values = (
                    info["name"], ", ".join(info["languages"]),
                    info["git_branch"] or "—",
                    str(info["changed_files"] if info["changed_files"] is not None else "—"),
                    _compact_path(info["path"]),
                )
                full_path = str(info["path"])
            except (OSError, RuntimeError, ValueError):
                values = (str(stored.get("name", self.t("project_missing"))), ", ".join(stored.get("languages", [])), self.t("project_missing"), "—", _compact_path(path))
                full_path = path
            row = ctk.CTkFrame(self.project_list, fg_color="#1A2B35" if path == self.selected_project_path else "transparent", corner_radius=6, height=44)
            row.grid(row=shown - 1, column=0, sticky="ew", padx=5, pady=2)
            row.grid_propagate(False)
            for col, weight in enumerate((2, 2, 1, 1, 4)):
                row.grid_columnconfigure(col, weight=weight, uniform="project_columns")
            for col, value in enumerate(values):
                label = ctk.CTkLabel(row, text=value, font=self.font(9, "bold" if col == 0 else "normal"), text_color="#24D3B1" if col == 0 and path == self.selected_project_path else ("#E8F0F5" if col < 4 else "#93A4B0"), anchor="w")
                label.grid(row=0, column=col, sticky="ew", padx=(10 if col == 0 else 5, 5), pady=12)
                if col == 4:
                    label.bind("<Enter>", lambda _event, p=full_path: self._set_status(p))
                    label.bind("<Leave>", lambda _event: self._set_status(self.t("status_ready")))
                label.bind("<Button-1>", lambda _event, p=path: self._select_project(p))
                label.bind("<Double-Button-1>", lambda _event, p=path: self._show_project_details(p))
            row.bind("<Button-1>", lambda _event, p=path: self._select_project(p))
            row.bind("<Double-Button-1>", lambda _event, p=path: self._show_project_details(p))
        if shown == 0:
            ctk.CTkLabel(self.project_list, text=self.t("projects_no_match" if query else "projects_empty"), font=self.font(10), text_color="#93A4B0").grid(row=0, column=0, sticky="ew", padx=16, pady=27)
        self._set_status(self.t("projects_count", count=shown))

    def _select_project(self, path: str) -> None:
        self.selected_project_path = path
        self._refresh_project_rows()
        self._set_status(self.t("project_selected", name=Path(path).name))

    def _selected_project(self):
        if not self.selected_project_path:
            return None
        return next((item for item in self.registry.list() if os.path.normcase(str(item.get("path", ""))) == os.path.normcase(self.selected_project_path)), None)

    def _add_project(self) -> None:
        path = filedialog.askdirectory(parent=self, title=self.t("project_add_title"), mustexist=True)
        if not path:
            return
        try:
            info, added = self.registry.add(path)
        except (OSError, RuntimeError, ValueError) as exc:
            self._notice(self.t("project_add_error"), str(exc))
            return
        self.selected_project_path = str(info["path"])
        if self.current_page != "projects":
            self.show_page("projects")
        else:
            self._refresh_project_rows()
        self._set_status(self.t("project_added" if added else "project_exists", name=str(info["name"])))

    def _remove_project(self) -> None:
        stored = self._selected_project()
        if stored is None:
            self._notice("Prentice", self.t("project_select_first"))
            return
        name = str(stored.get("name", ""))
        self._confirm(self.t("project_remove_title"), self.t("project_remove_confirm", name=name), lambda: self._remove_selected(str(stored.get("path", ""))), self.t("button_remove"))

    def _remove_selected(self, path: str) -> None:
        self.registry.remove(path)
        self.selected_project_path = None
        self._refresh_project_rows()
        self._set_status(self.t("project_removed"))

    def _open_project(self) -> None:
        stored = self._selected_project()
        if stored is None:
            self._notice("Prentice", self.t("project_select_first"))
            return
        folder = Path(str(stored.get("path", "")))
        if not folder.is_dir():
            self._notice(self.t("project_missing"), str(folder))
            return
        try:
            if sys.platform == "win32":
                os.startfile(folder)  # type: ignore[attr-defined]
            else:
                subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(folder)])
        except OSError as exc:
            self._notice(self.t("project_open_error"), str(exc))

    def _show_project_details(self, path: str) -> None:
        try:
            info = inspect_project(path).to_dict()
        except (OSError, RuntimeError, ValueError) as exc:
            self._notice(self.t("project_details"), str(exc))
            return
        details = (
            f"{self.t('project_detail_name')}: {info['name']}\n\n"
            f"{self.t('project_detail_path')}: {info['path']}\n\n"
            f"{self.t('project_detail_languages')}: {', '.join(info['languages'])}\n\n"
            f"{self.t('project_detail_branch')}: {info['git_branch'] or self.t('not_git_repo')}\n\n"
            f"{self.t('project_detail_changes')}: {info['changed_files'] if info['changed_files'] is not None else self.t('no_git_info')}"
        )
        self._notice(self.t("project_details"), details)

    def _visuals_page(self) -> None:
        self.page_host.grid_columnconfigure(0, weight=1)
        self.page_host.grid_rowconfigure(3, weight=1)
        self._heading(self.t("visuals_title"), self.t("visuals_sub"))
        projects, languages, saved_changes = self._overview_stats()
        charts = ctk.CTkFrame(self.page_host, fg_color="transparent")
        charts.grid(row=2, column=0, sticky="ew")
        for col in range(2):
            charts.grid_columnconfigure(col, weight=1, uniform="visual_cards")
        tech = self._panel(charts)
        tech.grid(row=0, column=0, sticky="nsew", padx=(0, 5))
        ctk.CTkLabel(tech, text=self.t("visual_languages"), font=self.font(13, "bold"), text_color="#E8F0F5", anchor="w").pack(fill="x", padx=14, pady=(13, 1))
        ctk.CTkLabel(tech, text=self.t("visual_projects"), font=self.font(9), text_color="#93A4B0", anchor="w").pack(fill="x", padx=14, pady=(0, 6))
        if languages:
            maximum = max(languages.values()) or 1
            for language, count in sorted(languages.items(), key=lambda pair: (-pair[1], pair[0]))[:7]:
                self._bar_row(tech, language, count / maximum, str(count), LANGUAGE_COLORS.get(language, "#48C8EB"))
        else:
            ctk.CTkLabel(tech, text=self.t("visual_no_projects"), font=self.font(10), text_color="#6F818E", anchor="w").pack(fill="x", padx=14, pady=(7, 14))

        git = self._panel(charts)
        git.grid(row=0, column=1, sticky="nsew", padx=(5, 0))
        ctk.CTkLabel(git, text=self.t("visual_git"), font=self.font(13, "bold"), text_color="#E8F0F5", anchor="w").pack(fill="x", padx=14, pady=(13, 1))
        ctk.CTkLabel(git, text=self.t("metric_changes_hint"), font=self.font(9), text_color="#93A4B0", anchor="w").pack(fill="x", padx=14, pady=(0, 6))
        git_projects = [project for project in projects if project.get("is_git_repository")]
        changed_repos = sum(1 for project in git_projects if isinstance(project.get("changed_files"), int) and project.get("changed_files", 0) > 0)
        clean_repos = max(0, len(git_projects) - changed_repos)
        self._bar_row(git, self.t("visual_git_repos"), len(git_projects) / max(1, len(projects)), str(len(git_projects)), "#48C8EB")
        self._bar_row(git, self.t("visual_git_changes"), changed_repos / max(1, len(git_projects)), str(saved_changes), "#F4A261")
        ctk.CTkLabel(git, text=f"{clean_repos}  ·  {self.t('status_ready')}", font=self.font(9), text_color="#24D3B1", anchor="w").pack(fill="x", padx=14, pady=(2, 12))

        scan = self._panel(self.page_host)
        scan.grid(row=3, column=0, sticky="nsew", pady=(11, 0))
        scan.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(scan, text=self.t("visual_scan_title"), font=self.font(13, "bold"), text_color="#E8F0F5", anchor="w").grid(row=0, column=0, sticky="ew", padx=14, pady=(12, 1))
        ctk.CTkLabel(scan, text=self.t("visual_scan_desc"), font=self.font(9), text_color="#93A4B0", anchor="w", wraplength=780).grid(row=1, column=0, sticky="ew", padx=14, pady=(0, 8))
        selector = ctk.CTkFrame(scan, fg_color="transparent")
        selector.grid(row=2, column=0, sticky="ew", padx=13, pady=(0, 6))
        selector.grid_columnconfigure(0, weight=1)
        self._scan_project_map = {}
        options = []
        for project in projects:
            path = str(project.get("path", ""))
            display = f"{project.get('name', Path(path).name)}  ·  {_compact_path(path, 38)}"
            self._scan_project_map[display] = path
            options.append(display)
        if options:
            self.scan_project_combo = ctk.CTkComboBox(selector, values=options, height=34, corner_radius=7, font=self.font(10), fg_color="#17232D", border_color="#263540", button_color="#17232D", dropdown_fg_color="#121C24", text_color="#E8F0F5")
            self.scan_project_combo.grid(row=0, column=0, sticky="ew", padx=(0, 8))
            self.scan_project_combo.set(next((label for label, path in self._scan_project_map.items() if path == self.selected_project_path), options[0]))
            self._scan_button = self._button(selector, self.t("visual_scan_button"), self._start_project_scan, primary=True, width=132)
            self._scan_button.grid(row=0, column=1)
        else:
            ctk.CTkLabel(selector, text=self.t("visual_no_projects"), font=self.font(10), text_color="#6F818E", anchor="w").grid(row=0, column=0, sticky="ew")
        self._scan_result_frame = ctk.CTkFrame(scan, fg_color="transparent")
        self._scan_result_frame.grid(row=3, column=0, sticky="nsew", padx=13, pady=(0, 10))
        if self.scan_active:
            self._render_scan_busy()
        elif self.scan_result:
            self._render_scan_result(self.scan_result)
        else:
            ctk.CTkLabel(self._scan_result_frame, text=self.t("visual_scan_empty"), font=self.font(9), text_color="#6F818E", anchor="w").pack(fill="x", pady=4)

    def _bar_row(self, parent, label: str, fraction: float, detail: str, color: str) -> None:
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=4)
        row.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(row, text=label, font=self.font(9), text_color="#E8F0F5", anchor="w", width=94).grid(row=0, column=0, sticky="w", padx=(0, 8))
        bar = ctk.CTkProgressBar(row, height=7, corner_radius=4, fg_color="#1A2A34", progress_color=color)
        bar.grid(row=0, column=1, sticky="ew", pady=2)
        bar.set(max(0.025, min(1.0, fraction)) if fraction > 0 else 0)
        ctk.CTkLabel(row, text=detail, font=self.font(8, "bold"), text_color="#93A4B0", anchor="e", width=48).grid(row=0, column=2, sticky="e", padx=(7, 0))

    def _start_project_scan(self) -> None:
        if self.scan_active:
            return
        display = self.scan_project_combo.get() if hasattr(self, "scan_project_combo") else ""
        path = self._scan_project_map.get(display)
        if not path:
            return
        self.scan_active, self.scan_path, self.scan_result = True, path, None
        if self._scan_button and self._scan_button.winfo_exists():
            self._scan_button.configure(state="disabled")
        self._render_scan_busy()
        self._set_status(self.t("visual_scan_busy"))

        def work() -> None:
            try:
                self.scan_queue.put((path, scan_project(path), None))
            except Exception as exc:
                self.scan_queue.put((path, None, str(exc)))

        threading.Thread(target=work, name="PrenticeProjectScan", daemon=True).start()

    def _render_scan_busy(self) -> None:
        if not self._scan_result_frame or not self._scan_result_frame.winfo_exists():
            return
        for child in self._scan_result_frame.winfo_children():
            child.destroy()
        ctk.CTkLabel(self._scan_result_frame, text=self.t("visual_scan_busy"), font=self.font(10), text_color="#48C8EB", anchor="w").pack(fill="x", pady=5)

    def _render_scan_result(self, result: dict[str, object]) -> None:
        if not self._scan_result_frame or not self._scan_result_frame.winfo_exists():
            return
        for child in self._scan_result_frame.winfo_children():
            child.destroy()
        summary = ctk.CTkFrame(self._scan_result_frame, fg_color="transparent")
        summary.pack(fill="x", pady=(2, 6))
        for col in range(4):
            summary.grid_columnconfigure(col, weight=1, uniform="scan_stats")
        items = (
            (self.t("visual_scan_files"), str(result.get("files", 0))),
            (self.t("visual_scan_dirs"), str(result.get("directories", 0))),
            (self.t("visual_scan_size"), _format_bytes(int(result.get("bytes", 0)))),
            (self.t("visual_scan_engine"), str(result.get("engine", "Python"))),
        )
        for col, (title, value) in enumerate(items):
            card = self._panel(summary, corner=6)
            card.grid(row=0, column=col, sticky="ew", padx=(0 if col == 0 else 3, 0 if col == 3 else 3))
            ctk.CTkLabel(card, text=title.upper(), font=self.font(7, "bold"), text_color="#93A4B0", anchor="w").pack(fill="x", padx=8, pady=(6, 1))
            ctk.CTkLabel(card, text=value, font=self.font(11, "bold"), text_color="#E8F0F5", anchor="w").pack(fill="x", padx=8, pady=(0, 6))
        ctk.CTkLabel(self._scan_result_frame, text=self.t("visual_scan_types"), font=self.font(9, "bold"), text_color="#93A4B0", anchor="w").pack(fill="x", pady=(1, 2))
        extensions = list(result.get("extensions", []))
        maximum = max((int(count) for _extension, count in extensions), default=1)
        for extension, count in extensions[:6]:
            self._bar_row(self._scan_result_frame, str(extension), int(count) / maximum, str(count), "#48C8EB")
        if not extensions:
            ctk.CTkLabel(self._scan_result_frame, text="—", font=self.font(9), text_color="#6F818E", anchor="w").pack(fill="x")

    def _diagnostics_page(self) -> None:
        self.page_host.grid_columnconfigure(0, weight=1)
        self.page_host.grid_rowconfigure(4, weight=1)
        self._heading(self.t("diagnostics_title"), self.t("diagnostics_sub"))
        panel = self._panel(self.page_host)
        panel.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        panel.grid_columnconfigure(1, weight=1)
        info = (
            ("label_os", f"{platform.system()} {platform.release()}  ·  {platform.machine()}"),
            ("label_python", f"{platform.python_version()}  ·  {sys.executable}"),
            ("label_prentice_data", str(data_dir())),
            ("label_prentice_settings", str(config_dir())),
        )
        for row, (key, value) in enumerate(info):
            ctk.CTkLabel(panel, text=self.t(key), font=self.font(8, "bold"), text_color="#93A4B0", anchor="nw").grid(row=row, column=0, sticky="nw", padx=(14, 18), pady=(12 if row == 0 else 6, 4 if row < len(info)-1 else 12))
            ctk.CTkLabel(panel, text=value, font=self.font(9), text_color="#E8F0F5", anchor="nw", justify="left", wraplength=800).grid(row=row, column=1, sticky="ew", padx=(0, 14), pady=(12 if row == 0 else 6, 4 if row < len(info)-1 else 12))
        ctk.CTkLabel(self.page_host, text=self.t("tools_title"), font=self.font(13, "bold"), text_color="#E8F0F5", anchor="w").grid(row=3, column=0, sticky="ew", pady=(0, 6))
        tools_panel = self._panel(self.page_host)
        tools_panel.grid(row=4, column=0, sticky="new")
        tools_panel.grid_columnconfigure(1, weight=1)
        for row, (name, command) in enumerate((("Python", "python"), ("Git", "git"), ("Node.js", "node"), ("Cargo", "cargo"), ("Rust", "rustc"), ("Go", "go"), ("Java", "java"))):
            found = shutil.which(command)
            ctk.CTkLabel(tools_panel, text=name, font=self.font(10, "bold"), text_color="#E8F0F5", anchor="w").grid(row=row, column=0, sticky="ew", padx=14, pady=7)
            ctk.CTkLabel(tools_panel, text=found or self.t("tools_not_path"), font=self.font(8), text_color="#93A4B0" if found else "#6F818E", anchor="w").grid(row=row, column=1, sticky="ew", padx=8, pady=7)
            ctk.CTkLabel(tools_panel, text=self.t("tools_found" if found else "tools_missing"), font=self.font(7, "bold"), text_color="#24D3B1" if found else "#6F818E", anchor="e", width=65).grid(row=row, column=2, sticky="e", padx=14, pady=7)
        self.page_host.grid_rowconfigure(5, weight=1)

    def _settings_page(self) -> None:
        self.page_host.grid_columnconfigure(0, weight=1)
        self._heading(self.t("settings_title"), self.t("settings_sub"))
        language_panel = self._panel(self.page_host)
        language_panel.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        language_panel.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(language_panel, text=self.t("settings_language"), font=self.font(12, "bold"), text_color="#E8F0F5", anchor="w").grid(row=0, column=0, sticky="ew", padx=15, pady=(11, 1))
        ctk.CTkLabel(language_panel, text=self.t("settings_language_hint"), font=self.font(9), text_color="#93A4B0", anchor="w").grid(row=1, column=0, sticky="ew", padx=15, pady=(0, 11))
        selected = LANGUAGE_NAMES.get(self.language, "Türkçe")
        ctk.CTkOptionMenu(language_panel, values=list(LANGUAGE_NAMES.values()), variable=tk.StringVar(value=selected), command=self._change_language, width=145, height=33, corner_radius=7, font=self.font(10, "bold"), fg_color="#17232D", button_color="#17232D", button_hover_color="#1A2B35", dropdown_fg_color="#121C24", text_color="#E8F0F5").grid(row=0, column=1, rowspan=2, padx=15, pady=10)

        appearance = self._panel(self.page_host)
        appearance.grid(row=3, column=0, sticky="ew", pady=4)
        ctk.CTkLabel(appearance, text=self.t("settings_appearance"), font=self.font(12, "bold"), text_color="#E8F0F5", anchor="w").pack(fill="x", padx=15, pady=(10, 1))
        ctk.CTkLabel(appearance, text=self.t("settings_dark"), font=self.font(9), text_color="#93A4B0", anchor="w").pack(fill="x", padx=15, pady=(0, 10))
        local = self._panel(self.page_host)
        local.grid(row=4, column=0, sticky="ew", pady=4)
        ctk.CTkLabel(local, text=self.t("settings_local"), font=self.font(12, "bold"), text_color="#E8F0F5", anchor="w").pack(fill="x", padx=15, pady=(10, 1))
        ctk.CTkLabel(local, text=self.t("settings_local_hint"), font=self.font(9), text_color="#93A4B0", anchor="w").pack(fill="x", padx=15, pady=(0, 10))
        rust_panel = self._panel(self.page_host)
        rust_panel.grid(row=5, column=0, sticky="ew", pady=4)
        rust_panel.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(rust_panel, text=self.t("rust_status"), font=self.font(8, "bold"), text_color="#F4A261", anchor="w").grid(row=0, column=0, sticky="ew", padx=15, pady=(10, 0))
        status = rust_status()
        hint = self.t("rust_binary_hint") if status["ready"] else (self.t("rust_cargo_hint") if status["cargo"] else self.t("rust_cargo_missing"))
        ctk.CTkLabel(rust_panel, text=hint, font=self.font(9), text_color="#93A4B0", anchor="w", wraplength=780).grid(row=1, column=0, sticky="ew", padx=15, pady=(2, 10))
        self._button(rust_panel, self.t("rust_build_button"), self._build_rust_helper, primary=bool(status["cargo"]), width=160, state="normal" if status["cargo"] else "disabled").grid(row=0, column=1, rowspan=2, padx=14, pady=10)
        self.page_host.grid_rowconfigure(6, weight=1)


def _compact_path(path: str, max_length: int = 46) -> str:
    if len(path) <= max_length:
        return path
    head = max(12, max_length // 2 - 2)
    tail = max_length - head - 3
    return f"{path[:head]}…{path[-tail:]}"


def _format_bytes(value: int) -> str:
    amount = float(max(0, value))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if amount < 1024 or unit == "TB":
            return f"{amount:.0f} {unit}" if unit == "B" else f"{amount:.1f} {unit}"
        amount /= 1024
    return f"{amount:.1f} TB"
