import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import tools
import ui
from brain import HyprBrain
from test_guard import with_home

RULES = "~/.config/hypr/custom/rules.conf"
SETUP = {"hyprland.conf": "source = ~/.config/hypr/custom/rules.conf\n", "custom/rules.conf": "old\n"}


def call(name, args, errors=""):
    """Run a tool the way the agent does, with confirm=yes and a fake Hyprland reload."""
    reloads = []
    old = ui.confirm_action, tools.hypr_reload_and_check
    ui.confirm_action = lambda *a: "y"
    tools.hypr_reload_and_check = lambda: reloads.append(1) or errors
    try:
        brain = HyprBrain.__new__(HyprBrain)
        return str(brain.call_local_tool(name, args)), len(reloads)
    finally:
        ui.confirm_action, tools.hypr_reload_and_check = old


def backup_path(result):
    return result.split("Backup of the previous version: ")[1].splitlines()[0]


@with_home(SETUP)
def test_backup_keeps_original():
    result, reloads = call("append_file", {"file_path": RULES, "content": "# new"})
    assert result.startswith("Successfully") and reloads == 1, result
    bak = backup_path(result)
    assert bak.startswith(os.path.expanduser("~/.cache/hypr-pilot/backups/custom/rules.conf."))
    assert open(bak).read() == "old\n"
    assert open(os.path.expanduser(RULES)).read() == "old\n\n# new"


@with_home(SETUP)
def test_quick_second_write_gets_its_own_backup():
    first, _ = call("append_file", {"file_path": RULES, "content": "# a"})
    second, _ = call("append_file", {"file_path": RULES, "content": "# b"})
    assert backup_path(first) != backup_path(second)
    assert open(backup_path(first)).read() == "old\n"


@with_home(SETUP)
def test_no_backup_or_reload_outside_hypr():
    notes = os.path.expanduser("~/notes.txt")
    open(notes, "w").write("x\n")
    result, reloads = call("append_file", {"file_path": notes, "content": "y"})
    assert "Backup" not in result and reloads == 0, result
    assert not os.path.exists(os.path.expanduser("~/.cache/hypr-pilot"))


@with_home(SETUP)
def test_config_errors_reported():
    result, _ = call("append_file", {"file_path": RULES, "content": "bad line"},
                     errors="Config error in file custom/rules.conf at line 3: invalid field")
    assert "Hyprland reports config errors" in result and "line 3" in result and "restore the backup" in result, result


@with_home(SETUP)
def test_validate_hypr_conf_uses_hyprland():
    old = tools.hypr_reload_and_check
    try:
        tools.hypr_reload_and_check = lambda: ""
        assert "✓" in tools.validate_file(RULES)
        tools.hypr_reload_and_check = lambda: "line 1: oops"
        out = tools.validate_file(RULES)
        assert "✗" in out and "oops" in out, out
    finally:
        tools.hypr_reload_and_check = old


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
