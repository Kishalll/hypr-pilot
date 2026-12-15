import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from tools import _fix_over_escaped_content as fix

VALID = {
    "x.py": 'print("He said \\"hi\\"")\n',
    "x.c": 'printf("say \\"hi\\"\\n");\n',
    "x.js": 'const s = "a \\"quoted\\" word";\nconsole.log(s);\n',
    "y.py": 'path = "C:\\\\"\nprint(path)\n',
}


def test_valid_code_unchanged():
    for name, code in VALID.items():
        assert fix(code, name) == code, name


def test_valid_python_still_compiles():
    code = VALID["x.py"]
    compile(fix(code, "x.py"), "x.py", "exec")


def test_fully_over_escaped_is_fixed():
    broken = 'import sys\nprint(\\"hello\\")\nname = \\"bob\\"\n'
    fixed = fix(broken, "x.py")
    assert fixed == 'import sys\nprint("hello")\nname = "bob"\n'
    compile(fixed, "x.py", "exec")


def test_non_code_files_untouched():
    text = 'key = \\"value\\"\n'
    for name in ("a.conf", "a.json", "a.md", "a.txt"):
        assert fix(text, name) == text, name


def test_no_escapes_untouched():
    assert fix('print("hi")\n', "x.py") == 'print("hi")\n'


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
