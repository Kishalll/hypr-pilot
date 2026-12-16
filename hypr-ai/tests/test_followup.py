import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from brain import _is_followup


def history(reply):
    return [
        {"role": "user", "content": "make my browser float"},
        {"role": "assistant", "content": reply},
    ]


def test_short_answer_to_question():
    assert _is_followup(history("Which browser are you using?"), "firefox", False)
    assert _is_followup(history("Sure.\n\nWhich browser are you using?\n"), "zen browser", False)


def test_slash_override_blocks_it():
    assert not _is_followup(history("Which browser are you using?"), "firefox", True)


def test_question_mark_only_inside_code():
    reply = "Use this:\n```\nwindowrule = float on, match:class ^(firefox)?$\n```\nThat makes it float."
    assert not _is_followup(history(reply), "thanks", False)


def test_long_new_message():
    long_q = "actually forget that and write me a python script that renames all my screenshots by date"
    assert not _is_followup(history("Which browser are you using?"), long_q, False)


def test_empty_history_and_user_last():
    assert not _is_followup([], "firefox", False)
    assert not _is_followup([{"role": "user", "content": "what?"}], "firefox", False)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
