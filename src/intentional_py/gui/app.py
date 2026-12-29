"""CustomTkinter window for intentional-py.

Widgets only collect values and display events; the work is done by
``gui.actions`` on a background thread started by ``gui.worker.JobRunner``.
"""

import queue
import sys
import threading
import tkinter as tk
import warnings
import webbrowser
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk

from intentional_py import __version__, constants, exceptions, user_settings
from intentional_py import report as report_writer
from intentional_py.gui import actions, help_text, settings, theme, updates
from intentional_py.gui.config_editor import ConfigEditor
from intentional_py.gui.dialogs import ConfirmationDialog, HelpWindow
from intentional_py.gui.jobs import JobsMixin
from intentional_py.gui.settings_tab import SettingsTabMixin
from intentional_py.gui.task_tabs import (
    PACKAGE_CHOICES,
    TaskTabsMixin,
)
from intentional_py.gui.widgets import (
    LEVEL_COLORS,
    LEVEL_NAMES,
    PAD,
    fit_columns,
    make_table,
    select_tab,
    set_columns,
    style_tables,
)
from intentional_py.gui.worker import JobRunner
from intentional_py.reporting import Level

POLL_MS = 100


class App(TaskTabsMixin, SettingsTabMixin, JobsMixin, ctk.CTk):
    def __init__(self, project: Path | None = None) -> None:
        super().__init__()
        self.title(f"Intentional {__version__}")
        self.geometry("960x820")
        self.minsize(760, 660)

        self.runner = JobRunner()
        self.running = False
        self.run_buttons: list[ctk.CTkButton] = []
        self.job_title = ""
        self.job_issues: list[actions.Issue] = []
        self.job_tables: list[actions.Table] = []
        self.output_dir: Path | None = None
        self.report_result: actions.Result | None = None
        self.report_issues: list[actions.Issue] = []
        self.report_tables: list[actions.Table] = []
        self.issues_tab = "Issues"
        self.help_window: HelpWindow | None = None
        self.editor: ConfigEditor | None = None
        self.confirmation_dialog = ConfirmationDialog(self)
        self.settings = settings.load()
        # kept as an attribute: Tk drops a PhotoImage once nothing references it
        self._window_icon = theme.window_icon(self)
        self.project_layout_snapshot = user_settings.load_project_layout()
        self.nl_defaults_snapshot = user_settings.load_nl_defaults()
        self.language_settings_snapshot = user_settings.load_language_settings()
        self.clean_var = tk.BooleanVar(self, value=bool(self.settings["clean"]))
        self.check_updates_var = tk.BooleanVar(
            self, value=bool(self.settings["check_updates"])
        )
        self.appearance_var = tk.StringVar(
            self, value=self.settings.get("appearance_mode", "system")
        )
        self.accent_var = tk.StringVar(
            self, value=self.settings.get("accent_color", "blue")
        )
        self.update_url = updates.RELEASES_URL

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)
        self._style_tables()
        self._build_header()
        recent = [p for p in self.settings["recent_projects"] if Path(p).is_dir()]
        self._build_project_row(project or (Path(recent[0]) if recent else Path.cwd()))
        self._build_tabs()
        self._build_results()
        self._apply_settings()
        self.bind("<F1>", lambda _event: self._show_help())
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(POLL_MS, self._poll)
        if self.check_updates_var.get():
            self.after(1500, lambda: self._check_updates(manual=False))

    # ----- layout -----

    def _build_header(self) -> None:
        """Logo + "Intentional" heading, version, and help button all on one row
        (matching the web version's header brand), keeping the project row below
        focused on just the project folder."""
        frame = ctk.CTkFrame(self, fg_color="transparent")
        frame.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 0))
        logo = theme.header_logo_image()
        if logo is not None:
            # kept as an attribute: Tk drops a PhotoImage once nothing references it
            self._header_logo = logo
            with warnings.catch_warnings():
                # a plain PhotoImage (not CTkImage) doesn't rescale on HighDPI displays,
                # not worth a Pillow dependency for one small static logo
                warnings.simplefilter("ignore", UserWarning)
                ctk.CTkLabel(frame, image=logo, text="").pack(side="left", padx=(0, 8))
        ctk.CTkLabel(
            frame, text="Intentional", font=ctk.CTkFont(size=20, weight="bold")
        ).pack(side="left")
        ctk.CTkLabel(frame, text=f"v{__version__}", text_color="gray").pack(
            side="left", padx=(8, 0)
        )
        # packed (not yet shown) only once a newer version is found, see _show_update
        self.update_button = ctk.CTkButton(
            frame,
            text="",
            fg_color="transparent",
            text_color=("#1F6AA5", "#3B8ED0"),
            hover=False,
            width=10,
            command=lambda: webbrowser.open(self.update_url),
        )

        self.help_menu = tk.Menu(self, tearoff=0)
        self.help_menu.add_command(
            label="Help", accelerator="F1", command=self._show_help
        )
        self.help_menu.add_separator()
        self.help_menu.add_command(
            label="Check for updates", command=lambda: self._check_updates(manual=True)
        )
        self.help_menu.add_checkbutton(
            label="Check for updates at start-up",
            variable=self.check_updates_var,
            command=self._save_settings,
        )
        self.help_menu.add_separator()
        appearance_menu = tk.Menu(self.help_menu, tearoff=0)
        for label, mode in (
            ("Match system", "system"),
            ("Light", "light"),
            ("Dark", "dark"),
        ):
            appearance_menu.add_radiobutton(
                label=label,
                variable=self.appearance_var,
                value=mode,
                command=lambda mode=mode: self._set_appearance_mode(mode),
            )
        self.help_menu.add_cascade(label="Appearance", menu=appearance_menu)
        accent_menu = tk.Menu(self.help_menu, tearoff=0)
        for label, accent in theme.ACCENT_LABELS:
            accent_menu.add_radiobutton(
                label=label,
                variable=self.accent_var,
                value=accent,
                command=lambda accent=accent: self._set_accent(accent),
            )
        self.help_menu.add_cascade(label="Accent color", menu=accent_menu)
        self.help_menu.add_separator()
        self.help_menu.add_command(label="About Intentional", command=self._show_about)
        help_button = ctk.CTkButton(
            frame,
            text="?",
            width=28,
            fg_color="transparent",
            border_width=1,
            text_color=("gray10", "gray90"),
            command=lambda: self._open_help_menu(help_button),
        )
        help_button.pack(side="right")

    def _build_project_row(self, project: Path) -> None:
        frame = ctk.CTkFrame(self)
        frame.grid(row=1, column=0, sticky="ew", padx=12, pady=(12, 0))
        frame.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(frame, text="Project folder").grid(
            row=0, column=0, sticky="w", **PAD
        )
        self.project_entry = ctk.CTkComboBox(frame, values=self._recent_projects())
        self.project_entry.set(str(project))
        self.project_entry.grid(row=0, column=1, sticky="ew", **PAD)
        ctk.CTkButton(
            frame, text="Browse…", width=90, command=self._browse_project
        ).grid(row=0, column=2, **PAD)

    def _build_tabs(self) -> None:
        tabs = ctk.CTkTabview(self, height=260, command=self._on_mode_tab_changed)
        tabs.grid(row=2, column=0, sticky="ew", padx=12, pady=(12, 0))
        self.mode_tabs = tabs
        self._build_dd_tab(self._tab(tabs, "Build DD"))
        self._build_nl_tab(self._tab(tabs, "Build NL"))
        self._build_validate_tab(self._tab(tabs, "Validate"))
        self._build_extract_tab(self._tab(tabs, "Extract"))
        self._build_design_tab(self._tab(tabs, "Create Config"))
        self._build_compare_tab(self._tab(tabs, "Compare"))
        self._build_merge_tab(self._tab(tabs, "Merge"))
        self._build_package_tab(self._tab(tabs, "Package"))
        self._build_settings_tab(self._tab(tabs, "Settings"))

    def _on_mode_tab_changed(self) -> None:
        # the entries only edit the saved settings, so refresh them with whatever is
        # currently saved (e.g. changed by the CLI) whenever this tab is opened
        if self.mode_tabs.get() == "Settings":
            self._load_settings_tab()

    @staticmethod
    def _tab(tabs: ctk.CTkTabview, name: str) -> ctk.CTkFrame:
        tab = tabs.add(name)
        tab.grid_columnconfigure(1, weight=1)
        return tab

    def _build_results(self) -> None:
        frame = ctk.CTkFrame(self)
        frame.grid(row=3, column=0, sticky="nsew", padx=12, pady=12)
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(3, weight=1)

        head = ctk.CTkFrame(frame, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=10, pady=(8, 0))
        head.grid_columnconfigure(0, weight=1)
        self.headline = ctk.CTkLabel(
            head, text="Ready", anchor="w", font=ctk.CTkFont(size=15, weight="bold")
        )
        self.headline.grid(row=0, column=0, sticky="ew")
        self.report_button = ctk.CTkButton(
            head, text="Save report…", width=110, command=self._save_report
        )
        self.report_button.grid(row=0, column=1, padx=(0, 8))
        self.report_button.grid_remove()
        self.open_button = ctk.CTkButton(
            head, text="Open folder", width=110, command=self._open_output
        )
        self.open_button.grid(row=0, column=2)
        self.open_button.grid_remove()

        progress = ctk.CTkFrame(frame, fg_color="transparent")
        progress.grid(row=1, column=0, sticky="ew", padx=10, pady=(6, 0))
        progress.grid_columnconfigure(0, weight=1)
        self.progress = ctk.CTkProgressBar(progress)
        self.progress.set(0)
        self.progress.grid(row=0, column=0, sticky="ew")
        self.progress_label = ctk.CTkLabel(
            progress, text="", text_color="gray", width=200, anchor="e"
        )
        self.progress_label.grid(row=0, column=1, padx=(10, 0))

        self.tiles_frame = ctk.CTkFrame(frame, fg_color="transparent")
        self.tiles_frame.grid(row=2, column=0, sticky="ew", padx=10)
        # created once and reused: recreating CTk widgets per job slowed later jobs dramatically
        self.tiles: list[tuple[ctk.CTkFrame, ctk.CTkLabel, ctk.CTkLabel]] = []
        for column in range(6):
            tile = ctk.CTkFrame(self.tiles_frame, corner_radius=8)
            value = ctk.CTkLabel(
                tile, text="", font=ctk.CTkFont(size=22, weight="bold")
            )
            value.pack(padx=18, pady=(8, 0))
            caption = ctk.CTkLabel(tile, text="", text_color="gray")
            caption.pack(padx=18, pady=(0, 8))
            tile.grid(row=0, column=column, padx=(0, 8), pady=8)
            tile.grid_remove()
            self.tiles.append((tile, value, caption))

        self.result_tabs = ctk.CTkTabview(frame)
        self.result_tabs.grid(row=3, column=0, sticky="nsew", padx=10, pady=(0, 10))
        issues_tab = self.result_tabs.add(self.issues_tab)
        details_tab = self.result_tabs.add("Details")
        log_tab = self.result_tabs.add("Log")

        issues, self.issues_table = self._table(issues_tab, ["Level", "Row", "Message"])
        issues.pack(fill="both", expand=True)

        self.details_frame = ctk.CTkScrollableFrame(details_tab, fg_color="transparent")
        self.details_frame.pack(fill="both", expand=True)
        self.details_frame.grid_columnconfigure(0, weight=1)
        self.details_empty = ctk.CTkLabel(
            self.details_frame, text="Nothing to show yet.", text_color="gray"
        )
        self.details_tables: list[tuple[ctk.CTkLabel, ctk.CTkFrame, ttk.Treeview]] = []

        log_tab.grid_columnconfigure(0, weight=1)
        log_tab.grid_rowconfigure(0, weight=1)
        self.log = ctk.CTkTextbox(
            log_tab, wrap="word", font=ctk.CTkFont(family="Consolas", size=12)
        )
        self.log.grid(row=0, column=0, sticky="nsew")
        for level, color in LEVEL_COLORS.items():
            self.log.tag_config(level, foreground=color)
        self.log.configure(state="disabled")
        ctk.CTkButton(log_tab, text="Clear", width=70, command=self._clear_log).grid(
            row=1, column=0, sticky="e", pady=(6, 0)
        )

    def _style_tables(self) -> None:
        style_tables(self)

    @staticmethod
    def _table(
        parent, columns: list[str], height: int = 8
    ) -> tuple[ctk.CTkFrame, ttk.Treeview]:
        return make_table(parent, columns, height)

    def _open_help_menu(self, button: ctk.CTkButton) -> None:
        # right-aligned under the button, as the button sits in the window's corner
        x = (
            button.winfo_rootx()
            + button.winfo_width()
            - self.help_menu.winfo_reqwidth()
        )
        y = button.winfo_rooty() + button.winfo_height()
        try:
            self.help_menu.tk_popup(x, y)
        finally:
            self.help_menu.grab_release()

    def _show_about(self) -> None:
        messagebox.showinfo(
            "About Intentional",
            f"Intentional {__version__}\n\n"
            "Creates Dialogflow ES intents from config and training phrase files.\n\n"
            "https://github.com/andrewjstuart/intentional-py",
            parent=self,
        )

    def _set_appearance_mode(self, mode: str) -> None:
        ctk.set_appearance_mode(mode)
        self.settings["appearance_mode"] = mode
        settings.save(self.settings)
        # ttk isn't themed by CustomTkinter, so the result tables need restyling by hand
        self._style_tables()

    def _set_accent(self, name: str) -> None:
        previous = theme.apply_accent_theme(name)
        for window in (self, self.help_window, self.editor, self.confirmation_dialog):
            if window is not None:
                self._restyle_accent_widgets(window, previous)
        self.settings["accent_color"] = name
        settings.save(self.settings)
        # the selected-row highlight in result tables also follows the accent color
        self._style_tables()

    def _restyle_accent_widgets(
        self, root: tk.Misc, previous: dict[str, dict[str, list]]
    ) -> None:
        """Recolors already-built widgets that were using the old accent default,
        leaving any widget given an explicit custom color (e.g. the "gray"/"transparent"
        Cancel buttons) untouched."""
        for child in root.winfo_children():
            for widget_key, widget_cls in theme.ACCENT_WIDGET_TYPES.items():
                if not isinstance(child, widget_cls):
                    continue
                for field, old_value in previous[widget_key].items():
                    current = child.cget(field)
                    if (
                        isinstance(current, (tuple, list))
                        and list(current) == old_value
                    ):
                        child.configure(
                            **{field: ctk.ThemeManager.theme[widget_key][field]}
                        )
                break
            self._restyle_accent_widgets(child, previous)

    def _show_help(self) -> None:
        # the first time starts with the overview; after that, the section for the current tab
        if self.help_window is None:
            self.help_window = HelpWindow(self)
            section = next(iter(help_text.SECTIONS))
        else:
            section = self.mode_tabs.get()
        self.help_window.show(
            section if section in help_text.SECTIONS else next(iter(help_text.SECTIONS))
        )

    @staticmethod
    def _fit_columns(table: ttk.Treeview) -> None:
        fit_columns(table)

    def _select_result_tab(self, name: str) -> None:
        select_tab(self.result_tabs, name)

    # ----- widget helpers -----

    def _entry_row(
        self,
        tab: ctk.CTkFrame,
        row: int,
        label: str,
        placeholder: str,
        fg_color: str | tuple = "transparent",
    ) -> ctk.CTkEntry:
        ctk.CTkLabel(tab, text=label, fg_color=fg_color).grid(
            row=row, column=0, sticky="w", **PAD
        )
        entry = ctk.CTkEntry(tab, placeholder_text=placeholder)
        entry.grid(row=row, column=1, sticky="ew", **PAD)
        return entry

    def _file_row(
        self, tab: ctk.CTkFrame, row: int, label: str, placeholder: str, filetypes: list
    ) -> ctk.CTkEntry:
        entry = self._entry_row(tab, row, label, placeholder)
        ctk.CTkButton(
            tab,
            text="Browse…",
            width=90,
            command=lambda: self._browse_file(entry, label, filetypes),
        ).grid(row=row, column=2, **PAD)
        return entry

    @staticmethod
    def _hint(
        tab: ctk.CTkFrame, row: int, text: str, fg_color: str | tuple = "transparent"
    ) -> None:
        ctk.CTkLabel(
            tab,
            text=text,
            text_color="gray",
            anchor="w",
            wraplength=620,
            fg_color=fg_color,
        ).grid(row=row, column=1, columnspan=2, sticky="w", padx=10)

    def _run_button(
        self,
        tab: ctk.CTkFrame,
        row: int,
        text: str,
        command: Callable,
        edit: tuple[ctk.CTkEntry, str] | None = None,
        extra: tuple[str, Callable] | None = None,
    ) -> None:
        buttons = ctk.CTkFrame(tab, fg_color="transparent")
        buttons.grid(row=row, column=1, sticky="w", padx=10, pady=(12, 6))
        button = ctk.CTkButton(buttons, text=text, command=command)
        button.grid(row=0, column=0)
        self.run_buttons.append(button)
        column = 1
        if extra:
            extra_text, extra_command = extra
            extra_button = ctk.CTkButton(
                buttons, text=extra_text, command=extra_command
            )
            extra_button.grid(row=0, column=column, padx=(10, 0))
            self.run_buttons.append(extra_button)
            column += 1
        if edit:
            entry, mode = edit
            ctk.CTkButton(
                buttons,
                text="Edit config…",
                width=110,
                fg_color="transparent",
                border_width=1,
                text_color=("gray10", "gray90"),
                command=lambda: self._edit_config(entry, mode),
            ).grid(row=0, column=column, padx=(10, 0))

    def _clean_checkbox(self, tab: ctk.CTkFrame, row: int) -> None:
        ctk.CTkCheckBox(
            tab,
            text="Clear the intents folder first (the old files are zipped)",
            variable=self.clean_var,
        ).grid(row=row, column=1, sticky="w", **PAD)

    @staticmethod
    def _set_entry(entry: ctk.CTkEntry | ctk.CTkComboBox, value: str) -> None:
        if isinstance(entry, ctk.CTkComboBox):
            entry.set(value)
            return
        entry.delete(0, "end")
        entry.insert(0, value)

    def _initial_dir(self) -> str:
        project = Path(self.project_entry.get().strip())
        return str(project) if project.is_dir() else str(Path.cwd())

    def _browse_project(self) -> None:
        path = filedialog.askdirectory(
            parent=self, initialdir=self._initial_dir(), title="Project folder"
        )
        if path:
            self._set_entry(self.project_entry, path)

    def _browse_file(self, entry: ctk.CTkEntry, title: str, filetypes: list) -> None:
        path = filedialog.askopenfilename(
            parent=self,
            initialdir=self._initial_dir(),
            title=title,
            filetypes=filetypes,
        )
        if path:
            self._set_entry(entry, path)

    def _browse_export_folder(self) -> None:
        path = filedialog.askdirectory(
            parent=self, initialdir=self._initial_dir(), title="Agent export folder"
        )
        if path:
            self._set_entry(self.export_entry, path)

    def _edit_config(self, entry: ctk.CTkEntry, mode: str) -> None:
        default = (
            constants.DEFAULT_NL_CONFIG if mode == "NL" else constants.DEFAULT_DD_CONFIG
        )
        try:
            config = actions.resolve_config(
                actions.project_dir(self.project_entry.get()), entry.get(), default
            )
        except exceptions.IntentionalException as error:
            messagebox.showerror(
                "Intentional", actions.plain_text(str(error)), parent=self
            )
            return
        if self.editor is None:
            self.editor = ConfigEditor(self)
        self.editor.open(config, mode)

    # ----- settings and updates -----

    def _recent_projects(self) -> list[str]:
        return [p for p in self.settings["recent_projects"] if Path(p).is_dir()]

    def _apply_settings(self) -> None:
        self._set_entry(self.nl_vertical, self.settings["vertical"])
        if self.settings["context"]:
            self._set_entry(self.nl_context, self.settings["context"])
        for checkbox, key in (
            (self.nl_lowercase, "lowercase"),
            (self.nl_reuse, "reuse"),
        ):
            checkbox.select() if self.settings[key] else checkbox.deselect()
        for menu, key, allowed in (
            (self.xl_mode, "extract_mode", ["NL", "DD"]),
            (
                self.xl_language,
                "extract_language",
                list(self.language_settings_snapshot.languages),
            ),
            (self.compare_mode, "compare_mode", ["DD", "NL"]),
            (self.dd_package_choice, "package_choice", list(PACKAGE_CHOICES)),
            (self.nl_package_choice, "package_choice", list(PACKAGE_CHOICES)),
        ):
            if self.settings[key] in allowed:
                menu.set(self.settings[key])

    def _save_settings(self) -> None:
        project = self.project_entry.get().strip()
        if project and Path(project).is_dir():
            settings.add_recent(self.settings, str(Path(project).resolve()))
            self.project_entry.configure(values=self._recent_projects())
        self.settings.update(
            vertical=self.nl_vertical.get().strip(),
            context=self.nl_context.get().strip(),
            lowercase=bool(self.nl_lowercase.get()),
            reuse=bool(self.nl_reuse.get()),
            clean=self.clean_var.get(),
            extract_mode=self.xl_mode.get(),
            extract_language=self.xl_language.get(),
            compare_mode=self.compare_mode.get(),
            package_choice=self.dd_package_choice.get(),
            check_updates=self.check_updates_var.get(),
        )
        settings.save(self.settings)

    def _check_updates(self, manual: bool) -> None:
        def check() -> None:
            try:
                version, url = updates.latest_release()
            except (OSError, ValueError, KeyError) as error:
                self.runner.events.put(("update_failed", manual, str(error)))
                return
            self.runner.events.put(("update", manual, version, url))

        threading.Thread(target=check, daemon=True).start()

    def _show_update(self, manual: bool, version: str, url: str) -> None:
        if updates.is_newer(version, __version__):
            self.update_url = url
            self.update_button.configure(text=f"Version {version} available")
            self.update_button.pack(side="left", padx=(10, 0))
            if manual and messagebox.askyesno(
                "Intentional",
                f"Version {version} is available (you have {__version__}).\n\nOpen the download page?",
                parent=self,
            ):
                webbrowser.open(url)
        elif manual:
            messagebox.showinfo(
                "Intentional",
                f"You have the latest version ({__version__}).",
                parent=self,
            )

    # ----- jobs -----

    def _on_close(self) -> None:
        # the worker thread is a daemon, so closing stops it mid-write
        if self.running and not messagebox.askyesno(
            "Intentional",
            "A job is still running. Closing now may leave incomplete files.\n\nClose anyway?",
            parent=self,
        ):
            return
        if self.editor is not None and self.editor.dirty:
            self.editor.open(self.editor.config_path, self.editor.mode)
            if not messagebox.askyesno(
                "Intentional",
                "The config editor has unsaved changes.\n\nClose anyway?",
                parent=self,
            ):
                return
        self._save_settings()
        self.destroy()

    # ----- events from the worker -----

    def _poll(self) -> None:
        try:
            while True:
                self._handle(self.runner.events.get_nowait())
        except queue.Empty:
            pass
        finally:
            self.after(POLL_MS, self._poll)

    def _handle(self, event: tuple) -> None:
        kind, *data = event
        if kind == "message":
            level, text = data
            self._log(level, text)
            if level in LEVEL_COLORS:
                self.job_issues.append(actions.issue(level, text))
        elif kind == "table":
            columns, rows, level = data
            self._log(level, " | ".join(columns))
            for row in rows:
                self._log(level, "    " + " | ".join(row))
            # single-column tables are titled lists (duplicates, 'uh'/'um' phrases)
            title, columns = (
                (columns[0], ["Phrase"])
                if len(columns) == 1
                else ("NL config", columns)
            )
            self.job_tables.append((title, columns, rows))
            if level in LEVEL_COLORS:
                self.job_issues.append(
                    ("warning", "", f"{title} ({len(rows)}), listed under Details")
                )
        elif kind == "progress_start":
            _, total = data
            self.progress.set(0)
            self.progress_label.configure(text=f"0/{total}")
        elif kind == "progress":
            done, total = data
            self.progress.set(done / total if total else 1)
            self.progress_label.configure(text=f"{done}/{total}")
        elif kind == "confirm":
            question, details, answer, answered = data

            def reply(value: bool) -> None:
                answer["value"] = value
                answered.set()

            self.confirmation_dialog.show(question, details, reply)
        elif kind == "done":
            self._finish(data[0])
        elif kind == "failed":
            self._fail(data[0])
        elif kind == "update":
            self._show_update(*data)
        elif kind == "update_failed":
            manual, error = data
            if manual:
                messagebox.showwarning(
                    "Intentional", f"Could not check for updates:\n{error}", parent=self
                )

    def _finish(self, result: actions.Result) -> None:
        issues = self.job_issues + actions.result_issues(result)
        tables = actions.detail_tables(result) + self.job_tables
        warnings = sum(level == "warning" for level, _, _ in issues)
        ok, text = actions.headline(self.job_title, result, warnings)
        self.headline.configure(
            text=f"{'✔' if ok else '⚠'} {text}",
            text_color=("gray10", "gray90") if ok else LEVEL_COLORS["warning"],
        )
        self._log("info", text)
        self._show_tiles(actions.tiles(result))
        self._show_issues(issues)
        self._show_details(tables)
        self.report_result = result
        self.report_issues = issues
        self.report_tables = tables
        self.report_button.grid()
        folder = actions.output_folder(result)
        if folder is not None and folder.is_dir():
            self.output_dir = folder
            self.open_button.grid()
        self._select_result_tab(self.issues_tab if issues else "Details")
        self._set_running(False)

    def _fail(self, text: str) -> None:
        self._log("error", text)
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        if text.startswith("Traceback"):
            failures = [
                f"Unexpected error: {lines[-1]}. The full details are in the Log."
            ]
        else:
            # 'Configuration validation failed:' is followed by one '- Row N: ...' line per problem
            failures = [line[2:] for line in lines if line.startswith("- ")] or [
                " ".join(lines)
            ]
        self.job_issues.extend(actions.issue("error", failure) for failure in failures)
        self.headline.configure(
            text=f"✖ {self.job_title} failed", text_color=LEVEL_COLORS["error"]
        )
        self._show_issues(self.job_issues)
        self._show_details(self.job_tables)
        self._select_result_tab(self.issues_tab)
        self._set_running(False)

    def _show_tiles(self, figures: list[tuple[str, str]]) -> None:
        for index, (tile, value, caption) in enumerate(self.tiles):
            if index < len(figures):
                caption.configure(text=figures[index][0])
                value.configure(text=figures[index][1])
                tile.grid()
            else:
                tile.grid_remove()

    def _show_issues(self, issues: list[actions.Issue]) -> None:
        self.issues_table.delete(*self.issues_table.get_children())
        for level, row, message in issues:
            self.issues_table.insert(
                "", "end", values=(LEVEL_NAMES[level], row, message), tags=(level,)
            )
        self._fit_columns(self.issues_table)
        errors = sum(level == "error" for level, _, _ in issues)
        warnings = len(issues) - errors
        counts = [f"{errors} error{'s' * (errors != 1)}"] * bool(errors)
        counts += [f"{warnings} warning{'s' * (warnings != 1)}"] * bool(warnings)
        name = f"Issues ({', '.join(counts)})" if counts else "Issues"
        if name != self.issues_tab:
            self.result_tabs.rename(self.issues_tab, name)
            self.issues_tab = name

    def _show_details(self, tables: list[actions.Table]) -> None:
        # widgets are reused between jobs for the same reason as the tiles
        while len(self.details_tables) < len(tables):
            title = ctk.CTkLabel(
                self.details_frame, anchor="w", font=ctk.CTkFont(weight="bold")
            )
            container, table = self._table(self.details_frame, [""])
            self.details_tables.append((title, container, table))
        if tables:
            self.details_empty.grid_remove()
        else:
            self.details_empty.grid(row=0, column=0, sticky="w", **PAD)
        for index, (title, container, table) in enumerate(self.details_tables):
            if index >= len(tables):
                title.grid_remove()
                container.grid_remove()
                continue
            name, columns, rows = tables[index]
            title.configure(text=name)
            table.delete(*table.get_children())
            set_columns(table, columns)
            table.configure(height=max(1, min(len(rows), 8)))
            for row in rows:
                table.insert("", "end", values=row)
            self._fit_columns(table)
            title.grid(row=index * 2, column=0, sticky="ew", padx=4, pady=(10, 2))
            container.grid(row=index * 2 + 1, column=0, sticky="ew", padx=4)

    def _open_output(self) -> None:
        if self.output_dir is None:
            return
        try:
            actions.open_folder(self.output_dir)
        except OSError as error:
            messagebox.showerror(
                "Intentional",
                f"Could not open {self.output_dir}:\n{error}",
                parent=self,
            )

    def _save_report(self) -> None:
        if self.report_result is None:
            return
        path = filedialog.asksaveasfilename(
            title="Save job report",
            initialdir=self._initial_dir(),
            initialfile="intentional-report.md",
            defaultextension=".md",
            filetypes=[("Markdown report", "*.md"), ("CSV report", "*.csv")],
            parent=self,
        )
        if not path:
            return
        try:
            saved = report_writer.write(
                Path(path),
                self.job_title,
                self.report_result,
                self.report_issues,
                self.report_tables,
            )
        except exceptions.IntentionalException as error:
            messagebox.showerror("Intentional", str(error), parent=self)
            return
        messagebox.showinfo("Intentional", f"Report saved to:\n{saved}", parent=self)

    def _log(self, level: Level, text: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", f"{text}\n", level if level in LEVEL_COLORS else None)
        self.log.see("end")
        self.log.configure(state="disabled")

    def _clear_log(self) -> None:
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    def show_cli_notice(self, args: list[str]) -> None:
        notice = (
            f"Command-line options are ignored by the GUI: {' '.join(args)}\n"
            "Use intentional-cli for command-line use, e.g. intentional-cli nl -v FIN"
        )
        self._log("warning", notice)
        messagebox.showinfo("Intentional", notice, parent=self)


def main(project: Path | None = None) -> None:
    theme.apply_theme()
    theme.apply_accent_theme(settings.load().get("accent_color", "blue"))
    ctk.set_appearance_mode(settings.load().get("appearance_mode", "system"))
    App(project).mainloop()


def launch() -> None:
    """Entry point for the ``intentional`` command and ``intentional.exe``."""
    theme.apply_theme()
    theme.apply_accent_theme(settings.load().get("accent_color", "blue"))
    ctk.set_appearance_mode(settings.load().get("appearance_mode", "system"))
    app = App()
    if len(sys.argv) > 1:
        app.after(200, lambda: app.show_cli_notice(sys.argv[1:]))
    app.mainloop()
