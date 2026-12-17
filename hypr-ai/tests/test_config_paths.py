import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import tools
import ui
from brain import HyprBrain, HyprlandGuard, RequestContext
from test_guard import with_home


def listed():
    out = tools.get_active_config_paths()
    hypr = os.path.expanduser("~/.config/hypr")
    sources = [l.strip()[2:].replace(hypr + "/", "") for l in out.splitlines() if l.strip().startswith("- ")]
    rules = [l.split(":", 1)[1].strip().replace(hypr + "/", "") for l in out.splitlines() if ">>> RULES FILE" in l]
    return out, sources, rules


@with_home({
    "hyprland.conf": "source = $HOME/.config/hypr/colors.conf  # colors\n",
    "colors.conf": "$accent = rgb(33ccff)\n",
})
def test_home_var_and_inline_comment():
    out, sources, _ = listed()
    assert sources == ["colors.conf"], out


@with_home({
    "hyprland.conf": "source = ~/.config/hypr/custom/*\n",
    "custom/binds.conf": "bind = SUPER, Q, exec, kitty\n",
    "custom/rules.conf": "# rules\n",
})
def test_glob_source():
    out, sources, rules = listed()
    assert sources == ["custom/binds.conf", "custom/rules.conf"], out
    assert rules == ["custom/rules.conf"], out


@with_home({
    "hyprland.conf": "source = ~/.config/hypr/a.conf\n",
    "a.conf": "source = b/inner.conf\n",
    "b/inner.conf": "source = ~/.config/hypr/b/windowrules.conf\n",
    "b/windowrules.conf": "# rules\n",
})
def test_nested_sources():
    out, sources, rules = listed()
    assert sources == ["a.conf", "b/inner.conf", "b/windowrules.conf"], out
    assert rules == ["b/windowrules.conf"], out


@with_home({
    "hyprland.conf": "source = ~/.config/hypr/a.conf\n",
    "a.conf": "source = ~/.config/hypr/a.conf\nsource = ~/.config/hypr/hyprland.conf\n",
})
def test_source_loop_terminates():
    out, sources, _ = listed()
    assert sources == ["a.conf"], out


@with_home({"hyprland.conf": "source = ~/.config/hypr/custom/rules.conf\n"})
def test_missing_rules_file_can_be_created():
    out, _, rules = listed()
    assert rules == ["custom/rules.conf"] and "mkdir" not in out, out

    guard = HyprlandGuard()
    guard.require_rule_syntax = True
    guard.record_tool("get_active_config_paths", {}, out)
    guard.record_tool("get_window_class", {"app_name": "kitty"}, "SUCCESS: kitty")

    brain = HyprBrain.__new__(HyprBrain)  # skip __init__, no model or index needed
    ctx = RequestContext(RequestContext.MODE_AGENT, RequestContext.DOMAIN_HYPRLAND)
    old = ui.confirm_action, tools.hypr_reload_and_check
    ui.confirm_action = lambda *a: "y"
    tools.hypr_reload_and_check = lambda: ""  # never reload the real Hyprland from tests
    try:
        path = "~/.config/hypr/custom/rules.conf"
        result = brain.call_local_tool("write_file", {"file_path": path, "content": "# rules\n"}, ctx, guard)
    finally:
        ui.confirm_action, tools.hypr_reload_and_check = old
    assert str(result).startswith("Successfully"), result
    assert os.path.exists(os.path.expanduser(path))


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
