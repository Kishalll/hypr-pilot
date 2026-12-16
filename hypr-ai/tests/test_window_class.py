import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import tools


def fake(active=None, clients=(), desktops=None):
    """Run the test with fake hyprctl output and .desktop files in a temp dir."""
    def deco(fn):
        def wrapper():
            old_json, old_dirs = tools._hyprctl_json, tools._DESKTOP_DIRS
            with tempfile.TemporaryDirectory() as d:
                for name, text in (desktops or {}).items():
                    with open(os.path.join(d, name), "w") as f:
                        f.write(text)
                tools._hyprctl_json = lambda what: {"activewindow": active, "clients": list(clients)}[what]
                tools._DESKTOP_DIRS = [d]
                try:
                    fn()
                finally:
                    tools._hyprctl_json, tools._DESKTOP_DIRS = old_json, old_dirs
        wrapper.__name__ = fn.__name__
        return wrapper
    return deco


@fake(clients=[{"class": "firefox", "title": "Claude Code - Mozilla Firefox"}])
def test_title_match_is_only_a_hint():
    out = tools.get_window_class("code")
    assert out.startswith("POSSIBLE MATCH") and "firefox" in out, out


@fake(clients=[{"class": "Code", "title": "main.py"}])
def test_running_class_is_success():
    assert tools.get_window_class("code") == "SUCCESS: Exact running class match found: 'Code'"


@fake(active={"class": "steam"}, clients=[{"class": "steam"}, {"class": "kitty"}])
def test_steam_is_not_a_terminal():
    assert tools.get_window_class("terminal") == "SUCCESS: Detected running terminal class 'kitty'"


@fake(active={"class": "kitty"}, clients=[{"class": "kitty"}, {"class": "Alacritty"}])
def test_active_terminal_wins():
    assert tools.get_window_class("my terminal") == "SUCCESS: Active window class detected as 'kitty'"


@fake(active={"class": "firefox"}, clients=[{"class": "kitty"}, {"class": "com.mitchellh.ghostty"}])
def test_several_terminals_ask_user():
    out = tools.get_window_class("terminal")
    assert "Several terminals" in out and "'kitty'" in out and "ghostty" in out, out
    assert not out.startswith("SUCCESS"), out


def test_terminal_class_parts():
    for cls in ("kitty", "Alacritty", "org.gnome.Terminal", "com.mitchellh.ghostty", "st-256color", "org.wezfurlong.wezterm"):
        assert tools._is_terminal_class(cls), cls
    for cls in ("steam", "gnome-system-monitor", "firefox", "obsidian", "", None):
        assert not tools._is_terminal_class(cls), cls


@fake(desktops={"pavucontrol.desktop": "[Desktop Entry]\nName=Volume Control\nExec=pavucontrol\nStartupWMClass=org.pulseaudio.pavucontrol\n"})
def test_desktop_startup_class_is_success():
    out = tools.get_window_class("pavucontrol")
    assert out == "SUCCESS: Found in desktop file. The exact class is 'org.pulseaudio.pavucontrol'", out


@fake(desktops={"org.mozilla.firefox.desktop": "[Desktop Entry]\nName=Firefox\nExec=firefox %u\n"})
def test_desktop_filename_is_only_a_guess():
    out = tools.get_window_class("firefox")
    assert out.startswith("GUESS") and "org.mozilla.firefox" in out, out


@fake(desktops={
    "com.anthropic.Claude.desktop": "[Desktop Entry]\nName=Claude Code\nExec=/opt/claude/claude\nStartupWMClass=com.anthropic.Claude\n",
    "code.desktop": "[Desktop Entry]\nName=Visual Studio Code\nExec=/usr/bin/code %F\nStartupWMClass=Code\n",
})
def test_desktop_needs_exact_match():
    assert tools.get_window_class("code") == "SUCCESS: Found in desktop file. The exact class is 'Code'"
    assert tools.get_window_class("claude").endswith("'com.anthropic.Claude'")
    assert tools.get_window_class("studio").startswith("Could not find")


@fake()
def test_empty_and_unknown():
    assert tools.get_window_class("").startswith("Error")
    assert tools.get_window_class("nosuchapp").startswith("Could not find")


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
