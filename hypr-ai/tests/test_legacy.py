import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from config import METADATA_PATH
from ingest import HyprIngestor, modernize_rule

# real lines from the hyde / end-4 / ml4w datasets
CASES = [
    ("windowrulev2 = opacity 0.90 0.90,class:^(firefox)$",
     "windowrule = opacity 0.90 0.90, match:class ^(firefox)$"),
    ("windowrulev2 = float,class:^(org.kde.dolphin)$,title:^(Progress Dialog — Dolphin)$",
     "windowrule = float on, match:class ^(org.kde.dolphin)$, match:title ^(Progress Dialog — Dolphin)$"),
    ("windowrule = float, title:^(Save As)$", "windowrule = float on, match:title ^(Save As)$"),
    ("windowrule = float, ^(kitty)$", "windowrule = float on, match:class ^(kitty)$"),
    ("windowrule = move 69.5% 4%, title:^(Picture-in-Picture)$",
     "windowrule = move 69.5% 4%, match:title ^(Picture-in-Picture)$"),
    ("windowrule = noblur, class:^(\\bresolve\\b)$, xwayland:1",
     "windowrule = no_blur on, match:class ^(\\bresolve\\b)$, match:xwayland 1"),
    ("windowrulev2 = float,initialTitle:^(Open File)$", "windowrule = float on, match:initial_title ^(Open File)$"),
    ("windowrule = idleinhibit fullscreen,class:([window]) # modes: none, always",
     "windowrule = idle_inhibit fullscreen, match:class ([window])  # modes: none, always"),
    ("layerrule = blur,rofi", "layerrule = blur on, match:namespace rofi"),
    ("layerrule = ignorezero,rofi", "layerrule = ignore_alpha 0, match:namespace rofi"),
    ("layerrule = noanim, hyprpicker", "layerrule = no_anim on, match:namespace hyprpicker"),
    ("    windowrulev2 = pin,class:^(mpv)$", "    windowrule = pin on, match:class ^(mpv)$"),
]

UNCHANGED = [
    "windowrule = match:class ^(pavucontrol)$, float on",  # already current
    "windowrule = float on, match:class kitty",
    "windowrulev2 = madeupeffect, class:^(x)$",  # unknown effect
    "windowrulev2 = float, madeupprop:x",  # unknown prop
    "bind = SUPER, Q, exec, kitty",
    "# windowrulev2 = float, class:x",  # commented out
]


def test_converts_real_lines():
    for old, new in CASES:
        assert modernize_rule(old) == new, f"\n{old}\n-> {modernize_rule(old)}\nwant {new}"


def test_leaves_other_lines_alone():
    for line in UNCHANGED:
        assert modernize_rule(line) == line, line


def test_legacy_detector():
    assert HyprIngestor.has_unwanted_legacy_syntax("windowrulev2 = madeupeffect, class:^(x)$")
    assert not HyprIngestor.has_unwanted_legacy_syntax(HyprIngestor.normalize_hypr_syntax(
        "general {\n}\nwindowrulev2 = float,class:^(kitty)$\nlayerrule = blur,waybar"))


def test_index_has_no_old_rules():
    if not os.path.exists(METADATA_PATH):
        print("  skipped: no index built")
        return
    with open(METADATA_PATH) as f:
        chunks = json.load(f)
    rule = re.compile(r'^\s*(windowrulev2|windowrule|layerrule)\s*=')
    bad = [line for c in chunks if "/hyprland-wiki/" not in c["source"]
           for line in c["content"].split("\n") if rule.match(line) and "match:" not in line]
    assert not bad, bad[:5]


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
