import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from tools import search_in_files, validate_file


def in_tmp(fn):
    """Run fn inside a fresh temp dir so a relative `touch pwned` would land there."""
    def wrapper():
        old = os.getcwd()
        with tempfile.TemporaryDirectory() as d:
            os.chdir(d)
            try:
                fn(d)
            finally:
                os.chdir(old)
    wrapper.__name__ = fn.__name__
    return wrapper


@in_tmp
def test_search_pattern_not_executed(d):
    open("a.txt", "w").write("hello\n")
    search_in_files("$(touch pwned)", d)
    search_in_files('"; touch pwned; echo "', d)
    assert not os.path.exists("pwned")


@in_tmp
def test_search_glob_not_executed(d):
    open("a.txt", "w").write("hello\n")
    search_in_files("hello", d, '*"; touch pwned; echo "')
    assert not os.path.exists("pwned")


@in_tmp
def test_search_still_finds_matches(d):
    open("a.txt", "w").write("one\nhello world\n")
    open("b.py", "w").write("hello\n")
    out = search_in_files("hello", d, "*.txt")
    assert "a.txt:2:hello world" in out, out
    assert "b.py" not in out, out


@in_tmp
def test_search_caps_at_50_lines(d):
    open("a.txt", "w").write("x\n" * 80)
    assert len(search_in_files("x", d).splitlines()) == 50


@in_tmp
def test_validate_and_run_odd_filename(d):
    path = os.path.join(d, "it's $(touch pwned).py")
    open(path, "w").write("print('hi')\n")
    out = validate_file(path, run=True)
    assert "SYNTAX CHECK: ✓" in out and "RUN: ✓" in out and "hi" in out, out
    assert not os.path.exists("pwned")


@in_tmp
def test_validate_reports_errors(d):
    open("bad.py", "w").write("def x(:\n")
    assert "✗" in validate_file(os.path.join(d, "bad.py"))
    open("bad.json", "w").write("{nope")
    assert "✗" in validate_file(os.path.join(d, "bad.json"))
    open("ok.json", "w").write('{"a": 1}')
    assert "✓" in validate_file(os.path.join(d, "ok.json"))


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
