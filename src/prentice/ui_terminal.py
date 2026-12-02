"""Responsive, local shell panel for the Prentice workspace."""
from __future__ import annotations

import queue
import threading
from tkinter import filedialog

import customtkinter as ctk

from prentice.core.terminal import send_input, start_command, stop_process_tree


class TerminalPage:
    def _terminal_page(self) -> None:
        self.page_host.grid_columnconfigure(0, weight=1)
        self.page_host.grid_rowconfigure(3, weight=1)
        self._heading(self.t("terminal_title"), self.t("terminal_sub"))

        folder_panel = self._panel(self.page_host)
        folder_panel.grid(row=2, column=0, sticky="ew", pady=(0, 9))
        folder_panel.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(folder_panel, text=self.t("terminal_cwd"), font=self.font(8, "bold"), text_color="#93A4B0", anchor="w").grid(row=0, column=0, padx=(13, 9), pady=10)
        self._terminal_cwd_label = ctk.CTkLabel(folder_panel, text=self.terminal_cwd, font=self.mono_font(9), text_color="#E8F0F5", anchor="w")
        self._terminal_cwd_label.grid(row=0, column=1, sticky="ew", padx=4, pady=10)
        self._button(folder_panel, self.t("terminal_choose_folder"), self._choose_terminal_folder, width=105).grid(row=0, column=2, padx=11, pady=7)

        terminal = self._panel(self.page_host)
        terminal.grid(row=3, column=0, sticky="nsew")
        terminal.grid_columnconfigure(0, weight=1)
        terminal.grid_rowconfigure(0, weight=1)
        self._terminal_output_widget = ctk.CTkTextbox(
            terminal, corner_radius=7, fg_color="#080D12", text_color="#D9E6ED",
            border_width=0, font=self.mono_font(10), wrap="word",
        )
        self._terminal_output_widget.grid(row=0, column=0, columnspan=4, sticky="nsew", padx=9, pady=(9, 7))
        self._terminal_output_widget.insert("end", self.terminal_log)
        self._terminal_output_widget.configure(state="disabled")

        self._terminal_entry = ctk.CTkEntry(
            terminal, height=36, corner_radius=7, font=self.mono_font(10),
            fg_color="#17232D", border_color="#263540", text_color="#E8F0F5",
            placeholder_text=self.t("terminal_placeholder"),
        )
        self._terminal_entry.grid(row=1, column=0, sticky="ew", padx=(9, 6), pady=(0, 9))
        self._terminal_entry.bind("<Return>", lambda _event: self._run_terminal_command())
        self._terminal_entry.bind("<Up>", self._terminal_history_up)
        self._terminal_entry.bind("<Down>", self._terminal_history_down)
        self._terminal_run_button = self._button(terminal, self.t("terminal_run"), self._run_terminal_command, primary=True, width=83)
        self._terminal_run_button.grid(row=1, column=1, padx=3, pady=(0, 9))
        self._terminal_send_button = self._button(terminal, self.t("terminal_send"), self._send_terminal_input, width=100, state="disabled")
        self._terminal_send_button.grid(row=1, column=2, padx=3, pady=(0, 9))
        self._terminal_stop_button = self._button(terminal, self.t("terminal_stop"), self._stop_terminal_command, width=78, state="disabled")
        self._terminal_stop_button.grid(row=1, column=3, padx=(3, 9), pady=(0, 9))
        self._button(terminal, self.t("terminal_clear"), self._clear_terminal, width=78).grid(row=2, column=3, sticky="e", padx=(3, 9), pady=(0, 8))
        ctk.CTkLabel(terminal, text=self.t("terminal_prompt"), font=self.font(8), text_color="#6F818E", anchor="w").grid(row=2, column=0, columnspan=3, sticky="ew", padx=12, pady=(0, 8))
        if self.terminal_running:
            self._set_terminal_controls(running=True)
        self._terminal_entry.focus_set()

    def _choose_terminal_folder(self) -> None:
        folder = filedialog.askdirectory(parent=self, initialdir=self.terminal_cwd, title=self.t("terminal_choose_folder"), mustexist=True)
        if folder:
            self.terminal_cwd = folder
            if self._terminal_cwd_label and self._terminal_cwd_label.winfo_exists():
                self._terminal_cwd_label.configure(text=folder)

    def _run_terminal_command(self) -> None:
        if self.terminal_running:
            self._notice(self.t("terminal_title"), self.t("terminal_busy"))
            return
        if not self._terminal_entry or not self._terminal_entry.winfo_exists():
            return
        command = self._terminal_entry.get().strip()
        if not command:
            self._notice(self.t("terminal_title"), self.t("terminal_need_command"))
            return
        self._terminal_entry.delete(0, "end")
        self.terminal_history.append(command)
        self.terminal_history_index = len(self.terminal_history)
        self._append_terminal(f"$ {command}\n")
        try:
            process = start_command(command, self.terminal_cwd)
        except (OSError, ValueError, RuntimeError) as exc:
            self._append_terminal(f"{self.t('terminal_shell_error')}: {exc}\n")
            self._notice(self.t("terminal_shell_error"), str(exc))
            return
        self.terminal_process = process
        self.terminal_running = True
        self._set_terminal_controls(running=True)
        self._set_status(self.t("terminal_started"))

        def pump() -> None:
            stream = process.stdout
            if stream is not None:
                try:
                    for line in iter(stream.readline, ""):
                        self.terminal_queue.put(("output", line))
                except (OSError, ValueError) as exc:
                    self.terminal_queue.put(("output", f"{exc}\n"))
                finally:
                    stream.close()
            code = process.wait()
            self.terminal_queue.put(("finished", code))

        threading.Thread(target=pump, name="PrenticeTerminalOutput", daemon=True).start()

    def _send_terminal_input(self) -> None:
        if not self.terminal_running or self.terminal_process is None or not self._terminal_entry:
            return
        value = self._terminal_entry.get()
        try:
            send_input(self.terminal_process, value)
            if value:
                self._append_terminal(f"> {value}\n")
            self._terminal_entry.delete(0, "end")
        except (BrokenPipeError, OSError, ValueError) as exc:
            self._append_terminal(f"{self.t('terminal_input_error')}: {exc}\n")

    def _stop_terminal_command(self) -> None:
        process = self.terminal_process
        if process is None or process.poll() is not None:
            return
        self._terminal_stop_button.configure(state="disabled")

        def stop() -> None:
            try:
                stop_process_tree(process)
            except (OSError, RuntimeError):
                pass

        threading.Thread(target=stop, name="PrenticeTerminalStop", daemon=True).start()

    def _clear_terminal(self) -> None:
        self.terminal_log = ""
        if self._terminal_output_widget and self._terminal_output_widget.winfo_exists():
            self._terminal_output_widget.configure(state="normal")
            self._terminal_output_widget.delete("1.0", "end")
            self._terminal_output_widget.configure(state="disabled")

    def _append_terminal(self, text: str) -> None:
        self.terminal_log += text
        if len(self.terminal_log) > 200_000:
            self.terminal_log = self.terminal_log[-180_000:]
        widget = self._terminal_output_widget
        if widget and widget.winfo_exists():
            widget.configure(state="normal")
            widget.insert("end", text)
            if int(float(widget.index("end-1c").split(".")[0])) > 5000:
                widget.delete("1.0", "1000.0")
            widget.see("end")
            widget.configure(state="disabled")

    def _set_terminal_controls(self, *, running: bool) -> None:
        if self._terminal_run_button and self._terminal_run_button.winfo_exists():
            self._terminal_run_button.configure(state="disabled" if running else "normal")
        if self._terminal_send_button and self._terminal_send_button.winfo_exists():
            self._terminal_send_button.configure(state="normal" if running else "disabled")
        if self._terminal_stop_button and self._terminal_stop_button.winfo_exists():
            self._terminal_stop_button.configure(state="normal" if running else "disabled")

    def _terminal_history_up(self, _event=None):
        if self.terminal_history and self._terminal_entry:
            self.terminal_history_index = max(0, self.terminal_history_index - 1)
            self._terminal_entry.delete(0, "end")
            self._terminal_entry.insert(0, self.terminal_history[self.terminal_history_index])
        return "break"

    def _terminal_history_down(self, _event=None):
        if self._terminal_entry:
            self.terminal_history_index = min(len(self.terminal_history), self.terminal_history_index + 1)
            self._terminal_entry.delete(0, "end")
            if self.terminal_history_index < len(self.terminal_history):
                self._terminal_entry.insert(0, self.terminal_history[self.terminal_history_index])
        return "break"

    def _poll_background_work(self) -> None:
        while True:
            try:
                kind, value = self.terminal_queue.get_nowait()
            except queue.Empty:
                break
            if kind == "output":
                self._append_terminal(str(value))
            elif kind == "finished":
                self.terminal_process = None
                self.terminal_running = False
                self._set_terminal_controls(running=False)
                self._append_terminal(self.t("terminal_finished", code=value) + "\n")
                self._set_status(self.t("status_ready"))
        while True:
            try:
                path, result, error = self.scan_queue.get_nowait()
            except queue.Empty:
                break
            if path == self.scan_path:
                self.scan_active = False
                if error is not None:
                    self.scan_result = None
                    self._notice(self.t("visual_scan_title"), error)
                else:
                    self.scan_result = result
                    if result is not None:
                        self._set_status(self.t("visual_scan_done", engine=result.get("engine", "Python")))
                        self._render_scan_result(result)
                if self._scan_button and self._scan_button.winfo_exists():
                    self._scan_button.configure(state="normal")
        while True:
            try:
                generation, results, error = self.toolbox_queue.get_nowait()
            except queue.Empty:
                break
            if generation == self.toolbox_search_generation:
                self._finish_source_search(results, error)
        try:
            self.after(100, self._poll_background_work)
        except (RuntimeError, ctk.TclError):
            return
