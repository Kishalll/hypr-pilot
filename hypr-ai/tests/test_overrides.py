import contextlib
import io
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from brain import HyprBrain
from cli import handle_slash_command


def run(*cmds):
    brain = HyprBrain.__new__(HyprBrain)  # skip __init__, no model or index needed
    brain.clear_overrides()
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        for c in cmds:
            assert handle_slash_command(c, brain), c
    return (brain._override_mode, brain._override_domain), out.getvalue().strip().splitlines()[-1]


def test_mode_and_domain_combine():
    state, msg = run("/hypr", "/agent")
    assert state == ("agent", "hyprland")
    assert "Agent mode + Hyprland domain (forced)" in msg, msg


def test_same_kind_replaces():
    assert run("/hypr", "/code")[0] == (None, "coding")
    assert run("/agent", "/chat")[0] == ("answering", None)


def test_auto_clears_both():
    state, msg = run("/hypr", "/agent", "/auto")
    assert state == (None, None)
    assert "Auto-detection" in msg, msg


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
