import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from tools import upsert_hypr_rule

K = "match:class ^(kitty)$"


def run(existing, effect, args, matches=K):
    with tempfile.NamedTemporaryFile("w", suffix=".conf", delete=False) as f:
        f.write(existing)
    try:
        msg = upsert_hypr_rule(f.name, "windowrule", effect, args, matches)
        with open(f.name) as f2:
            return msg, f2.read().splitlines()
    finally:
        os.remove(f.name)


def test_different_effect_is_kept():
    _, lines = run(f"windowrule = float on, {K}\n", "opacity", "0.8")
    assert lines == [f"windowrule = float on, {K}", f"windowrule = opacity 0.8, {K}"]


def test_same_effect_new_value_replaces():
    _, lines = run(f"windowrule = float on, {K}\n", "float", "off")
    assert lines == [f"windowrule = float off, {K}"]


def test_tile_replaces_float():
    _, lines = run(f"windowrule = float on, {K}\n", "tile", "on")
    assert lines == [f"windowrule = tile on, {K}"]


def test_multi_arg_effect_replaces():
    _, lines = run(f"windowrule = move 10 10, {K}\n", "move", "100 200")
    assert lines == [f"windowrule = move 100 200, {K}"]


def test_match_first_order_detected():
    _, lines = run(f"windowrule = {K}, float on\n", "float", "off")
    assert lines == [f"windowrule = float off, {K}"]


def test_other_targets_untouched():
    old = f"windowrule = float on, {K}, match:workspace 2"
    _, lines = run(old + "\n", "float", "off")
    assert lines == [old, f"windowrule = float off, {K}"]


def test_multi_effect_line_kept():
    old = f"windowrule = float on, center on, {K}"
    _, lines = run(old + "\n", "float", "off")
    assert lines == [old, f"windowrule = float off, {K}"]


def test_comments_and_blanks_survive():
    _, lines = run(f"# my rules\n\nwindowrule = float on, {K}  # keep floating\n", "float", "off")
    assert lines == ["# my rules", "", f"windowrule = float off, {K}"]


def test_comma_in_args_does_not_crash():
    msg, _ = run("", "opacity", "0.8, 0.9")
    assert msg.startswith("Successfully"), msg


def test_exact_duplicate_not_written():
    msg, lines = run(f"windowrule = float on, {K}\n", "float", "on")
    assert msg.startswith("Rule already exists")
    assert lines == [f"windowrule = float on, {K}"]


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
