# Copyright 2026 Kishal
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import os
import re
import json
import hashlib
from glob import glob
from config import DATASETS_ROOT, METADATA_PATH
from tools import (
    _WINDOW_EFFECTS_MIN_ARGS, _LAYER_EFFECTS_MIN_ARGS, _WINDOW_BOOL_EFFECTS, _LAYER_BOOL_EFFECTS,
)

_RULE_LINE = re.compile(r'^(\s*)(windowrulev2|windowrule|layerrule)\s*=\s*(.*)$')
# old effect names are the new ones without underscores (noblur -> no_blur, maxsize -> max_size)
_OLD_EFFECTS = {n.replace("_", ""): n for n in {**_WINDOW_EFFECTS_MIN_ARGS, **_LAYER_EFFECTS_MIN_ARGS}}
_OLD_PROPS = {
    "class": "class", "title": "title", "initialclass": "initial_class", "initialtitle": "initial_title",
    "floating": "float", "xwayland": "xwayland", "fullscreen": "fullscreen", "pinned": "pin",
    "focus": "focus", "workspace": "workspace", "onworkspace": "workspace", "tag": "tag",
    "content": "content", "xdgtag": "xdg_tag",
}


def modernize_rule(line):
    """Rewrite an old windowrule/windowrulev2/layerrule line to the current syntax.
    Lines that are already current, or that it doesn't understand, come back unchanged."""
    m = _RULE_LINE.match(line)
    if not m or "match:" in line:
        return line
    indent, kind, rhs = m.groups()
    rhs, hash_, comment = rhs.partition("#")
    parts = [p.strip() for p in rhs.split(",") if p.strip()]
    layer = kind == "layerrule"
    if len(parts) < 2 or (layer and len(parts) > 2):
        return line

    name, *args = parts[0].split()
    name = name.lower()
    if name == "ignorezero":
        name, args = "ignore_alpha", ["0"]
    name = _OLD_EFFECTS.get(name, name)
    if name not in (_LAYER_EFFECTS_MIN_ARGS if layer else _WINDOW_EFFECTS_MIN_ARGS):
        return line
    if not args and name in (_LAYER_BOOL_EFFECTS if layer else _WINDOW_BOOL_EFFECTS):
        args = ["on"]

    matches = []
    for p in parts[1:]:
        key, sep, val = p.partition(":")
        prop = _OLD_PROPS.get(key.strip().lower()) if sep else None
        if layer:
            matches.append(f"match:namespace {p}")
        elif prop:
            matches.append(f"match:{prop} {val.strip()}")
        elif kind == "windowrule":  # v1: a bare regex is the class
            matches.append(f"match:class {p}")
        else:
            return line

    new = f"{indent}{'layerrule' if layer else 'windowrule'} = {' '.join([name, *args])}, {', '.join(matches)}"
    return f"{new}  #{comment}" if hash_ else new


class HyprIngestor:
    def __init__(self):
        self.chunks = []
        self._seen_hashes = set()
        # lower number = more authoritative
        self.priority_map = {
            "hyprland-wiki": 1,
            "hyde": 2,
            "ill-imp": 2,
            "m4lw": 2
        }

    @staticmethod
    def is_junk_file(file_path):
        name = os.path.basename(file_path).lower()
        junk_suffixes = ("~", ".bak", ".orig", ".rej", ".tmp", ".swp")
        if name.startswith("."):
            return True
        if name.endswith(junk_suffixes):
            return True
        if ".~" in name or name.endswith(".disabled"):
            return True
        return False

    @staticmethod
    def normalize_hypr_syntax(text):
        return "\n".join(modernize_rule(l) for l in text.split("\n"))

    @staticmethod
    def has_unwanted_legacy_syntax(text):
        """True if a rule line is still in the old syntax (one modernize_rule couldn't convert)."""
        return any(_RULE_LINE.match(l) and "match:" not in l for l in text.split("\n"))

    def add_chunk(self, chunk, source, priority, ext, dataset_name):
        content = chunk.strip()
        if len(content) < 20:
            return

        # Normalize syntax once globally.
        content = self.normalize_hypr_syntax(content)

        # For non-wiki community datasets, reject chunks still carrying legacy markers.
        if dataset_name.lower() != "hyprland-wiki" and self.has_unwanted_legacy_syntax(content):
            return

        key = hashlib.sha1(content.encode("utf-8", errors="ignore")).hexdigest()
        if key in self._seen_hashes:
            return
        self._seen_hashes.add(key)

        self.chunks.append({
            "content": content,
            "source": source,
            "priority": priority,
            "type": ext
        })

    def chunk_conf(self, content, source_path):
        """Split .conf into top-level blocks and standalone assignments."""
        blocks = re.findall(r'(\w+\s*\{[\s\S]*?^\})', content, re.MULTILINE)
        
        standalone = re.findall(r'^(\w+\s*=\s*.*)$', content, re.MULTILINE)
        
        return blocks + standalone

    def chunk_md(self, content):
        """Split markdown by headers."""
        sections = re.split(r'^(#+\s+.*)$', content, flags=re.MULTILINE)
        chunks = []
        for i in range(1, len(sections), 2):
            header = sections[i]
            body = sections[i+1] if i+1 < len(sections) else ""
            chunks.append(f"{header}\n{body}")
        return chunks

    def process_files(self):
        print(f"Scanning {DATASETS_ROOT}...")
        all_files = glob(f"{DATASETS_ROOT}/**/*", recursive=True, include_hidden=True)
        
        for file_path in all_files:
            if os.path.isdir(file_path):
                continue

            if self.is_junk_file(file_path):
                continue
            
            ext = os.path.splitext(file_path)[1]
            if ext not in (".conf", ".md"):
                continue
            # first folder under DATASETS_ROOT is the dataset name
            dataset_name = os.path.relpath(file_path, DATASETS_ROOT).split(os.sep)[0]

            priority = self.priority_map.get(dataset_name.lower(), 3)
            
            try:
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()
                
                file_chunks = []
                if ext == ".conf":
                    file_chunks = self.chunk_conf(content, file_path)
                elif ext == ".md":
                    file_chunks = self.chunk_md(content)
                
                for chunk in file_chunks:
                    self.add_chunk(
                        chunk=chunk,
                        source=file_path.replace(DATASETS_ROOT, ""),
                        priority=priority,
                        ext=ext,
                        dataset_name=dataset_name,
                    )
            except Exception as e:
                print(f"Error processing {file_path}: {e}")

    def save_metadata(self):
        os.makedirs(os.path.dirname(METADATA_PATH), exist_ok=True)
        with open(METADATA_PATH, 'w') as f:
            json.dump(self.chunks, f, indent=2)
        print(f"Saved {len(self.chunks)} chunks to {METADATA_PATH}")

if __name__ == "__main__":
    ingestor = HyprIngestor()
    ingestor.process_files()
    ingestor.save_metadata()
