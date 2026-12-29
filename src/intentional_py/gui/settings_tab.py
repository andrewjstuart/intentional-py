"""The Settings tab: project-wide settings saved to the user's profile.

``SettingsTabMixin`` is mixed into ``gui.app.App`` and uses the widget helpers and
the task tab widgets that ``App`` and ``TaskTabsMixin`` provide.
"""

from tkinter import messagebox

import customtkinter as ctk

from intentional_py import exceptions, user_settings
from intentional_py.gui import theme
from intentional_py.models import (
    LanguageSettings,
    NamingRules,
    NlDefaults,
    ProjectLayout,
)

PROJECT_LAYOUT_FIELDS = (
    ("training_phrases_dir", "Training phrases folder"),
    ("intents_dir", "Intents output folder"),
    ("nl_subfolder", "NL phrases subfolder"),
    ("dd_config", "Directed dialog config file"),
    ("nl_config", "Natural language config file"),
)


class SettingsTabMixin:
    def _build_settings_tab(self, tab: ctk.CTkFrame) -> None:
        """Project-wide settings, not specific to any one task (see NamingRules and
        ProjectLayout in models.py). Saved to the user's profile (user_settings.py),
        so a change here applies to every project, on the CLI and the GUI, until
        changed again.
        """
        tab.grid_rowconfigure(0, weight=1)
        # an explicit fg_color, not "transparent": CTkScrollableFrame children don't
        # otherwise pick up an appearance mode switch after the Settings tab is built
        card = theme.card_fg_color()
        frame = ctk.CTkScrollableFrame(tab, fg_color=card)
        frame.grid(row=0, column=0, columnspan=3, sticky="nsew")
        frame.grid_columnconfigure(1, weight=1)

        row = 0
        ctk.CTkLabel(
            frame, text="Naming rules", font=ctk.CTkFont(weight="bold"), fg_color=card
        ).grid(row=row, column=0, columnspan=2, sticky="w", padx=10, pady=(10, 0))
        row += 1
        self.settings_intent_chars = self._entry_row(
            frame, row, "Forbidden in an intent name (error)", "", fg_color=card
        )
        row += 1
        self.settings_context_chars = self._entry_row(
            frame, row, "Discouraged in a context (warning)", "", fg_color=card
        )
        row += 1
        ctk.CTkButton(
            frame,
            text="Reset to defaults",
            width=140,
            fg_color="gray",
            command=self._reset_naming_rules,
        ).grid(row=row, column=1, sticky="w", padx=10, pady=(0, 10))
        row += 1

        ctk.CTkLabel(
            frame, text="Project layout", font=ctk.CTkFont(weight="bold"), fg_color=card
        ).grid(row=row, column=0, columnspan=2, sticky="w", padx=10, pady=(10, 0))
        row += 1
        self.settings_layout_entries: dict[str, ctk.CTkEntry] = {}
        for field, label in PROJECT_LAYOUT_FIELDS:
            self.settings_layout_entries[field] = self._entry_row(
                frame, row, label, "", fg_color=card
            )
            row += 1
        ctk.CTkButton(
            frame,
            text="Reset to defaults",
            width=140,
            fg_color="gray",
            command=self._reset_project_layout,
        ).grid(row=row, column=1, sticky="w", padx=10, pady=(0, 10))
        row += 1

        ctk.CTkLabel(
            frame, text="NL defaults", font=ctk.CTkFont(weight="bold"), fg_color=card
        ).grid(row=row, column=0, columnspan=2, sticky="w", padx=10, pady=(10, 0))
        row += 1
        self.settings_nl_context = self._entry_row(
            frame, row, "Context prefilled for Build NL", "", fg_color=card
        )
        row += 1
        ctk.CTkButton(
            frame,
            text="Reset to defaults",
            width=140,
            fg_color="gray",
            command=self._reset_nl_defaults,
        ).grid(row=row, column=1, sticky="w", padx=10, pady=(0, 10))
        row += 1

        ctk.CTkLabel(
            frame,
            text="Supported languages",
            font=ctk.CTkFont(weight="bold"),
            fg_color=card,
        ).grid(row=row, column=0, columnspan=2, sticky="w", padx=10, pady=(10, 0))
        row += 1
        self._hint(
            frame,
            row,
            "One 'code=Name' per line, e.g. 'de=German'. Not a Dialogflow requirement - "
            "just which languages this tool validates and builds. English ('en') is "
            "the default, Spanish ('es') the next most common - see Dialogflow's "
            "language reference (cloud.google.com/dialogflow/es/docs/reference/language) "
            "for every language and code it supports.",
            fg_color=card,
        )
        row += 1
        self.settings_languages_box = ctk.CTkTextbox(frame, height=140)
        self.settings_languages_box.grid(
            row=row, column=1, columnspan=2, sticky="ew", padx=10, pady=(0, 6)
        )
        row += 1
        self.settings_default_language = self._entry_row(
            frame, row, "Default language code", "", fg_color=card
        )
        row += 1
        ctk.CTkButton(
            frame,
            text="Reset to defaults",
            width=140,
            fg_color="gray",
            command=self._reset_language_settings,
        ).grid(row=row, column=1, sticky="w", padx=10, pady=(0, 10))
        row += 1

        self._hint(
            frame,
            row,
            "Applies to every project, on the CLI and the GUI, until changed again.",
            fg_color=card,
        )
        row += 1
        ctk.CTkButton(
            frame, text="Save settings", command=self._save_project_settings
        ).grid(row=row, column=1, sticky="w", padx=10, pady=(6, 10))

        self._load_settings_tab()

    def _load_settings_tab(self) -> None:
        rules = user_settings.load_naming_rules()
        self.settings_intent_chars.delete(0, "end")
        self.settings_intent_chars.insert(0, rules.intent_forbidden_chars)
        self.settings_context_chars.delete(0, "end")
        self.settings_context_chars.insert(0, rules.context_discouraged_chars)
        self._fill_project_layout_entries(user_settings.load_project_layout())
        self._fill_nl_defaults_entry(user_settings.load_nl_defaults())
        self._fill_language_settings(user_settings.load_language_settings())

    def _fill_project_layout_entries(self, layout: ProjectLayout) -> None:
        for field, _label in PROJECT_LAYOUT_FIELDS:
            entry = self.settings_layout_entries[field]
            entry.delete(0, "end")
            entry.insert(0, getattr(layout, field))

    def _fill_nl_defaults_entry(self, nl_defaults: NlDefaults) -> None:
        self.settings_nl_context.delete(0, "end")
        self.settings_nl_context.insert(0, nl_defaults.context)

    def _fill_language_settings(self, language_settings: LanguageSettings) -> None:
        lines = "\n".join(
            f"{code}={name}"
            for code, name in sorted(language_settings.languages.items())
        )
        self.settings_languages_box.delete("1.0", "end")
        self.settings_languages_box.insert("1.0", lines)
        self.settings_default_language.delete(0, "end")
        self.settings_default_language.insert(0, language_settings.default_language)

    def _reset_naming_rules(self) -> None:
        defaults = NamingRules()
        self.settings_intent_chars.delete(0, "end")
        self.settings_intent_chars.insert(0, defaults.intent_forbidden_chars)
        self.settings_context_chars.delete(0, "end")
        self.settings_context_chars.insert(0, defaults.context_discouraged_chars)

    def _reset_project_layout(self) -> None:
        self._fill_project_layout_entries(ProjectLayout())

    def _reset_nl_defaults(self) -> None:
        self._fill_nl_defaults_entry(NlDefaults())

    def _reset_language_settings(self) -> None:
        self._fill_language_settings(LanguageSettings())

    def _parse_language_settings(self) -> LanguageSettings:
        languages: dict[str, str] = {}
        text = self.settings_languages_box.get("1.0", "end").strip()
        for line_number, line in enumerate(text.splitlines(), start=1):
            line = line.strip()
            if not line:
                continue
            code, has_name, name = line.partition("=")
            code, name = code.strip().lower(), name.strip()
            if not code or not has_name or not name:
                raise exceptions.ConfigurationError(
                    f"Line {line_number}: expected 'code=Name', found '{line}'."
                )
            languages[code] = name
        if not languages:
            raise exceptions.ConfigurationError("At least one language is required.")
        default_language = self.settings_default_language.get().strip().lower()
        if default_language not in languages:
            raise exceptions.ConfigurationError(
                f"Default language '{default_language}' is not in the list above."
            )
        return LanguageSettings(languages=languages, default_language=default_language)

    def _save_project_settings(self) -> None:
        rules = NamingRules(
            intent_forbidden_chars=self.settings_intent_chars.get(),
            context_discouraged_chars=self.settings_context_chars.get(),
        )
        layout = ProjectLayout(
            **{
                field: self.settings_layout_entries[field].get()
                for field, _label in PROJECT_LAYOUT_FIELDS
            }
        )
        nl_defaults = NlDefaults(context=self.settings_nl_context.get())
        try:
            language_settings = self._parse_language_settings()
        except exceptions.IntentionalException as error:
            messagebox.showerror("Intentional", str(error), parent=self)
            return
        user_settings.save_naming_rules(rules)
        user_settings.save_project_layout(layout)
        user_settings.save_nl_defaults(nl_defaults)
        user_settings.save_language_settings(language_settings)
        self.project_layout_snapshot = layout
        self.nl_defaults_snapshot = nl_defaults
        self.language_settings_snapshot = language_settings
        self._refresh_layout_placeholders()
        self.xl_language.configure(values=list(language_settings.languages))
        messagebox.showinfo("Intentional", "Settings saved.", parent=self)

    def _refresh_layout_placeholders(self) -> None:
        # the config/context fields only show these as placeholders (a blank field falls
        # back to the saved value when a job runs), so update them here to match once saved
        layout = self.project_layout_snapshot
        self.dd_config.configure(placeholder_text=layout.dd_config)
        self.nl_config.configure(placeholder_text=layout.nl_config)
        self.design_config.configure(placeholder_text=layout.dd_config)
        self.compare_config.configure(
            placeholder_text=f"Blank uses {layout.dd_config} (DD) or {layout.nl_config} (NL)"
        )
        self.nl_context.configure(placeholder_text=self.nl_defaults_snapshot.context)
