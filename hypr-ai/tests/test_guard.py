import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import tools
from brain import HyprlandGuard, needs_rule_guard

RULE = {
    "rule_type": "windowrule", "effect": "float", "effect_args": "on",
    "matches": "match:class ^(kitty)$",
}


def with_home(files):
    """Run the test with HOME pointing at a temp dir holding the given ~/.config/hypr files."""
    def deco(fn):
        def wrapper():
            old = os.environ["HOME"]
            with tempfile.TemporaryDirectory() as home:
                hypr = os.path.join(home, ".config", "hypr")
                os.makedirs(hypr)
                for name, text in files.items():
                    os.makedirs(os.path.dirname(os.path.join(hypr, name)), exist_ok=True)
                    with open(os.path.join(hypr, name), "w") as f:
                        f.write(text)
                os.environ["HOME"] = home
                try:
                    fn()
                finally:
                    os.environ["HOME"] = old
        wrapper.__name__ = fn.__name__
        return wrapper
    return deco


def discovered_guard():
    g = HyprlandGuard()
    g.require_rule_syntax = True
    g.record_tool("get_active_config_paths", {}, tools.get_active_config_paths())
    g.record_tool("get_window_class", {"app_name": "kitty"}, "SUCCESS: kitty")
    return g


def read(g, path):
    g.record_tool("read_file", {"file_path": path}, tools.read_file(path))


@with_home({"hyprland.conf": "general {\n}\n"})
def test_single_file_setup_can_write():
    g = discovered_guard()
    path = "~/.config/hypr/hyprland.conf"
    assert g.check_write("upsert_hypr_rule", {"file_path": path, **RULE}) is not None  # not read yet
    read(g, path)
    assert g.check_write("upsert_hypr_rule", {"file_path": path, **RULE}) is None


@with_home({
    "hyprland.conf": "source = ~/.config/hypr/rules.conf\n",
    "rules.conf": "# rules\n",
})
def test_separate_rules_file_still_enforced():
    g = discovered_guard()
    read(g, "~/.config/hypr/rules.conf")
    assert g.check_write("upsert_hypr_rule", {"file_path": "~/.config/hypr/rules.conf", **RULE}) is None
    blocked = g.check_write("upsert_hypr_rule", {"file_path": "~/.config/hypr/hyprland.conf", **RULE})
    assert blocked and "only the discovered rules file" in blocked, blocked


SPLIT_SETUP = {
    "hyprland.conf": "source = ~/.config/hypr/keybinds.conf\nsource = ~/.config/hypr/rules.conf\n",
    "keybinds.conf": "bind = SUPER, Q, exec, kitty\n",
    "rules.conf": "# rules\n",
    "other.conf": "# not sourced\n",
}
BIND = {"content": "bind = SUPER, T, exec, kitty"}


@with_home(SPLIT_SETUP)
def test_keybind_edit_needs_read_then_allowed():
    g = HyprlandGuard()  # no strict rule mode for keybinds
    g.record_tool("get_active_config_paths", {}, tools.get_active_config_paths())
    path = "~/.config/hypr/keybinds.conf"
    blocked = g.check_write("append_file", {"file_path": path, **BIND})
    assert blocked and "read_file" in blocked, blocked
    read(g, path)
    assert g.check_write("append_file", {"file_path": path, **BIND}) is None


@with_home(SPLIT_SETUP)
def test_unsourced_file_blocked():
    g = HyprlandGuard()
    g.record_tool("get_active_config_paths", {}, tools.get_active_config_paths())
    read(g, "~/.config/hypr/other.conf")
    blocked = g.check_write("append_file", {"file_path": "~/.config/hypr/other.conf", **BIND})
    assert blocked and "sources" in blocked, blocked


@with_home(SPLIT_SETUP)
def test_rule_upsert_still_rules_file_only():
    g = HyprlandGuard()  # even without strict mode, upsert goes to the rules file only
    g.record_tool("get_active_config_paths", {}, tools.get_active_config_paths())
    g.record_tool("get_window_class", {"app_name": "kitty"}, "SUCCESS: kitty")
    read(g, "~/.config/hypr/keybinds.conf")
    blocked = g.check_write("upsert_hypr_rule", {"file_path": "~/.config/hypr/keybinds.conf", **RULE})
    assert blocked and "rules file" in blocked, blocked


def test_rule_guard_only_for_rules():
    assert needs_rule_guard("make firefox float")
    assert needs_rule_guard("add a window rule for discord")
    assert needs_rule_guard("move kitty to workspace 2")
    assert not needs_rule_guard("remove my keybind for kitty")
    assert not needs_rule_guard("add a keybind to open kitty")
    assert not needs_rule_guard("move my keybind for kitty to super+t")
    assert not needs_rule_guard("set monitor scale to 1.5")
    assert not needs_rule_guard("add firefox to exec-once")


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
