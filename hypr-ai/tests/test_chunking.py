import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import ingest
from config import METADATA_PATH
from ingest import CHUNK_CHARS, HyprIngestor, split_text

CONF = """$mainMod = SUPER
$terminal = kitty

# apps
bind = $mainMod, Q, exec, $terminal
bind = $mainMod, E, exec, nautilus

input {
    kb_layout = us
    touchpad {
        natural_scroll = true
    }
}
"""


def test_conf_keeps_vars_comments_and_nested_blocks():
    text = "\n\n".join(HyprIngestor().chunk_conf(CONF))
    assert "$mainMod = SUPER" in text
    assert "# apps\nbind = $mainMod, Q, exec, $terminal" in text  # comment stays with its lines
    assert "touchpad {\n        natural_scroll = true" in text


def test_long_text_is_split_at_lines():
    lines = [f"bind = SUPER, {i}, workspace, {i}" for i in range(100)]
    chunks = split_text("\n".join(lines))
    assert len(chunks) > 1
    assert all(len(c) <= CHUNK_CHARS for c in chunks)
    assert "\n".join(chunks).split("\n") == lines  # nothing lost or cut mid-line


def test_markdown_pieces_keep_header():
    body = "\n\n".join(f"Paragraph {i} " + "word " * 40 for i in range(10))
    md = "---\ntitle: Binds\n---\nIntro text before any header that is long enough.\n\n## Binds\n" + body
    chunks = HyprIngestor().chunk_md(md)
    assert chunks[0].startswith("Intro text")  # pre-header text kept, front matter dropped
    assert "title:" not in "".join(chunks)
    assert len(chunks) > 2 and all(c.startswith("## Binds\n") for c in chunks[1:])


def test_built_index_fits_embedder():
    if not os.path.exists(METADATA_PATH):
        print("  skipped: no index built")
        return
    with open(METADATA_PATH) as f:
        chunks = json.load(f)
    # single lines longer than the limit are allowed (they're kept whole), anything else must fit
    too_big = [c for c in chunks if len(c["content"]) > CHUNK_CHARS and "\n" in c["content"].split("\n", 1)[-1]]
    multi = [c for c in too_big if all(len(l) <= CHUNK_CHARS for l in c["content"].split("\n"))]
    assert not multi, [c["source"] for c in multi[:5]]


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
