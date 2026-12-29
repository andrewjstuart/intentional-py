"""Colors, icons and the CustomTkinter theme for the GUI window."""

import sys
import tkinter as tk
from importlib.resources import as_file, files

import customtkinter as ctk

# Accent presets: the same hex values as the web version's picker (plus a
# derived darkest shade for CTkOptionMenu's hover color, which the web CSS
# doesn't need) - keeps the GUI, web, and the app icon's accent system looking
# like one brand rather than three independently-tuned palettes. Each shade is
# a (light appearance, dark appearance) pair. "blue" is the default.
ACCENT_PRESETS: dict[str, dict[str, tuple[str, str]]] = {
    "blue": {
        "base": ("#1F6AA5", "#4098D7"),
        "mid": ("#185480", "#5BABE6"),
        "dark": ("#134264", "#4785B3"),
    },
    "orange": {
        "base": ("#C2410C", "#FB923C"),
        "mid": ("#9A3412", "#F97316"),
        "dark": ("#78290E", "#C25A11"),
    },
    "green": {
        "base": ("#16A34A", "#4ADE80"),
        "mid": ("#15803D", "#22C55E"),
        "dark": ("#106430", "#1B9A49"),
    },
    "red": {
        "base": ("#DC2626", "#F87171"),
        "mid": ("#B91C1C", "#EF4444"),
        "dark": ("#901616", "#BA3535"),
    },
    "purple": {
        "base": ("#7C3AED", "#A78BFA"),
        "mid": ("#6D28D9", "#8B5CF6"),
        "dark": ("#551FA9", "#6C48C0"),
    },
    "teal": {
        "base": ("#0D9488", "#2DD4BF"),
        "mid": ("#0F766E", "#14B8A6"),
        "dark": ("#0C5C56", "#109081"),
    },
    "pink": {
        "base": ("#DB2777", "#F472B6"),
        "mid": ("#BE185D", "#EC4899"),
        "dark": ("#941349", "#B83877"),
    },
    "gray": {
        "base": ("#4B5563", "#9CA3AF"),
        "mid": ("#374151", "#6B7280"),
        "dark": ("#2B333F", "#535964"),
    },
}
ACCENT_LABELS = [
    ("Blue (default)", "blue"),
    ("Orange", "orange"),
    ("Green", "green"),
    ("Red", "red"),
    ("Purple", "purple"),
    ("Teal", "teal"),
    ("Pink", "pink"),
    ("Gray", "gray"),
]
# Theme keys/fields driven by the accent preset, and which shade feeds each one.
ACCENT_THEME_FIELDS = (
    ("CTkButton", "fg_color", "base"),
    ("CTkButton", "hover_color", "mid"),
    ("CTkCheckBox", "fg_color", "base"),
    ("CTkCheckBox", "hover_color", "mid"),
    ("CTkOptionMenu", "fg_color", "base"),
    ("CTkOptionMenu", "button_color", "mid"),
    ("CTkOptionMenu", "button_hover_color", "dark"),
    ("CTkProgressBar", "progress_color", "base"),
)
# Widget classes whose colors come from the accent preset, keyed by theme.json name.
ACCENT_WIDGET_TYPES = {
    "CTkButton": ctk.CTkButton,
    "CTkCheckBox": ctk.CTkCheckBox,
    "CTkOptionMenu": ctk.CTkOptionMenu,
    "CTkProgressBar": ctk.CTkProgressBar,
}


def window_icon(window: ctk.CTk) -> tk.PhotoImage | None:
    """Sets the taskbar/title-bar icon; returns the PhotoImage (the caller must
    keep a reference, or Tk drops it) or None if it can't be found, so the window
    still opens. Static (not accent-driven): a window/taskbar icon that changed
    color while open would be an odd surprise, unlike the in-page logo on the web
    version.

    On Windows, CTk schedules its own default-icon override shortly after startup
    unless ``iconbitmap`` was already called (see CTk's _windows_set_titlebar_icon
    in customtkinter's ctk_tk.py), which otherwise replaces our icon in the
    taskbar/title bar with CustomTkinter's blue logo; calling it here first with
    our own .ico avoids that."""
    icon_image: tk.PhotoImage | None = None
    try:
        with as_file(files("intentional_py.gui") / "icon.png") as icon_path:
            icon_image = tk.PhotoImage(file=str(icon_path))
            window.iconphoto(True, icon_image)
    except (FileNotFoundError, tk.TclError):
        pass
    if sys.platform.startswith("win"):
        try:
            with as_file(files("intentional_py.gui") / "icon.ico") as ico_path:
                window.iconbitmap(default=str(ico_path))
        except (FileNotFoundError, tk.TclError):
            pass
    return icon_image


def header_logo_image() -> tk.PhotoImage | None:
    """A small copy of the window icon for the in-window heading, matching the
    logo next to the "Intentional" title on the web version."""
    try:
        with as_file(files("intentional_py.gui") / "icon.png") as icon_path:
            full = tk.PhotoImage(file=str(icon_path))
    except (FileNotFoundError, tk.TclError):
        return None
    factor = max(1, full.width() // 32)
    return full.subsample(factor, factor)


def apply_theme() -> None:
    """The card-styled color theme (rounded, bordered frames); falls back to the
    CustomTkinter default blue theme if the file can't be found."""
    try:
        with as_file(files("intentional_py.gui") / "theme.json") as theme_path:
            ctk.set_default_color_theme(str(theme_path))
    except FileNotFoundError:
        pass


def apply_accent_theme(name: str) -> dict[str, dict[str, list]]:
    """Writes the accent preset into ThemeManager.theme (new widgets pick it up
    automatically) and returns a snapshot of the previous values, keyed the same
    way, so already-built widgets using the old default can be found and updated."""
    accent = ACCENT_PRESETS.get(name, ACCENT_PRESETS["blue"])
    theme = ctk.ThemeManager.theme
    previous: dict[str, dict[str, list]] = {}
    for widget_key, field, shade in ACCENT_THEME_FIELDS:
        previous.setdefault(widget_key, {})[field] = list(theme[widget_key][field])
        theme[widget_key][field] = list(accent[shade])
    return previous


def card_fg_color() -> tuple:
    """A card's own background: labels inside a CTkScrollableFrame need this given
    explicitly rather than "transparent", which does not track an appearance mode
    switch there (a CustomTkinter limitation)."""
    return tuple(ctk.ThemeManager.theme["CTkFrame"]["fg_color"])
