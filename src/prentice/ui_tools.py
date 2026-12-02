"""Multi-purpose local developer tools page."""
from __future__ import annotations

import os
import subprocess
import sys
import threading
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk

from prentice.core.devtools import (
    ProjectTask, generate_gitignore, search_project, suggest_project_tasks,
    validate_data,
)
from prentice.core.projects import inspect_project


class DeveloperTools:
    def _toolbox_page(self) -> None:
        self.page_host.grid_columnconfigure(0, weight=1)
        self.page_host.grid_rowconfigure(2, weight=1)
        self._heading(self.t("toolbox_title"), self.t("toolbox_sub"))
        self.toolbox_tabs = ctk.CTkTabview(
            self.page_host, corner_radius=9, border_width=1,
            border_color="#263540", fg_color="#121C24",
            segmented_button_fg_color="#17232D",
            segmented_button_selected_color="#24D3B1",
            segmented_button_selected_hover_color="#42E2C2",
            segmented_button_unselected_color="#17232D",
            segmented_button_unselected_hover_color="#1A2B35",
            text_color="#E8F0F5",
        )
        self.toolbox_tabs.grid(row=2, column=0, sticky="nsew")
        tab_labels = {
            "tasks": self.t("tool_tab_tasks"),
            "search": self.t("tool_tab_search"),
            "data": self.t("tool_tab_data"),
            "gitignore": self.t("tool_tab_gitignore"),
        }
        for label in tab_labels.values():
            self.toolbox_tabs.add(label)
        self._build_tasks_tab(self.toolbox_tabs.tab(tab_labels["tasks"]))
        self._build_search_tab(self.toolbox_tabs.tab(tab_labels["search"]))
        self._build_data_tab(self.toolbox_tabs.tab(tab_labels["data"]))
        self._build_gitignore_tab(self.toolbox_tabs.tab(tab_labels["gitignore"]))

    def _project_options(self) -> tuple[list[str], dict[str, str]]:
        try:
            projects = self.registry.list()
        except RuntimeError:
            projects = []
        options: list[str] = []
        paths: dict[str, str] = {}
        for item in projects:
            path = str(item.get("path", ""))
            if not Path(path).is_dir():
                continue
            name = str(item.get("name", Path(path).name))
            label = f"{name}  ·  {path}"
            options.append(label)
            paths[label] = path
        return options, paths

    def _selected_toolbox_path(self, combo, paths: dict[str, str]) -> str | None:
        return paths.get(combo.get()) if combo and combo.winfo_exists() else None

    def _build_tasks_tab(self, tab) -> None:
        tab.grid_columnconfigure(0, weight=1)
        tab.grid_rowconfigure(1, weight=1)
        tab.grid_rowconfigure(2, weight=0)
        options, self.task_project_paths = self._project_options()
        toolbar = ctk.CTkFrame(tab, fg_color="transparent")
        toolbar.grid(row=0, column=0, sticky="ew", padx=9, pady=(8, 5))
        toolbar.grid_columnconfigure(0, weight=1)
        self.task_project_combo = None
        if options:
            self.task_project_combo = ctk.CTkComboBox(
                toolbar, values=options, command=lambda _value: self._render_project_tasks(),
                height=34, corner_radius=7, font=self.font(9),
                fg_color="#17232D", border_color="#263540", button_color="#17232D",
                dropdown_fg_color="#121C24", text_color="#E8F0F5",
            )
            selected = next((label for label, path in self.task_project_paths.items() if path == self.selected_project_path), options[0])
            self.task_project_combo.set(selected)
            self.task_project_combo.grid(row=0, column=0, sticky="ew", padx=(0, 7))
        else:
            ctk.CTkLabel(toolbar, text=self.t("tool_no_projects"), font=self.font(9), text_color="#93A4B0", anchor="w").grid(row=0, column=0, sticky="ew")
        self._button(toolbar, self.t("button_add_folder"), self._add_project, width=115).grid(row=0, column=1)
        self.task_list = ctk.CTkScrollableFrame(
            tab, fg_color="transparent", corner_radius=0,
            scrollbar_button_color="#17232D", scrollbar_button_hover_color="#6F818E",
        )
        self.task_list.grid(row=1, column=0, sticky="nsew", padx=5, pady=(0, 5))
        self.task_list.grid_columnconfigure(0, weight=1)
        self._render_project_tasks()
        ctk.CTkLabel(tab, text=self.t("tool_tasks_notice"), font=self.font(7), text_color="#6F818E", anchor="w", wraplength=850).grid(row=2, column=0, sticky="ew", padx=12, pady=(0, 6))

    def _render_project_tasks(self) -> None:
        if not getattr(self, "task_list", None) or not self.task_list.winfo_exists():
            return
        for child in self.task_list.winfo_children():
            child.destroy()
        path = self._selected_toolbox_path(getattr(self, "task_project_combo", None), getattr(self, "task_project_paths", {}))
        if not path:
            ctk.CTkLabel(self.task_list, text=self.t("tool_no_projects"), font=self.font(10), text_color="#93A4B0", anchor="w").grid(row=0, column=0, sticky="ew", padx=13, pady=16)
            return
        try:
            tasks = suggest_project_tasks(path)
        except (OSError, ValueError, RuntimeError) as exc:
            self._notice(self.t("tool_tasks_title"), str(exc))
            return
        if not tasks:
            ctk.CTkLabel(self.task_list, text=self.t("tool_no_tasks"), font=self.font(10), text_color="#93A4B0", anchor="w").grid(row=0, column=0, sticky="ew", padx=13, pady=16)
            return
        for row, task in enumerate(tasks):
            self._task_card(self.task_list, row, path, task)

    def _task_card(self, parent, row: int, project_path: str, task: ProjectTask) -> None:
        task_keys = {
            "Run Python tests": "tool_task_python_tests",
            "Check Python dependencies": "tool_task_python_dependencies",
            "Compile Python source": "tool_task_python_compile",
            "Check Rust": "tool_task_rust_check",
            "Run Rust tests": "tool_task_rust_tests",
            "Check Rust formatting": "tool_task_rust_format",
            "Run Go tests": "tool_task_go_tests",
            "Vet Go code": "tool_task_go_vet",
            "Run Maven tests": "tool_task_maven_tests",
            "Run Gradle tests": "tool_task_gradle_tests",
            "Run .NET tests": "tool_task_dotnet_tests",
        }
        if task.group == "Node.js":
            task_name = self.t("tool_task_script", name=task.name.removeprefix("Run "))
            description = task.description
        elif task.group == "Make":
            task_name = self.t("tool_task_make", name=task.name.removeprefix("Make "))
            description = self.t("tool_task_desc")
        else:
            task_name = self.t(task_keys.get(task.name, "tool_task_desc"))
            description = self.t("tool_task_desc")
        card = self._panel(parent, corner=7)
        card.grid(row=row, column=0, sticky="ew", padx=4, pady=4)
        card.grid_columnconfigure(0, weight=1)
        heading = ctk.CTkFrame(card, fg_color="transparent")
        heading.grid(row=0, column=0, sticky="ew", padx=12, pady=(8, 1))
        heading.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(heading, text=task_name, font=self.font(10, "bold"), text_color="#E8F0F5", anchor="w").grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(heading, text=task.group.upper(), font=self.font(7, "bold"), text_color="#24D3B1", anchor="e").grid(row=0, column=1, sticky="e")
        ctk.CTkLabel(card, text=description, font=self.font(8), text_color="#93A4B0", anchor="w", wraplength=770).grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 2))
        ctk.CTkLabel(card, text=task.command, font=self.mono_font(8), text_color="#48C8EB", anchor="w", wraplength=770).grid(row=2, column=0, sticky="ew", padx=12, pady=(1, 7))
        self._button(card, self.t("tool_run_task"), lambda command=task.command, folder=project_path: self._run_project_task(folder, command), primary=True, width=95).grid(row=0, column=1, rowspan=3, padx=12, pady=9)

    def _run_project_task(self, path: str, command: str) -> None:
        self.terminal_cwd = path
        self.show_page("terminal")
        self._terminal_entry.insert(0, command)
        self._run_terminal_command()

    def _build_search_tab(self, tab) -> None:
        tab.grid_columnconfigure(0, weight=1)
        tab.grid_rowconfigure(3, weight=1)
        options, self.search_project_paths = self._project_options()
        selector = ctk.CTkFrame(tab, fg_color="transparent")
        selector.grid(row=0, column=0, sticky="ew", padx=9, pady=(8, 4))
        selector.grid_columnconfigure(0, weight=1)
        self.search_project_combo = None
        if options:
            self.search_project_combo = ctk.CTkComboBox(
                selector, values=options, height=34, corner_radius=7,
                font=self.font(9), fg_color="#17232D", border_color="#263540",
                button_color="#17232D", dropdown_fg_color="#121C24", text_color="#E8F0F5",
            )
            selected = next((label for label, path in self.search_project_paths.items() if path == self.selected_project_path), options[0])
            self.search_project_combo.set(selected)
            self.search_project_combo.grid(row=0, column=0, sticky="ew", padx=(0, 7))
        else:
            ctk.CTkLabel(selector, text=self.t("tool_no_projects"), font=self.font(9), text_color="#93A4B0", anchor="w").grid(row=0, column=0, sticky="ew")
        self._button(selector, self.t("button_add_folder"), self._add_project, width=115).grid(row=0, column=1)

        query_row = ctk.CTkFrame(tab, fg_color="transparent")
        query_row.grid(row=1, column=0, sticky="ew", padx=9, pady=4)
        query_row.grid_columnconfigure(0, weight=1)
        self.source_query_entry = ctk.CTkEntry(
            query_row, height=34, corner_radius=7,
            placeholder_text=self.t("tool_search_placeholder"), font=self.font(9),
            fg_color="#17232D", border_color="#263540", text_color="#E8F0F5",
        )
        self.source_query_entry.grid(row=0, column=0, sticky="ew", padx=(0, 7))
        self.source_file_pattern = ctk.CTkEntry(
            query_row, width=115, height=34, corner_radius=7,
            placeholder_text="*.py", font=self.mono_font(9),
            fg_color="#17232D", border_color="#263540", text_color="#E8F0F5",
        )
        self.source_file_pattern.grid(row=0, column=1, padx=(0, 7))
        self.source_file_pattern.insert(0, "*")
        self.source_search_button = self._button(query_row, self.t("tool_search_button"), self._start_source_search, primary=True, width=105)
        self.source_search_button.grid(row=0, column=2)
        self.source_query_entry.bind("<Return>", lambda _event: self._start_source_search())

        options_row = ctk.CTkFrame(tab, fg_color="transparent")
        options_row.grid(row=2, column=0, sticky="ew", padx=11, pady=(0, 5))
        self.source_regex_var = ctk.BooleanVar(value=False)
        self.source_case_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(options_row, text=self.t("tool_regex"), variable=self.source_regex_var, font=self.font(8), text_color="#93A4B0", fg_color="#24D3B1", hover_color="#42E2C2", border_color="#435461", checkbox_width=15, checkbox_height=15).pack(side="left", padx=(0, 16))
        ctk.CTkCheckBox(options_row, text=self.t("tool_case_sensitive"), variable=self.source_case_var, font=self.font(8), text_color="#93A4B0", fg_color="#24D3B1", hover_color="#42E2C2", border_color="#435461", checkbox_width=15, checkbox_height=15).pack(side="left")

        self.source_results = ctk.CTkScrollableFrame(
            tab, fg_color="#0B1117", corner_radius=7,
            scrollbar_button_color="#17232D", scrollbar_button_hover_color="#6F818E",
        )
        self.source_results.grid(row=3, column=0, sticky="nsew", padx=8, pady=(3, 8))
        self.source_results.grid_columnconfigure(0, weight=1)
        self._source_search_message(self.t("tool_search_hint"))

    def _source_search_message(self, message: str) -> None:
        if not getattr(self, "source_results", None) or not self.source_results.winfo_exists():
            return
        for child in self.source_results.winfo_children():
            child.destroy()
        ctk.CTkLabel(self.source_results, text=message, font=self.font(9), text_color="#93A4B0", anchor="w", wraplength=800).grid(row=0, column=0, sticky="ew", padx=12, pady=12)

    def _start_source_search(self) -> None:
        path = self._selected_toolbox_path(getattr(self, "search_project_combo", None), getattr(self, "search_project_paths", {}))
        query = self.source_query_entry.get().strip() if getattr(self, "source_query_entry", None) else ""
        if not path:
            self._source_search_message(self.t("tool_no_projects"))
            return
        if not query:
            self._source_search_message(self.t("tool_search_empty_query"))
            return
        file_pattern = self.source_file_pattern.get().strip() or "*"
        regex = self.source_regex_var.get()
        case_sensitive = self.source_case_var.get()
        self.toolbox_search_generation += 1
        generation = self.toolbox_search_generation
        self.source_search_button.configure(state="disabled")
        self._source_search_message(self.t("tool_searching"))

        def worker() -> None:
            try:
                results = search_project(path, query, file_pattern=file_pattern, regex=regex, case_sensitive=case_sensitive)
                self.toolbox_queue.put((generation, results, None))
            except Exception as exc:
                self.toolbox_queue.put((generation, None, str(exc)))

        threading.Thread(target=worker, name="PrenticeSourceSearch", daemon=True).start()

    def _finish_source_search(self, results, error: str | None) -> None:
        if getattr(self, "source_search_button", None) and self.source_search_button.winfo_exists():
            self.source_search_button.configure(state="normal")
        if not getattr(self, "source_results", None) or not self.source_results.winfo_exists():
            return
        if error:
            self._source_search_message(self.t("tool_search_error", error=error))
            return
        for child in self.source_results.winfo_children():
            child.destroy()
        if not results:
            ctk.CTkLabel(self.source_results, text=self.t("tool_search_no_results"), font=self.font(9), text_color="#93A4B0", anchor="w").grid(row=0, column=0, sticky="ew", padx=12, pady=12)
            return
        for row, match in enumerate(results):
            button = ctk.CTkButton(
                self.source_results, text=f"{match.relative_path}:{match.line}   {match.text}",
                anchor="w", height=31, corner_radius=5, font=self.mono_font(8),
                fg_color="transparent", hover_color="#17232D", text_color="#D9E6ED",
                command=lambda path=match.path: self._open_search_match(path),
            )
            button.grid(row=row, column=0, sticky="ew", padx=3, pady=1)
        ctk.CTkLabel(self.source_results, text=self.t("tool_search_results", count=len(results)), font=self.font(8), text_color="#6F818E", anchor="w").grid(row=len(results), column=0, sticky="ew", padx=8, pady=6)

    def _open_search_match(self, path: str) -> None:
        try:
            if os.name == "nt":
                os.startfile(path)  # type: ignore[attr-defined]
            else:
                subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", path])
        except OSError as exc:
            self._notice(self.t("tool_search_error_title"), str(exc))

    def _build_data_tab(self, tab) -> None:
        for column in range(2):
            tab.grid_columnconfigure(column, weight=1, uniform="data_columns")
        tab.grid_rowconfigure(1, weight=1)
        toolbar = ctk.CTkFrame(tab, fg_color="transparent")
        toolbar.grid(row=0, column=0, columnspan=2, sticky="ew", padx=9, pady=(8, 5))
        self.data_format_menu = ctk.CTkOptionMenu(
            toolbar, values=["JSON", "TOML"], command=lambda _value: None,
            width=100, height=32, font=self.font(9, "bold"),
            fg_color="#17232D", button_color="#17232D",
            button_hover_color="#1A2B35", dropdown_fg_color="#121C24",
        )
        self.data_format_menu.set("JSON")
        self.data_format_menu.pack(side="left")
        self._button(toolbar, self.t("tool_data_open"), self._open_data_file, width=92).pack(side="left", padx=(8, 0))
        self._button(toolbar, self.t("tool_data_run"), self._format_or_validate_data, primary=True, width=135).pack(side="left", padx=(8, 0))
        self._button(toolbar, self.t("tool_data_copy"), self._copy_data_output, width=110).pack(side="left", padx=6)
        self._button(toolbar, self.t("tool_data_save"), self._save_data_output, width=112).pack(side="left", padx=(0, 6))
        self._button(toolbar, self.t("tool_data_clear"), self._clear_data_input, width=85).pack(side="left")

        input_panel = self._panel(tab, corner=7)
        input_panel.grid(row=1, column=0, sticky="nsew", padx=(8, 4), pady=(0, 8))
        input_panel.grid_columnconfigure(0, weight=1)
        input_panel.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(input_panel, text=self.t("tool_data_input"), font=self.font(8, "bold"), text_color="#93A4B0", anchor="w").grid(row=0, column=0, sticky="ew", padx=10, pady=(8, 4))
        self.data_input = ctk.CTkTextbox(input_panel, font=self.mono_font(9), fg_color="#080D12", text_color="#E8F0F5", border_width=0, wrap="none")
        self.data_input.grid(row=1, column=0, sticky="nsew", padx=7, pady=(0, 7))

        output_panel = self._panel(tab, corner=7)
        output_panel.grid(row=1, column=1, sticky="nsew", padx=(4, 8), pady=(0, 8))
        output_panel.grid_columnconfigure(0, weight=1)
        output_panel.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(output_panel, text=self.t("tool_data_output"), font=self.font(8, "bold"), text_color="#93A4B0", anchor="w").grid(row=0, column=0, sticky="ew", padx=10, pady=(8, 4))
        self.data_output = ctk.CTkTextbox(output_panel, font=self.mono_font(9), fg_color="#080D12", text_color="#24D3B1", border_width=0, wrap="none")
        self.data_output.grid(row=1, column=0, sticky="nsew", padx=7, pady=(0, 7))
        self.data_output.configure(state="disabled")
        self.data_status = ctk.CTkLabel(tab, text=self.t("tool_data_hint"), font=self.font(8), text_color="#6F818E", anchor="w")
        self.data_status.grid(row=2, column=0, columnspan=2, sticky="ew", padx=11, pady=(0, 6))

    def _open_data_file(self) -> None:
        initial_dir = self.selected_project_path if self.selected_project_path and Path(self.selected_project_path).is_dir() else str(Path.home())
        path = filedialog.askopenfilename(
            parent=self, title=self.t("tool_data_open"),
            initialdir=initial_dir,
            filetypes=[("JSON and TOML", "*.json *.toml"), ("JSON", "*.json"), ("TOML", "*.toml"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            file_path = Path(path)
            if file_path.stat().st_size > 2_000_000:
                raise ValueError(self.t("tool_data_file_too_large"))
            content = file_path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError, ValueError) as exc:
            self._notice(self.t("tool_data_open"), str(exc))
            return
        self.data_format_menu.set("TOML" if Path(path).suffix.lower() == ".toml" else "JSON")
        self.data_input.delete("1.0", "end")
        self.data_input.insert("1.0", content)
        self.data_status.configure(text=self.t("tool_data_file_loaded", name=Path(path).name), text_color="#48C8EB")

    def _format_or_validate_data(self) -> None:
        source = self.data_input.get("1.0", "end-1c")
        mode = self.data_format_menu.get()
        try:
            result = validate_data(source, mode)
        except (ValueError, OSError) as exc:
            self._set_data_output("")
            self.data_status.configure(text=self.t("tool_data_invalid", error=str(exc)), text_color="#FF7A86")
            return
        self._set_data_output(result)
        self.data_status.configure(text=self.t("tool_data_valid", format=mode), text_color="#24D3B1")

    def _set_data_output(self, value: str) -> None:
        self.data_output.configure(state="normal")
        self.data_output.delete("1.0", "end")
        if value:
            self.data_output.insert("1.0", value)
        self.data_output.configure(state="disabled")

    def _copy_data_output(self) -> None:
        value = self.data_output.get("1.0", "end-1c")
        if not value:
            self._notice(self.t("tool_data_title"), self.t("tool_data_empty_output"))
            return
        self.clipboard_clear()
        self.clipboard_append(value)
        self._set_status(self.t("tool_data_copied"))

    def _save_data_output(self) -> None:
        value = self.data_output.get("1.0", "end-1c")
        if not value:
            self._notice(self.t("tool_data_title"), self.t("tool_data_empty_output"))
            return
        suffix = ".toml" if self.data_format_menu.get() == "TOML" else ".json"
        path = filedialog.asksaveasfilename(
            parent=self, title=self.t("tool_data_save"),
            initialdir=self.selected_project_path if self.selected_project_path and Path(self.selected_project_path).is_dir() else str(Path.home()),
            initialfile=f"formatted{suffix}", defaultextension=suffix,
            filetypes=[("TOML", "*.toml"), ("JSON", "*.json"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            Path(path).write_text(value, encoding="utf-8", newline="\n")
        except OSError as exc:
            self._notice(self.t("tool_data_save"), str(exc))
            return
        self._set_status(self.t("tool_data_saved", path=path))

    def _clear_data_input(self) -> None:
        self.data_input.delete("1.0", "end")
        self._set_data_output("")
        self.data_status.configure(text=self.t("tool_data_hint"), text_color="#6F818E")

    def _build_gitignore_tab(self, tab) -> None:
        tab.grid_columnconfigure(0, weight=1)
        tab.grid_rowconfigure(4, weight=1)
        ctk.CTkLabel(tab, text=self.t("tool_gitignore_languages"), font=self.font(9, "bold"), text_color="#93A4B0", anchor="w").grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 2))
        language_row = ctk.CTkFrame(tab, fg_color="transparent")
        language_row.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 5))
        detected: set[str] = set()
        detected_path = self.selected_project_path
        if not detected_path:
            _options, project_paths = self._project_options()
            detected_path = next(iter(project_paths.values()), None)
        if detected_path:
            try:
                detected = set(inspect_project(detected_path).languages)
            except (OSError, RuntimeError, ValueError):
                pass
        self.gitignore_language_vars = {}
        for language in ("Python", "Node.js", "Rust", "Go", "Java", ".NET"):
            variable = ctk.BooleanVar(value=language in detected)
            self.gitignore_language_vars[language] = variable
            ctk.CTkCheckBox(
                language_row, text=language, variable=variable, font=self.font(8),
                text_color="#D9E6ED", fg_color="#24D3B1", hover_color="#42E2C2",
                border_color="#435461", checkbox_width=15, checkbox_height=15,
                command=self._generate_gitignore_preview,
            ).pack(side="left", padx=5, pady=3)
        ctk.CTkLabel(tab, text=self.t("tool_gitignore_systems"), font=self.font(9, "bold"), text_color="#93A4B0", anchor="w").grid(row=2, column=0, sticky="ew", padx=12, pady=(1, 2))
        system_row = ctk.CTkFrame(tab, fg_color="transparent")
        system_row.grid(row=3, column=0, sticky="ew", padx=10, pady=(2, 3))
        self.gitignore_os_vars = {}
        for name in ("Windows", "macOS", "Linux"):
            variable = ctk.BooleanVar(value=name == ("Windows" if os.name == "nt" else "macOS" if sys.platform == "darwin" else "Linux"))
            self.gitignore_os_vars[name] = variable
            ctk.CTkCheckBox(
                system_row, text=name, variable=variable, font=self.font(8),
                text_color="#D9E6ED", fg_color="#24D3B1", hover_color="#42E2C2",
                border_color="#435461", checkbox_width=15, checkbox_height=15,
                command=self._generate_gitignore_preview,
            ).pack(side="left", padx=5, pady=3)

        actions = ctk.CTkFrame(tab, fg_color="transparent")
        actions.grid(row=4, column=0, sticky="nsew", padx=9, pady=(4, 7))
        actions.grid_columnconfigure(0, weight=1)
        actions.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(actions, text=self.t("tool_gitignore_preview"), font=self.font(8, "bold"), text_color="#93A4B0", anchor="w").grid(row=0, column=0, sticky="ew", padx=2, pady=(0, 4))
        self.gitignore_output = ctk.CTkTextbox(actions, font=self.mono_font(9), fg_color="#080D12", text_color="#D9E6ED", border_width=0, wrap="none")
        self.gitignore_output.grid(row=1, column=0, sticky="nsew")
        buttons = ctk.CTkFrame(actions, fg_color="transparent")
        buttons.grid(row=2, column=0, sticky="e", pady=(6, 0))
        self._button(buttons, self.t("tool_gitignore_copy"), self._copy_gitignore, width=105).pack(side="left", padx=(0, 6))
        self._button(buttons, self.t("tool_gitignore_save"), self._save_gitignore, primary=True, width=135).pack(side="left")
        self._generate_gitignore_preview()

    def _generate_gitignore_preview(self) -> str:
        languages = [name for name, variable in self.gitignore_language_vars.items() if variable.get()]
        systems = [name for name, variable in self.gitignore_os_vars.items() if variable.get()]
        text = generate_gitignore(languages, systems)
        output = getattr(self, "gitignore_output", None)
        if output and output.winfo_exists():
            output.delete("1.0", "end")
            output.insert("1.0", text)
        return text

    def _copy_gitignore(self) -> None:
        text = self.gitignore_output.get("1.0", "end-1c")
        self.clipboard_clear()
        self.clipboard_append(text)
        self._set_status(self.t("tool_gitignore_copied"))

    def _save_gitignore(self) -> None:
        initial_dir = self.selected_project_path if self.selected_project_path and Path(self.selected_project_path).is_dir() else str(Path.home())
        target = filedialog.asksaveasfilename(
            parent=self, title=self.t("tool_gitignore_save"),
            initialdir=initial_dir, initialfile=".gitignore",
            defaultextension="", filetypes=[("Git ignore", ".gitignore"), ("All files", "*.*")],
        )
        if not target:
            return
        try:
            text = self.gitignore_output.get("1.0", "end-1c")
            Path(target).write_text(text, encoding="utf-8", newline="\n")
        except OSError as exc:
            self._notice(self.t("tool_gitignore_save"), str(exc))
            return
        self._set_status(self.t("tool_gitignore_saved", path=target))
