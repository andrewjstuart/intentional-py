"""The task tabs (Build DD/NL, Extract, Validate, Create Config, Compare, Merge, Package).

``TaskTabsMixin`` is mixed into ``gui.app.App``; its methods only create the widgets
and rely on the widget helpers and ``_run_…`` methods that ``App`` and ``JobsMixin``
provide.
"""

import customtkinter as ctk

from intentional_py.gui.widgets import PAD

EXCEL_TYPES = [("Excel files", "*.xlsb *.xlsm *.xlsx"), ("All files", "*.*")]
CONFIG_TYPES = [("Config files", "*.cfg"), ("All files", "*.*")]
ZIP_TYPES = [("Agent export", "*.zip"), ("All files", "*.*")]
# Build DD/NL's optional in-step merge, matching the CLI/web's Merge ("restore")
# vs Package ("import") split - None leaves the export field's file (if any) unused.
PACKAGE_CHOICES: dict[str, str | None] = {
    "None": None,
    "Merge (restore - complete)": "restore",
    "Zip (import - partial)": "import",
}


class TaskTabsMixin:
    def _build_dd_tab(self, tab: ctk.CTkFrame) -> None:
        self.dd_config = self._file_row(
            tab, 0, "Config file", self.project_layout_snapshot.dd_config, CONFIG_TYPES
        )
        self.dd_export = self._file_row(
            tab,
            1,
            "Agent export (optional)",
            "Zip to also merge this build into, in the same step",
            ZIP_TYPES,
        )
        options = ctk.CTkFrame(tab, fg_color="transparent")
        options.grid(row=2, column=1, sticky="w")
        ctk.CTkLabel(options, text="Package").grid(row=0, column=0, **PAD)
        self.dd_package_choice = ctk.CTkOptionMenu(
            options, values=list(PACKAGE_CHOICES), width=200
        )
        self.dd_package_choice.grid(row=0, column=1, **PAD)
        self._hint(
            tab,
            3,
            "Builds directed dialog intents from a config file using Training Phrases and "
            "writes them to the intents folder. Runs the same checks as Validate first. "
            "Training phrases are read from, and intents written to, the config file's folder.",
        )
        self._clean_checkbox(tab, 4)
        self._run_button(
            tab, 5, "Build Intents", self._run_dd, edit=(self.dd_config, "DD")
        )

    def _build_nl_tab(self, tab: ctk.CTkFrame) -> None:
        self.nl_config = self._file_row(
            tab, 0, "Config file", self.project_layout_snapshot.nl_config, CONFIG_TYPES
        )
        self.nl_vertical = self._entry_row(tab, 1, "Vertical prefix", "e.g. RTL")
        self.nl_context = self._entry_row(
            tab, 2, "Context", self.nl_defaults_snapshot.context
        )
        self.nl_export = self._file_row(
            tab,
            3,
            "Agent export (optional)",
            "Zip to also merge this build into, in the same step",
            ZIP_TYPES,
        )

        options = ctk.CTkFrame(tab, fg_color="transparent")
        options.grid(row=4, column=1, sticky="w")
        self.nl_reuse = ctk.CTkCheckBox(options, text="Reuse existing config")
        self.nl_reuse.grid(row=0, column=0, **PAD)
        self.nl_lowercase = ctk.CTkCheckBox(options, text="Lowercase actions")
        self.nl_lowercase.grid(row=0, column=1, **PAD)
        ctk.CTkCheckBox(
            options, text="Clear the intents folder first", variable=self.clean_var
        ).grid(row=0, column=2, **PAD)
        style_row = ctk.CTkFrame(tab, fg_color="transparent")
        style_row.grid(row=5, column=1, sticky="w")
        ctk.CTkLabel(style_row, text="Package").grid(row=0, column=0, **PAD)
        self.nl_package_choice = ctk.CTkOptionMenu(
            style_row, values=list(PACKAGE_CHOICES), width=200
        )
        self.nl_package_choice.grid(row=0, column=1, **PAD)
        self._hint(
            tab,
            6,
            "Builds natural language intents from your Training Phrases NL folder and "
            "writes them to the intents folder. Runs the same checks as Validate first.",
        )
        self._run_button(
            tab, 7, "Build Intents", self._run_nl, edit=(self.nl_config, "NL")
        )

    def _build_extract_tab(self, tab: ctk.CTkFrame) -> None:
        self.xl_file = self._file_row(tab, 0, "Excel file", "", EXCEL_TYPES)

        options = ctk.CTkFrame(tab, fg_color="transparent")
        options.grid(row=1, column=1, sticky="w")
        ctk.CTkLabel(options, text="Mode").grid(row=0, column=0, **PAD)
        self.xl_mode = ctk.CTkOptionMenu(options, values=["NL", "DD"], width=90)
        self.xl_mode.grid(row=0, column=1, **PAD)
        ctk.CTkLabel(options, text="Language").grid(row=0, column=2, **PAD)
        self.xl_language = ctk.CTkOptionMenu(
            options, values=list(self.language_settings_snapshot.languages), width=90
        )
        self.xl_language.grid(row=0, column=3, **PAD)

        self._hint(
            tab,
            2,
            "Pulls phrases out of an Excel workbook into text files Build NL/DD can read, "
            "replacing what's already there (the old phrases are backed up first). "
            "More languages than these can be added on the Settings tab.",
        )
        self._run_button(tab, 3, "Extract phrases", self._run_extract)

    def _build_validate_tab(self, tab: ctk.CTkFrame) -> None:
        self.val_config = self._file_row(
            tab,
            0,
            "Config file",
            "Leave blank to check the standard config files",
            CONFIG_TYPES,
        )
        self._hint(
            tab,
            1,
            "Checks the supplied config file and folder structure for possible issues, "
            "without writing anything. Also done automatically as part of both build tasks.",
        )
        self._run_button(tab, 2, "Validate", self._run_validate)

    def _build_compare_tab(self, tab: ctk.CTkFrame) -> None:
        ctk.CTkLabel(tab, text="Agent export").grid(row=0, column=0, sticky="w", **PAD)
        self.export_entry = ctk.CTkEntry(
            tab,
            placeholder_text="Export zip, unzipped export folder, or intents folder",
        )
        self.export_entry.grid(row=0, column=1, sticky="ew", **PAD)
        browse = ctk.CTkFrame(tab, fg_color="transparent")
        browse.grid(row=0, column=2, **PAD)
        ctk.CTkButton(
            browse,
            text="Zip…",
            width=60,
            command=lambda: self._browse_file(
                self.export_entry, "Agent export", ZIP_TYPES
            ),
        ).grid(row=0, column=0, padx=(0, 4))
        ctk.CTkButton(
            browse, text="Folder…", width=60, command=self._browse_export_folder
        ).grid(row=0, column=1)

        options = ctk.CTkFrame(tab, fg_color="transparent")
        options.grid(row=1, column=1, sticky="w")
        ctk.CTkLabel(options, text="Mode").grid(row=0, column=0, **PAD)
        self.compare_mode = ctk.CTkOptionMenu(options, values=["DD", "NL"], width=90)
        self.compare_mode.grid(row=0, column=1, **PAD)
        self.compare_config = self._file_row(
            tab,
            2,
            "Config file",
            f"Blank uses {self.project_layout_snapshot.dd_config} (DD) or "
            f"{self.project_layout_snapshot.nl_config} (NL)",
            CONFIG_TYPES,
        )
        self._hint(
            tab,
            3,
            "Shows what a build would add or change in a Dialogflow agent export, without "
            "writing or downloading anything. Needs access to a current export of the agent. "
            "See the Merge and Package tabs to take the intents already built and merge them "
            "into a copy of this same export, instead of adding and removing intents by hand.",
        )
        self._run_button(tab, 4, "Compare", self._run_compare)

    def _build_merge_tab(self, tab: ctk.CTkFrame) -> None:
        self.merge_export = self._file_row(tab, 0, "Agent export", "", ZIP_TYPES)
        self._hint(
            tab,
            1,
            "Takes the intents already built and produces a complete copy of an agent "
            "export, for Dialogflow's Restore action. Build Intents first if the folder "
            "needs updating. The export itself is never modified.",
        )
        self._run_button(tab, 2, "Merge", self._run_merge)

    def _build_package_tab(self, tab: ctk.CTkFrame) -> None:
        self.package_export = self._file_row(tab, 0, "Agent export", "", ZIP_TYPES)
        self._hint(
            tab,
            1,
            "Takes the intents already built and produces a partial copy of just the "
            "new/changed intents, for Dialogflow's Import action. Build Intents first if "
            "the folder needs updating. The export itself is never modified.",
        )
        self._run_button(tab, 2, "Package", self._run_package)

    def _build_design_tab(self, tab: ctk.CTkFrame) -> None:
        self.design_file = self._file_row(tab, 0, "Design document", "", EXCEL_TYPES)
        self.design_sheet = self._entry_row(
            tab, 1, "Sheet", "Blank uses the first sheet with an Intent header row"
        )
        self.design_config = self._file_row(
            tab,
            2,
            "Config to write",
            self.project_layout_snapshot.dd_config,
            CONFIG_TYPES,
        )
        self._hint(
            tab,
            3,
            "Creates a config file from an Excel design document, so you don't copy rows "
            "by hand. Review it, then run Build Intents (DD) directly. Machine Learning: "
            "TRUE (or blank) keeps it on; FALSE turns it off. An existing config is backed "
            "up before it is replaced.",
        )
        self._run_button(
            tab, 4, "Create Config", self._run_design, edit=(self.design_config, "DD")
        )
