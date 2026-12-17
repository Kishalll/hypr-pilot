import builtins
import contextlib
import io
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import cli


class FakeBrain:
    def unload(self):
        pass


def run_main(inputs):
    """Run cli.main with scripted keystrokes; returns how many prompts were shown."""
    seen = []

    def fake_input(prompt=""):
        seen.append(1)
        item = inputs[len(seen) - 1]
        if isinstance(item, type) and issubclass(item, BaseException):
            raise item()
        return item

    old = builtins.input, cli.HyprBrain, cli.HISTORY_FILE
    with tempfile.TemporaryDirectory() as d:
        builtins.input, cli.HyprBrain, cli.HISTORY_FILE = fake_input, FakeBrain, os.path.join(d, "hist")
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                cli.main()
        finally:
            builtins.input, cli.HyprBrain, cli.HISTORY_FILE = old
    return len(seen)


def test_ctrl_c_keeps_running():
    assert run_main([KeyboardInterrupt, KeyboardInterrupt, "exit"]) == 3


def test_ctrl_d_quits():
    assert run_main([EOFError]) == 1


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
