import pytest

# the GUI needs tkinter, which some Linux Python builds don't include
tk = pytest.importorskip("tkinter")
pytest.importorskip("customtkinter")

from intentional_py.gui import app as gui_app


@pytest.fixture
def window(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    try:
        app = gui_app.App(tmp_path)
    except tk.TclError:
        pytest.skip("no display available for Tk")
    app.settings["check_updates"] = False
    yield app
    app._set_accent(
        "blue"
    )  # the theme is global, so don't leak the accent into other tests
    app.destroy()


def test_window_builds_every_tab(window):
    window.update()

    assert set(window.mode_tabs._tab_dict) == {
        "Build DD",
        "Build NL",
        "Validate",
        "Extract",
        "Create Config",
        "Compare",
        "Merge",
        "Package",
        "Settings",
    }


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_appearance_and_accent_switches_do_not_fail(window, mode):
    window._set_appearance_mode(mode)
    window._set_accent("green")
    window.update()

    assert window.settings["accent_color"] == "green"
