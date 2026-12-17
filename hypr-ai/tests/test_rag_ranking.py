import contextlib
import io
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from config import INDEX_PATH

store = None


def search(q):
    global store
    if store is None:
        from vectorstore import HyprVectorStore
        with contextlib.redirect_stdout(io.StringIO()):
            store = HyprVectorStore()
    return [r["source"] for r in store.search(q, k=3)]


def is_wiki(src):
    return "/hyprland-wiki/" in src


def test_keybind_query_gets_dotfile_example():
    srcs = search("bind SUPER Q exec kitty")
    assert any(s.endswith("keybinds.conf") for s in srcs), srcs


def test_wiki_leads_syntax_questions():
    assert is_wiki(search("how does dwindle layout work")[0])
    assert is_wiki(search("how do animations and bezier curves work")[0])


def test_rule_syntax_from_wiki_examples_from_dotfiles():
    assert any(s.endswith("Window-Rules.md") for s in search("windowrule opacity for kitty"))
    srcs = search("make pavucontrol float")
    assert any(not is_wiki(s) for s in srcs), srcs


def test_off_topic_gets_nothing():
    for q in ("what is the capital of france", "best pizza recipe", "write a python function to sort a list"):
        assert search(q) == [], (q, search(q))


if __name__ == "__main__":
    if not os.path.exists(INDEX_PATH):
        print("skipped: no index built")
        sys.exit(0)
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
