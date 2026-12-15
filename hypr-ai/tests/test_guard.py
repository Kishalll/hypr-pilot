import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import tools
from brain import HyprlandGuard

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


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
