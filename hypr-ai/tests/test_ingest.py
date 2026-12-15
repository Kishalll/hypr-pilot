import contextlib
import io
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import ingest
from config import DATASETS_ROOT, METADATA_PATH

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def ingest_from(root):
    old = ingest.DATASETS_ROOT
    ingest.DATASETS_ROOT = root
    try:
        i = ingest.HyprIngestor()
        with contextlib.redirect_stdout(io.StringIO()):
            i.process_files()
        return i.chunks
    finally:
        ingest.DATASETS_ROOT = old


def test_root_is_repo_datasets():
    assert os.path.abspath(DATASETS_ROOT) == os.path.join(REPO, "datasets")
    assert os.path.isdir(os.path.join(DATASETS_ROOT, "hyprland-wiki"))


def test_dataset_name_with_datasets_in_parent_path():
    with tempfile.TemporaryDirectory() as d:
        root = os.path.join(d, "datasets", "stuff", "datasets")
        os.makedirs(os.path.join(root, "hyprland-wiki"))
        with open(os.path.join(root, "hyprland-wiki", "a.md"), "w") as f:
            f.write("# Title\nsome body text that is long enough\n")
        chunks = ingest_from(root)
    assert len(chunks) == 1
    assert chunks[0]["source"] == "/hyprland-wiki/a.md"
    assert chunks[0]["priority"] == 1  # wiki priority, so the name was read correctly


def test_matches_current_index():
    if not os.path.exists(METADATA_PATH):
        print("  skipped: no index built")
        return
    with open(METADATA_PATH) as f:
        built = json.load(f)
    fresh = ingest_from(DATASETS_ROOT)
    key = lambda c: (c["source"], c["priority"], c["content"])
    assert sorted(map(key, fresh)) == sorted(map(key, built))


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
