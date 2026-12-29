"""Secondary windows opened from the main GUI window."""

from collections.abc import Callable

import customtkinter as ctk

from intentional_py.gui import help_text
from intentional_py.gui.widgets import PAD, select_tab


class HelpWindow(ctk.CTkToplevel):
    """Explains the modes; hidden rather than destroyed when closed, and reused."""

    def __init__(self, master: ctk.CTk) -> None:
        super().__init__(master)
        self.title("Intentional help")
        self.geometry("760x600")
        self.protocol("WM_DELETE_WINDOW", self.withdraw)
        self.sections = ctk.CTkTabview(self)
        self.sections.pack(fill="both", expand=True, padx=10, pady=10)
        for name, text in help_text.SECTIONS.items():
            box = ctk.CTkTextbox(
                self.sections.add(name), wrap="word", font=ctk.CTkFont(size=13)
            )
            box.pack(fill="both", expand=True)
            box.insert("1.0", text)
            box.configure(state="disabled")

    def show(self, section: str) -> None:
        self.deiconify()
        select_tab(self.sections, section)
        # on Windows a new CTkToplevel can open behind its parent
        self.after(200, self.lift)
        self.focus()


class ConfirmationDialog(ctk.CTkToplevel):
    """Shows details for a decision; created once and reused for later jobs."""

    def __init__(self, master: ctk.CTk) -> None:
        super().__init__(master)
        self.withdraw()
        self.title("Duplicate phrases")
        self.geometry("620x440")
        self.minsize(440, 300)
        self.transient(master)
        self.protocol("WM_DELETE_WINDOW", lambda: self._answer(False))
        self.on_answer: Callable[[bool], None] | None = None
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self.question = ctk.CTkLabel(
            self, text="", anchor="w", font=ctk.CTkFont(weight="bold")
        )
        self.question.grid(row=0, column=0, sticky="ew", **PAD)
        self.details = ctk.CTkTextbox(self, wrap="word")
        self.details.grid(row=1, column=0, sticky="nsew", padx=10)
        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.grid(row=2, column=0, sticky="e", **PAD)
        ctk.CTkButton(
            buttons,
            text="Stop",
            width=90,
            fg_color="gray",
            command=lambda: self._answer(False),
        ).grid(row=0, column=0, padx=(0, 8))
        ctk.CTkButton(
            buttons,
            text="Continue",
            width=100,
            command=lambda: self._answer(True),
        ).grid(row=0, column=1)
        self.bind("<Escape>", lambda _event: self._answer(False))

    def show(
        self, question: str, details: list[str], on_answer: Callable[[bool], None]
    ) -> None:
        self.on_answer = on_answer
        self.question.configure(text=f"{question}?")
        self.details.configure(state="normal")
        self.details.delete("1.0", "end")
        self.details.insert("1.0", "\n".join(details))
        self.details.configure(state="disabled")
        self.update_idletasks()
        x = (
            self.master.winfo_rootx()
            + (self.master.winfo_width() - self.winfo_width()) // 2
        )
        y = (
            self.master.winfo_rooty()
            + (self.master.winfo_height() - self.winfo_height()) // 2
        )
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        self.deiconify()
        self.after(100, self.lift)
        self.grab_set()
        self.focus()

    def _answer(self, value: bool) -> None:
        on_answer, self.on_answer = self.on_answer, None
        if not on_answer:
            return
        self.grab_release()
        self.withdraw()
        on_answer(value)
