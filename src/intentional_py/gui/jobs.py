"""What each Run button does: collect the form values and start a background job.

``JobsMixin`` is mixed into ``gui.app.App``; it relies on the widgets built by the
tab mixins and on the results panel that ``App`` provides.
"""

from collections.abc import Callable

from intentional_py import user_settings
from intentional_py.gui import actions
from intentional_py.gui.task_tabs import PACKAGE_CHOICES
from intentional_py.gui.worker import GuiReporter


class JobsMixin:
    def _run_dd(self) -> None:
        project, config, clean = (
            self.project_entry.get(),
            self.dd_config.get(),
            self.clean_var.get(),
        )
        style = PACKAGE_CHOICES[self.dd_package_choice.get()]
        export_text = self.dd_export.get() if style else ""
        rules = user_settings.load_naming_rules()
        layout = user_settings.load_project_layout()
        languages = user_settings.load_language_settings()
        self._start(
            "Build DD intents",
            lambda r: actions.build_dd(
                project,
                config,
                r,
                clean,
                rules,
                layout,
                languages,
                export_text,
                style or "restore",
            ),
        )

    def _run_nl(self) -> None:
        values = (
            self.project_entry.get(),
            self.nl_config.get(),
            self.nl_vertical.get(),
            self.nl_context.get(),
            bool(self.nl_lowercase.get()),
            bool(self.nl_reuse.get()),
        )
        clean = self.clean_var.get()
        style = PACKAGE_CHOICES[self.nl_package_choice.get()]
        export_text = self.nl_export.get() if style else ""
        rules = user_settings.load_naming_rules()
        layout = user_settings.load_project_layout()
        nl_defaults = user_settings.load_nl_defaults()
        languages = user_settings.load_language_settings()
        self._start(
            "Build NL intents",
            lambda r: actions.build_nl(
                *values,
                r,
                clean,
                rules,
                layout,
                nl_defaults,
                languages,
                export_text,
                style or "restore",
            ),
        )

    def _run_extract(self) -> None:
        values = (
            self.project_entry.get(),
            self.xl_file.get(),
            self.xl_mode.get(),
            self.xl_language.get(),
        )
        layout = user_settings.load_project_layout()
        languages = user_settings.load_language_settings()
        self._start(
            "Extract phrases", lambda r: actions.extract(*values, r, layout, languages)
        )

    def _run_validate(self) -> None:
        project, config = self.project_entry.get(), self.val_config.get()
        rules = user_settings.load_naming_rules()
        layout = user_settings.load_project_layout()
        languages = user_settings.load_language_settings()
        self._start(
            "Validate",
            lambda r: actions.validate(project, config, r, rules, layout, languages),
        )

    def _run_compare(self) -> None:
        values = (
            self.project_entry.get(),
            self.compare_mode.get(),
            self.compare_config.get(),
            self.export_entry.get(),
        )
        rules = user_settings.load_naming_rules()
        layout = user_settings.load_project_layout()
        languages = user_settings.load_language_settings()
        self._start(
            "Compare", lambda r: actions.compare(*values, r, rules, layout, languages)
        )

    def _run_merge(self) -> None:
        values = (self.project_entry.get(), self.merge_export.get(), "restore")
        layout = user_settings.load_project_layout()
        self._start(
            "Merge export",
            lambda r: actions.package(*values, r, layout),
        )

    def _run_package(self) -> None:
        values = (self.project_entry.get(), self.package_export.get(), "import")
        layout = user_settings.load_project_layout()
        self._start(
            "Package export",
            lambda r: actions.package(*values, r, layout),
        )

    def _run_design(self) -> None:
        values = (
            self.project_entry.get(),
            self.design_file.get(),
            self.design_sheet.get(),
            self.design_config.get(),
        )
        rules = user_settings.load_naming_rules()
        layout = user_settings.load_project_layout()
        self._start(
            "Create config from design document",
            lambda r: actions.design(*values, r, rules, layout),
        )

    def _start(self, title: str, job: Callable[[GuiReporter], actions.Result]) -> None:
        if self.running:
            return
        self._save_settings()
        self._set_running(True)
        self.job_title = title
        self.job_issues = []
        self.job_tables = []
        self.output_dir = None
        self.report_result = None
        self.report_button.grid_remove()
        self.open_button.grid_remove()
        self._show_tiles([])
        self._show_issues([])
        self._show_details([])
        self._select_result_tab("Log")
        self._log("info", f"── {title} ──")
        self.headline.configure(text=f"{title}…", text_color=("gray10", "gray90"))
        self.progress.set(0)
        self.progress_label.configure(text="")
        self.runner.start(job)

    def _set_running(self, running: bool) -> None:
        self.running = running
        for button in self.run_buttons:
            button.configure(state="disabled" if running else "normal")
