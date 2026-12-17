import contextlib
import io
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import tools
import ui
from brain import HyprBrain
from test_guard import with_home


def shown(name, args, reload_errors=""):
    """What the user sees after a tool runs (confirm=yes, fake Hyprland reload)."""
    old = ui.confirm_action, tools.hypr_reload_and_check
    ui.confirm_action = lambda *a: "y"
    tools.hypr_reload_and_check = lambda: reload_errors
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            HyprBrain.__new__(HyprBrain).call_local_tool(name, args)
    finally:
        ui.confirm_action, tools.hypr_reload_and_check = old
    return out.getvalue()


def test_error_result_shows_failure():
    out = shown("read_file", {"file_path": "/nonexistent/x.conf"})
    assert "✗" in out and "Error reading file" in out and "Done" not in out, out


def test_success_shows_done():
    with tempfile.TemporaryDirectory() as d:
        assert "✓  Done" in shown("list_directory", {"dir_path": d})


@with_home({"hyprland.conf": "# main\n"})
def test_hypr_write_with_config_errors_warns():
    out = shown("append_file", {"file_path": "~/.config/hypr/hyprland.conf", "content": "bad"}, "line 2: oops")
    assert "Saved, but Hyprland reports config errors" in out and "Done" not in out, out


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
