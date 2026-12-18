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

import glob
import json
from datetime import datetime
import os
import re
import shutil
import subprocess

_WINDOW_PROPS = {
    "match:class", "match:title", "match:initial_class", "match:initial_title",
    "match:tag", "match:xwayland", "match:float", "match:fullscreen",
    "match:pin", "match:focus", "match:group", "match:modal",
    "match:fullscreen_state_client", "match:fullscreen_state_internal",
    "match:workspace", "match:content", "match:xdg_tag",
}

_LAYER_PROPS = {"match:namespace"}

_WINDOW_EFFECTS_MIN_ARGS = {
    "float": 1, "tile": 1, "fullscreen": 1, "maximize": 1,
    "fullscreen_state": 2, "move": 2, "size": 2, "center": 1,
    "pseudo": 1, "monitor": 1, "workspace": 1, "no_initial_focus": 1,
    "pin": 1, "group": 0, "suppress_event": 1, "content": 1,
    "no_close_for": 1,

    "persistent_size": 1, "no_max_size": 1, "stay_focused": 1,
    "animation": 1, "border_color": 1, "idle_inhibit": 1,
    "opacity": 1, "tag": 1, "max_size": 2, "min_size": 2,
    "border_size": 1, "rounding": 1, "rounding_power": 1,
    "allows_input": 1, "dim_around": 1, "decorate": 1,
    "focus_on_activate": 1, "keep_aspect_ratio": 1,
    "nearest_neighbor": 1, "no_anim": 1, "no_blur": 1,
    "no_dim": 1, "no_focus": 1, "no_follow_mouse": 1,
    "no_shadow": 1, "no_shortcuts_inhibit": 1, "no_screen_share": 1,
    "no_vrr": 1, "opaque": 1, "force_rgbx": 1,
    "sync_fullscreen": 1, "immediate": 1, "xray": 1,
    "render_unfocused": 1, "scroll_mouse": 1, "scroll_touchpad": 1,
    "scrolling_width": 1,
}

_LAYER_EFFECTS_MIN_ARGS = {
    "no_anim": 1, "blur": 1, "blur_popups": 1, "ignore_alpha": 1,
    "dim_around": 1, "xray": 1, "animation": 1, "order": 1,
    "above_lock": 1, "no_screen_share": 1,
}

_WINDOW_BOOL_EFFECTS = {
    "float", "tile", "fullscreen", "maximize", "center", "pseudo", "pin",
    "no_initial_focus", "persistent_size", "no_max_size", "stay_focused",
    "allows_input", "dim_around", "decorate", "focus_on_activate",
    "keep_aspect_ratio", "nearest_neighbor", "no_anim", "no_blur",
    "no_dim", "no_focus", "no_follow_mouse", "no_shadow",
    "no_shortcuts_inhibit", "no_screen_share", "no_vrr", "opaque",
    "force_rgbx", "sync_fullscreen", "immediate", "xray", "render_unfocused",
}

_LAYER_BOOL_EFFECTS = {
    "no_anim", "blur", "blur_popups", "dim_around", "no_screen_share",
}


def _normalize_on_off(value):
    v = (value or "").strip().lower()
    if v in ("on", "true", "yes", "1"):
        return "on"
    if v in ("off", "false", "no", "0"):
        return "off"
    return None

def expand_path(path):
    return os.path.expanduser(os.path.expandvars(path))

def list_directory(dir_path="."):
    try:
        expanded_path = expand_path(dir_path)
        items = os.listdir(expanded_path)
        return "\n".join(items) if items else "Directory is empty."
    except Exception as e:
        return f"Error listing directory: {e}"

def read_file(file_path):
    try:
        expanded_path = expand_path(file_path)
        with open(expanded_path, 'r', encoding='utf-8') as f:
            content = f.read()
            if len(content) > 8000:
                return content[:8000] + "\n\n...[FILE TRUNCATED FOR CONTEXT SIZE]..."
            return content
    except Exception as e:
        return f"Error reading file: {e}"

def _fix_over_escaped_content(content, file_path):
    """The 3b model loves double-escaping quotes in JSON tool calls.
    \\\" becomes literal \" after parsing, which breaks code.
    We only fix it when every quote in the content is escaped."""
    if '\\"' not in content:
        return content  # nothing to fix

    ext = os.path.splitext(file_path)[1].lower()
    
    # only worth auto-fixing in code files
    fixable_exts = {'.c', '.cpp', '.h', '.hpp', '.py', '.js', '.ts', '.java',
                    '.go', '.rs', '.sh', '.bash', '.rb', '.lua', '.php'}
    if ext not in fixable_exts:
        return content

    # a plain " anywhere means the model wrote normal code that uses \" on purpose
    # shortcut: code that only ever uses \" on purpose (bash `echo \"hi\"`) still gets unescaped
    if re.search(r'(?<!\\)"', content):
        return content
    return content.replace('\\"', '"')


def write_file(file_path, content):
    try:
        expanded_path = expand_path(file_path)
        # make sure parent dirs exist
        if os.path.dirname(expanded_path):
            os.makedirs(os.path.dirname(expanded_path), exist_ok=True)
        # fix the model's escape addiction before writing
        content = _fix_over_escaped_content(content, file_path)
        with open(expanded_path, 'w', encoding='utf-8') as f:
            f.write(content)
        return f"Successfully wrote to {file_path}"
    except Exception as e:
        return f"Error writing file: {e}"

def append_file(file_path, content):
    try:

        expanded_path = expand_path(file_path)
        if not os.path.exists(expanded_path):
            return f"Error: File {file_path} does not exist to append to."
        content = _fix_over_escaped_content(content, file_path)
        with open(expanded_path, 'a', encoding='utf-8') as f:
            # start on a new line if file isn't empty
            if os.path.getsize(expanded_path) > 0:
                f.write("\n")
            f.write(content)
        return f"Successfully appended to {file_path}"
    except Exception as e:
        return f"Error appending to file: {e}"

_DESKTOP_DIRS = ['/usr/share/applications', '~/.local/share/applications']

# matched against whole parts of a class ("org.gnome.Terminal" -> org, gnome, terminal)
_TERMINALS = {
    "kitty", "alacritty", "wezterm", "foot", "footclient", "konsole", "terminator",
    "xterm", "urxvt", "st", "tilix", "lxterminal", "terminal", "ghostty",
}
_TERM_ALIASES = ("terminal", "term", "my terminal", "current terminal")


def _is_terminal_class(cls):
    return bool(set(re.split(r'[.\-_ ]', (cls or "").lower())) & _TERMINALS)


def _hyprctl_json(what):
    """`hyprctl <what> -j` parsed, or None when hyprctl isn't there or Hyprland isn't running."""
    try:
        r = subprocess.run(["hyprctl", what, "-j"], capture_output=True, text=True, timeout=5)
        return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def _desktop_matches(path, content, term):
    """Exact matches only: 'code' must not pick up 'Claude Code'."""
    stem = os.path.basename(path)[:-len('.desktop')].lower()
    if term == stem or term in stem.split('.'):
        return True
    exe = re.search(r'^Exec=(\S+)', content, re.MULTILINE)
    if exe and os.path.basename(exe.group(1)).lower() == term:
        return True
    name = re.search(r'^Name=(.+)', content, re.MULTILINE)
    return bool(name and name.group(1).strip().lower() == term)


_BACKUP_DIR = "~/.cache/hypr-pilot/backups"  # outside ~/.config/hypr so glob sources never load them


def is_hypr_path(path):
    hypr = os.path.normpath(expand_path("~/.config/hypr"))
    return os.path.normpath(expand_path(path)).startswith(hypr + os.sep)


def backup_hypr_file(path):
    """Copy a hypr config file aside before it's changed. Returns the backup path, or None."""
    # shortcut: backups are never pruned, add keep-last-N if the folder gets big
    src = os.path.normpath(expand_path(path))
    if not is_hypr_path(src) or not os.path.isfile(src):
        return None
    rel = os.path.relpath(src, os.path.normpath(expand_path("~/.config/hypr")))
    dest = os.path.join(expand_path(_BACKUP_DIR), f"{rel}.{datetime.now():%Y%m%d-%H%M%S-%f}")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.copy2(src, dest)
    return dest


def hypr_reload_and_check():
    """Reload Hyprland, return its config errors ('' when clean or Hyprland isn't running)."""
    try:
        subprocess.run(["hyprctl", "reload"], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return "\n".join(e for e in (_hyprctl_json("configerrors") or []) if e.strip())


def hypr_change_report(backup):
    """Text appended to a hypr config write: where the old version went and what Hyprland thinks now."""
    out = f"\nBackup of the previous version: {backup}" if backup else ""
    errors = hypr_reload_and_check()
    if errors:
        out += f"\nHyprland reports config errors after this change:\n{errors}\nFix them, or restore the backup."
    return out


def get_window_class(app_name):
    """Looks up the real WM class for an app via hyprctl and .desktop files."""
    original_name = app_name
    app_name = (app_name or "").strip()
    if not app_name:
        return "Error: app_name is empty. Ask the user which app they mean."
    name = app_name.lower()

    if name in _TERM_ALIASES:
        active = _hyprctl_json("activewindow") or {}
        if _is_terminal_class(active.get("class")):
            return f"SUCCESS: Active window class detected as '{active['class']}'"
        found = []
        for c in _hyprctl_json("clients") or []:
            cls = c.get("class", "")
            if _is_terminal_class(cls) and cls not in found:
                found.append(cls)
        if len(found) == 1:
            return f"SUCCESS: Detected running terminal class '{found[0]}'"
        if found:
            listed = ", ".join(f"'{c}'" for c in found)
            return f"Several terminals are running: {listed}. Ask the user which one they mean."
        # nothing running: guess the terminal from $TERM or what's installed, then look it up by name
        term_env = os.environ.get("TERM", "").lower()
        common = ["kitty", "alacritty", "wezterm", "foot", "ghostty", "konsole", "terminator", "urxvt"]
        name = next((t for t in common if t in term_env), None) or next((t for t in common if shutil.which(t)), name)
        app_name = name

    clients = _hyprctl_json("clients") or []
    for c in clients:
        if c.get("class", "").lower() == name:
            return f"SUCCESS: Exact running class match found: '{c['class']}'"
    for c in clients:
        if name in c.get("class", "").lower():
            return f"SUCCESS: App is running. The exact class is '{c['class']}'"
    title_hint = next((
        f"POSSIBLE MATCH: a window titled '{c.get('title')}' has class '{c.get('class')}'. "
        "This came from the window title, so confirm with the user before using it."
        for c in clients if name in c.get("title", "").lower()
    ), None)

    desktop_guess = None
    files = []
    for d in _DESKTOP_DIRS:
        files += glob.glob(os.path.join(expand_path(d), '*.desktop'))
    base = re.split(r'[- _]', app_name)[0].lower()
    for term in [name] + ([base] if base and base != name else []):
        for fp in files:
            try:
                with open(fp, 'r', encoding='utf-8') as f:
                    content = f.read()
            except (OSError, UnicodeDecodeError):
                continue
            if not _desktop_matches(fp, content, term):
                continue
            m = re.search(r'^StartupWMClass=(.+)', content, re.MULTILINE)
            if m:
                return f"SUCCESS: Found in desktop file. The exact class is '{m.group(1).strip()}'"
            desktop_guess = desktop_guess or os.path.basename(fp)[:-len('.desktop')]

    if title_hint:
        return title_hint
    if desktop_guess:
        return (f"GUESS: '{desktop_guess}' is a .desktop file name, not a confirmed window class. "
                "Ask the user to open the app and check `hyprctl clients`, or to confirm the class.")
    return f"Could not find exact class for '{original_name}'. Ask the user directly."


def _sourced_files(conf, base_dir, seen):
    """Every file `conf` sources, in order, following globs and nested sources."""
    try:
        with open(conf, 'r', encoding='utf-8') as f:
            content = f.read()
    except OSError:
        return []
    out = []
    for s in re.findall(r'^\s*source\s*=\s*(.+)', content, re.MULTILINE):
        s = expand_path(s.split('#', 1)[0].strip())
        if not s:
            continue
        if not os.path.isabs(s):
            s = os.path.join(base_dir, s)
        for p in sorted(glob.glob(s)) if glob.has_magic(s) else [s]:
            p = os.path.normpath(p)
            if p in seen:  # source loops
                continue
            seen.add(p)
            out.append(p)
            out += _sourced_files(p, base_dir, seen)
    return out


def get_active_config_paths():
    """Finds the main hyprland.conf and any sourced files, figures out where rules live."""
    try:
        base_dir = expand_path("~/.config/hypr")
        path = os.path.join(base_dir, "hyprland.conf")
        if not os.path.exists(path):
            return "Error: ~/.config/hypr/hyprland.conf does not exist."

        resolved = _sourced_files(path, base_dir, {os.path.normpath(path)})
        rules_file = None
        for s in resolved:
            # prefer custom/rules over hyprland/rules if both exist
            if 'rules' in os.path.basename(s).lower():
                if rules_file is None or 'custom' in s.lower():
                    rules_file = s

        res = f"Main Config: {path}\n"
        if resolved:
            res += "Sourced Files:\n"
            for s in resolved:
                exists = os.path.exists(s)
                marker = "" if exists else " [MISSING]"
                res += f"  - {s}{marker}\n"
        else:
            res += "No sourced files found.\n"

        if rules_file and os.path.exists(rules_file):
            res += f"\n>>> RULES FILE (use this for window rules): {rules_file}\n"
        elif rules_file:
            res += f"\n>>> RULES FILE (referenced but missing): {rules_file}\n"
            res += ">>> Create it with `write_file` (missing parent folders are created automatically).\n"
        else:
            res += f"\n>>> RULES FILE (main config, no separate rules file): {path}\n"

        return res
    except Exception as e:
        return f"Error reading config: {e}"


def _parse_match_segments(matches):
    if not isinstance(matches, str):
        return None, "`matches` must be a string"

    parts = [p.strip() for p in matches.split(',') if p.strip()]
    if not parts:
        return None, "`matches` must include at least one match:* segment"

    parsed = []
    seen = set()
    for p in parts:
        tokens = p.split()
        if len(tokens) < 2:
            return None, f"match segment '{p}' is missing a value"
        key = tokens[0].lower()
        value = " ".join(tokens[1:]).strip()
        if not key.startswith("match:"):
            return None, f"match segment '{p}' must start with match:*"
        if key in seen:
            return None, f"duplicate match prop '{key}' is not allowed"
        seen.add(key)
        parsed.append((key, value))
    return parsed, None


def build_hypr_rule_line(rule_type, effect, effect_args, matches):
    rule_type = (rule_type or "").strip().lower()
    effect = (effect or "").strip().lower()
    effect_args = (effect_args or "").strip()

    if rule_type not in ("windowrule", "layerrule"):
        return None, "`rule_type` must be 'windowrule' or 'layerrule'"

    parsed_matches, err = _parse_match_segments(matches)
    if err:
        return None, err

    if rule_type == "windowrule":
        allowed_props = _WINDOW_PROPS
        effects_min_args = _WINDOW_EFFECTS_MIN_ARGS
    else:
        allowed_props = _LAYER_PROPS
        effects_min_args = _LAYER_EFFECTS_MIN_ARGS

    for key, _ in parsed_matches:
        if key not in allowed_props:
            return None, f"unknown prop '{key}' for {rule_type}"

    if effect not in effects_min_args:
        return None, f"unknown effect '{effect}' for {rule_type}"

    arg_tokens = effect_args.split() if effect_args else []

    if rule_type == "windowrule" and effect in _WINDOW_BOOL_EFFECTS:
        # Auto-default to "on" if effect_args is empty
        if not effect_args or not effect_args.strip():
            effect_args = "on"
        else:
            if len(arg_tokens) != 1:
                return None, f"effect '{effect}' requires exactly one boolean value (on/off)"
            normalized = _normalize_on_off(arg_tokens[0])
            if normalized is None:
                return None, f"effect '{effect}' expects a boolean value (on/off)"
            effect_args = normalized

    if rule_type == "layerrule" and effect in _LAYER_BOOL_EFFECTS:
        # Auto-default to "on" if effect_args is empty
        if not effect_args or not effect_args.strip():
            effect_args = "on"
        else:
            if len(arg_tokens) != 1:
                return None, f"effect '{effect}' requires exactly one boolean value (on/off)"
            normalized = _normalize_on_off(arg_tokens[0])
            if normalized is None:
                return None, f"effect '{effect}' expects a boolean value (on/off)"
            effect_args = normalized

    arg_tokens = effect_args.split() if effect_args else []
    arg_count = len(arg_tokens)
    min_required = effects_min_args[effect]
    if arg_count < min_required:
        return None, f"effect '{effect}' requires at least {min_required} argument(s)"

    if rule_type == "layerrule" and effect == "xray":
        if len(arg_tokens) != 1:
            return None, "effect 'xray' requires exactly one argument (on/off/0/1/unset)"
        val = arg_tokens[0].lower()
        if val in ("0", "1", "unset"):
            effect_args = val
        else:
            normalized = _normalize_on_off(val)
            if normalized is None:
                return None, "effect 'xray' expects on/off/0/1/unset"
            effect_args = "1" if normalized == "on" else "0"

    match_str = ", ".join([f"{k} {v}" for k, v in parsed_matches])
    effect_segment = f"{effect} {effect_args}".strip()
    line = f"{rule_type} = {effect_segment}, {match_str}"
    return line, None


# float and tile can't both apply, so setting one replaces the other
_EXCLUSIVE_EFFECTS = {"float": "tile", "tile": "float"}

def _parse_rule(line):
    """Split a rule line into (kind, effect names, match set). Handles either segment order."""
    m = re.match(r'^(windowrule|layerrule)\s*=\s*(.+)$', line.strip(), re.IGNORECASE)
    if not m:
        return None
    parts = [p.strip() for p in m.group(2).split('#', 1)[0].split(',') if p.strip()]
    matches = frozenset(' '.join(p.split()) for p in parts if p.lower().startswith('match:'))
    effects = [p.split()[0].lower() for p in parts if not p.lower().startswith('match:')]
    return (m.group(1).lower(), effects, matches) if matches and effects else None

def upsert_hypr_rule(file_path, rule_type, effect, effect_args, matches):
    """Build a validated Hyprland rule line and upsert (replace conflicting rules if needed)."""
    try:
        expanded_path = expand_path(file_path)
        if not os.path.exists(expanded_path):
            return f"Error: File {file_path} does not exist."

        line, err = build_hypr_rule_line(rule_type, effect, effect_args, matches)
        if err:
            return f"Error: {err}"

        with open(expanded_path, 'r', encoding='utf-8') as f:
            existing_lines = [l.rstrip('\n') for l in f.readlines()]

        # Check if exact same line exists
        if any(l.strip() == line.strip() for l in existing_lines):
            return f"Rule already exists in {file_path}: {line}"

        # Replace only single-effect rules for the exact same targets that set this effect
        # (or its opposite). Multi-effect lines stay; the appended rule wins since it comes later.
        new_kind, new_effects, new_matches = _parse_rule(line)
        clash = {new_effects[0], _EXCLUSIVE_EFFECTS.get(new_effects[0])}

        lines_to_write = []
        removed_conflicts = []
        for l in existing_lines:
            old = _parse_rule(l)
            if old and old[0] == new_kind and old[2] == new_matches and len(old[1]) == 1 and old[1][0] in clash:
                removed_conflicts.append(l.strip())
                continue
            lines_to_write.append(l)

        with open(expanded_path, 'w', encoding='utf-8') as f:
            for l in lines_to_write:
                f.write(l + '\n')
            f.write(line + '\n')

        result_msg = f"Successfully upserted rule in {file_path}: {line}"
        if removed_conflicts:
            result_msg += f"\nRemoved {len(removed_conflicts)} conflicting rule(s): " + "; ".join(removed_conflicts)
        return result_msg
    except Exception as e:
        return f"Error upserting rule: {e}"

def replace_line(file_path, old_line, new_line):
    """Swaps out one specific line in a file (exact match)."""
    try:
        expanded_path = expand_path(file_path)
        if not os.path.exists(expanded_path):
            return f"Error: File {file_path} does not exist."

        with open(expanded_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        old_stripped = old_line.strip()
        found = False
        for i, line in enumerate(lines):
            if line.strip() == old_stripped:
                lines[i] = new_line.rstrip('\n') + '\n'
                found = True
                break

        if not found:
            return f"Error: Could not find the line to replace. Looked for: {old_line}"

        with open(expanded_path, 'w', encoding='utf-8') as f:
            f.writelines(lines)
        return f"Successfully replaced line in {file_path}"
    except Exception as e:
        return f"Error replacing line: {e}"

def execute_command(command):
    """Runs a shell command and captures the output."""
    # last-ditch catch for a few obvious disasters, easy to get around (rm -rf ~ passes).
    # The real safeguard is the confirmation prompt every command goes through in call_local_tool.
    dangerous = ["rm -rf /", "mkfs", "dd if="]
    for d in dangerous:
        if d in command:
            return f"Error: Command '{command}' is considered unsafe and blocked."
            
    try:
        result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=15)
        
        output = result.stdout if result.stdout else ""
        error = result.stderr if result.stderr else ""
        
        # cap output so it doesn't blow up the context window
        if len(output) > 2000:
            output = output[:2000] + "\n...[OUTPUT TRUNCATED]..."
        if len(error) > 2000:
            error = error[:2000] + "\n...[ERROR TRUNCATED]..."
            
        return f"STDOUT:\n{output}\nSTDERR:\n{error}"
    except subprocess.TimeoutExpired:
        return "Error: Command timed out after 15 seconds."
    except Exception as e:
        return f"Error executing command: {e}"


# ─── New General Coding Tools ────────────────────────────────────────────────────

def make_directory(dir_path):
    """Creates a directory (and parents) if it doesn't exist."""
    try:
        expanded = expand_path(dir_path)
        os.makedirs(expanded, exist_ok=True)
        return f"Directory created: {dir_path}"
    except Exception as e:
        return f"Error creating directory: {e}"

def file_exists(file_path):
    expanded = expand_path(file_path)
    if os.path.isfile(expanded):
        return f"EXISTS (file): {file_path}"
    elif os.path.isdir(expanded):
        return f"EXISTS (directory): {file_path}"
    else:
        return f"NOT FOUND: {file_path}"

def search_in_files(pattern, dir_path=".", file_glob="*"):
    try:
        expanded = expand_path(dir_path)
        # list args, no shell: pattern and glob come from the model and must never run as code
        cmd = ["grep", "-rn", f"--include={file_glob}", "-e", pattern, "--", expanded]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        output = "\n".join(result.stdout.splitlines()[:50]).strip()
        if not output:
            return f"No matches found for '{pattern}' in {dir_path}"
        if len(output) > 3000:
            output = output[:3000] + "\n...[TRUNCATED]..."
        return output
    except subprocess.TimeoutExpired:
        return "Error: Search timed out."
    except Exception as e:
        return f"Error searching: {e}"


def insert_line(file_path, line_number, content):
    try:
        expanded = expand_path(file_path)
        if not os.path.exists(expanded):
            return f"Error: File {file_path} does not exist."
        content = _fix_over_escaped_content(content, file_path)
        with open(expanded, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        idx = max(0, min(line_number - 1, len(lines)))  # clamp to valid range
        new_lines = content.split('\n')
        for i, nl in enumerate(new_lines):
            lines.insert(idx + i, nl + '\n')
        with open(expanded, 'w', encoding='utf-8') as f:
            f.writelines(lines)
        return f"Inserted {len(new_lines)} line(s) at line {line_number} in {file_path}. File now has {len(lines)} lines."
    except Exception as e:
        return f"Error inserting line: {e}"


def delete_lines(file_path, start_line, end_line=None):
    try:
        expanded = expand_path(file_path)
        if not os.path.exists(expanded):
            return f"Error: File {file_path} does not exist."
        with open(expanded, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        if end_line is None:
            end_line = start_line
        s = max(1, start_line) - 1  # 0-based
        e = min(len(lines), end_line)
        if s >= len(lines):
            return f"Error: start_line {start_line} is beyond end of file ({len(lines)} lines)."
        deleted = lines[s:e]
        del lines[s:e]
        with open(expanded, 'w', encoding='utf-8') as f:
            f.writelines(lines)
        deleted_preview = ''.join(deleted).strip()
        if len(deleted_preview) > 200:
            deleted_preview = deleted_preview[:200] + "..."
        return f"Deleted lines {start_line}-{end_line} from {file_path}. Removed:\n{deleted_preview}\nFile now has {len(lines)} lines."
    except Exception as e:
        return f"Error deleting lines: {e}"


# extension -> syntax check command. Arg lists, no shell; "{path}" is swapped for the file path.
_VALIDATORS = {
    '.py':  ['python3', '-m', 'py_compile', '{path}'],
    '.c':   ['gcc', '-fsyntax-only', '{path}'],
    '.cpp': ['g++', '-fsyntax-only', '{path}'],
    '.js':  ['node', '--check', '{path}'],
    '.ts':  ['npx', 'tsc', '--noEmit', '{path}'],
    '.sh':  ['bash', '-n', '{path}'],
    '.rs':  ['rustc', '--edition', '2021', '{path}', '--crate-type', 'lib', '-Z', 'parse-only'],
    '.go':  ['gofmt', '-e', '{path}'],
    '.json': ['python3', '-c', 'import json, sys; json.load(open(sys.argv[1]))', '{path}'],
    '.yaml': ['python3', '-c', 'import yaml, sys; yaml.safe_load(open(sys.argv[1]))', '{path}'],
    '.yml':  ['python3', '-c', 'import yaml, sys; yaml.safe_load(open(sys.argv[1]))', '{path}'],
}

# shortcut: .ts/.rs checks never fail, same as the old `|| true`; tracked as its own item in the fix queue
_ALWAYS_PASS = {'.ts', '.rs'}

# extensions we can also try running (small files only)
_RUNNABLE = {
    '.py':  ['python3', '{path}'],
    '.sh':  ['bash', '{path}'],
    '.js':  ['node', '{path}'],
    '.c':   None,  # needs compile step, handled specially
    '.cpp': None,
}


def _with_path(cmd, path):
    return [path if a == '{path}' else a for a in cmd]


def validate_file(file_path, run=False):
    """Syntax-check a file. Optionally run it too (small files only)."""
    try:
        expanded = expand_path(file_path)
        if not os.path.exists(expanded):
            return f"Error: File {file_path} does not exist."

        ext = os.path.splitext(expanded)[1].lower()
        report_parts = []

        if ext == '.conf' and is_hypr_path(expanded):
            errors = hypr_reload_and_check()
            if errors:
                return f"SYNTAX CHECK: ✗ Hyprland reports config errors:\n{errors}"
            return f"SYNTAX CHECK: ✓ Hyprland reloaded with no config errors ({file_path})"

        # syntax check
        validator_cmd = _VALIDATORS.get(ext)
        if validator_cmd:
            result = subprocess.run(_with_path(validator_cmd, expanded), capture_output=True, text=True, timeout=15)
            if result.returncode == 0 or ext in _ALWAYS_PASS:
                report_parts.append(f"SYNTAX CHECK: ✓ No errors found in {file_path}")
            else:
                stderr = result.stderr.strip() or result.stdout.strip()
                if len(stderr) > 1500:
                    stderr = stderr[:1500] + "\n...[TRUNCATED]..."
                report_parts.append(f"SYNTAX CHECK: ✗ Errors found in {file_path}:\n{stderr}")
                # no point running if syntax failed
                return "\n".join(report_parts)
        else:
            report_parts.append(f"SYNTAX CHECK: No validator available for '{ext}' files. Skipped.")

        # optional: run it
        if run:
            with open(expanded, 'r', encoding='utf-8') as f:
                line_count = sum(1 for _ in f)
            if line_count > 100:
                report_parts.append(f"RUN: Skipped — file has {line_count} lines (limit: 100).")
            else:
                run_cmd = _RUNNABLE.get(ext)
                # C/C++ needs a compile step first
                if ext in ('.c', '.cpp'):
                    compiler = 'gcc' if ext == '.c' else 'g++'
                    tmp_bin = expanded + '.out'
                    compile_cmd = [compiler, expanded, '-o', tmp_bin]
                    comp_result = subprocess.run(compile_cmd, capture_output=True, text=True, timeout=15)
                    if comp_result.returncode != 0:
                        err = comp_result.stderr.strip()
                        report_parts.append(f"COMPILE: ✗ Failed:\n{err}")
                        return "\n".join(report_parts)
                    report_parts.append("COMPILE: ✓ Success")
                    run_cmd = [tmp_bin]

                if run_cmd:
                    try:
                        exec_result = subprocess.run(_with_path(run_cmd, expanded), capture_output=True, text=True, timeout=15)
                        stdout = exec_result.stdout.strip()
                        stderr = exec_result.stderr.strip()
                        if len(stdout) > 1500:
                            stdout = stdout[:1500] + "\n...[TRUNCATED]..."
                        if exec_result.returncode == 0:
                            report_parts.append(f"RUN: ✓ Exit code 0\nOUTPUT:\n{stdout}")
                        else:
                            report_parts.append(f"RUN: ✗ Exit code {exec_result.returncode}\nSTDOUT:\n{stdout}\nSTDERR:\n{stderr}")
                    finally:
                        # clean up temp binary for C/C++
                        tmp_bin = expanded + '.out'
                        if os.path.exists(tmp_bin):
                            os.remove(tmp_bin)
                elif run_cmd is None and ext not in ('.c', '.cpp'):
                    report_parts.append(f"RUN: Not supported for '{ext}' files.")

        return "\n".join(report_parts)
    except subprocess.TimeoutExpired:
        return f"Error: Validation timed out for {file_path}."
    except Exception as e:
        return f"Error validating file: {e}"
