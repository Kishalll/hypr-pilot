import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from brain import _history_for

A, G = "answering", "agent"


def turn(mode, text):
    return [{"role": "user", "content": f"q {text}", "_mode": mode},
            {"role": "assistant", "content": f"a {text}", "_mode": mode}]


HISTORY = turn(A, "1") + turn(G, "2") + turn(A, "3") + turn(G, "4")


def contents(entries):
    return [e["content"] for e in entries]


def test_answer_mode_drops_agent_turns():
    assert contents(_history_for(HISTORY, A, 10)) == ["q 1", "a 1", "q 3", "a 3"]


def test_agent_mode_keeps_everything():
    assert contents(_history_for(HISTORY, G, 10)) == contents(HISTORY)


def test_limit_applies_after_filter():
    assert contents(_history_for(HISTORY, A, 2)) == ["q 3", "a 3"]
    assert contents(_history_for(HISTORY, G, 2)) == ["q 4", "a 4"]


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
