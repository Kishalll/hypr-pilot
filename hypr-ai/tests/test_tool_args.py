import contextlib
import io
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from brain import HyprBrain
from test_guard import with_home


def call(name, args):
    with contextlib.redirect_stdout(io.StringIO()):
        return HyprBrain.__new__(HyprBrain).call_local_tool(name, args)


def test_dict_args_unchanged():
    with tempfile.TemporaryDirectory() as d:
        open(os.path.join(d, "a.txt"), "w").close()
        assert call("list_directory", {"dir_path": d}) == "a.txt"


def test_string_args_are_parsed():
    with tempfile.TemporaryDirectory() as d:
        open(os.path.join(d, "a.txt"), "w").close()
        assert call("list_directory", json.dumps({"dir_path": d})) == "a.txt"


@with_home({"hyprland.conf": "# main\n"})
def test_empty_string_means_no_args():
    assert call("get_active_config_paths", "").startswith("Main Config:")


def test_garbage_gives_clean_error():
    for bad in ("not json at all", "[1, 2]", None, 42):
        out = call("list_directory", bad)
        assert out.startswith("Error: arguments for `list_directory` must be a JSON object"), (bad, out)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
