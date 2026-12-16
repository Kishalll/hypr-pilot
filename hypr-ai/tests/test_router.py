import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from brain import route_query

A, G = "answering", "agent"
HYPR, CODE, GEN = "hyprland", "coding", "general"

CASES = [
    # (query, mode, domain)
    ("convert a string to float in python", A, CODE),
    ("center a div in css", A, CODE),
    ("what does volatile mean in C", A, CODE),
    ("what is the capital of france", A, GEN),
    ("how to add tags to a git commit", A, GEN),
    ("can you make firefox float?", G, HYPR),
    ("make vscode float", G, HYPR),
    ("add a keybind to open kitty with super+enter", G, HYPR),
    ("make my browser float", G, HYPR),
    ("move firefox to workspace 3", G, HYPR),
    ("set opacity of kitty to 0.8", G, HYPR),
    ("how do window rules work", A, HYPR),
    ("how do I change gaps_in", A, HYPR),
    ("can you explain how hyprctl works?", A, HYPR),
    ("float kitty", G, HYPR),
    ("tile all windows", G, HYPR),
    ("toggle floating for discord", G, HYPR),
    ("please add a rule to make pavucontrol float", G, HYPR),
    ("how do I go back to the previous workspace", A, HYPR),
    ("make a float variable in c", G, CODE),
    ("write a python script that prints primes", G, CODE),
    ("make code that sorts a list", G, CODE),
    ("explain recursion", A, CODE),
]


def test_routing_table():
    wrong = []
    for q, mode, domain in CASES:
        ctx = route_query(q)
        if (ctx.mode, ctx.domain) != (mode, domain):
            wrong.append(f"{q!r}: got {ctx.mode}/{ctx.domain}, want {mode}/{domain}")
    assert not wrong, "\n" + "\n".join(wrong)


def test_overrides_still_win():
    ctx = route_query("what is the capital of france", "agent", "hyprland")
    assert (ctx.mode, ctx.domain, ctx.use_tools, ctx.use_rag) == (G, HYPR, True, True)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
