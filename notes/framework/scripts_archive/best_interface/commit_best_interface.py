"""The best interface at start as built (framework_plan.md, Sections 185.10 to 185.14): the code, interfaces.md's item
4 of Section 17.6 and plan 185.14 (the text of section185_14.md beside this script, put at the end of Section 185,
before "## 186." if that section exists by then), with its rows in the scripts' index after the row of
record_185_13.py, committed on main through a temporary index.

The code files and interfaces.md are committed as the working files hold them (line endings made LF), after a check
that each one's difference from HEAD is this feature's alone: the script prints each file's added and removed line
counts and refuses a file whose HEAD blob is not the one it was written against (BASES below, the HEAD read when the
work began). The plan and the index are HEAD's text with their hunks alone, never the working file. Main is moved only
if it is still the HEAD read; the committed blobs are read back and the working files of the plan and the index written,
and only then are the shared index's entries set, waiting while another git process holds the index's lock (up to a
minute for each path) and never removing a lock.

Usage, from anywhere:
    python commit_best_interface.py <repository root> [--check | --commit <message file>]
"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PLAN = "notes/framework/framework_plan.md"
INDEX = "notes/framework/scripts_archive/README.md"
FOLDER = "notes/framework/scripts_archive/best_interface"
BASE = "1ad57fad"  # main when the build began: each changed file's HEAD blob must still be this commit's
CHANGED = [
    "build.ps1", "build.sh",
    "engine/apps/engine_main.cpp", "engine/diagnostics/CMakeLists.txt", "engine/diagnostics/layout_dump.cpp",
    "engine/src/aaudio_stream.cpp", "engine/src/alsa_devices.cpp", "engine/src/device_list.cpp",
    "engine/src/device_list.h", "engine/src/stream_types.h", "engine/src/wasapi_devices.cpp",
    "frontend/scm_client/layout.py", "frontend/web/settings.js", "frontend/web/style.css",
    "gateway/src/engine_link.cpp", "gateway/src/engine_link.h", "gateway/src/generator.cpp", "gateway/src/gw_core.cpp",
    "gateway/src/preset.cpp", "gateway/src/preset.h",
    "notes/framework/interfaces.md",
]
ADDED = ["engine/src/device_rank.h", "engine/diagnostics/device_rank_check.cpp",
         "engine/diagnostics/device_rank_tool.cpp"]
SCRIPTS = [f"{FOLDER}/{name}" for name in ("section185_14.md", "commit_best_interface.py", "linux_export.py",
                                            "linux_compile_run.sh")]
ROW_AFTER = "| `best_interface/record_185_13.py` |"
ROWS = [
    "| `best_interface/section185_14.md` | The text of plan 185.14, the best interface at start as built, as "
    "`commit_best_interface.py` puts it into the plan. | Historical |",
    "| `best_interface/commit_best_interface.py` | The feature's commit: the code, `interfaces.md` 17.6 item 4 and "
    "plan 185.14 with these rows, on main through a temporary index, each code file checked against the HEAD it was "
    "written on; the shared index's entries set last, waiting for its lock. Arguments: the repository's root, "
    "`--check` or `--commit` and the message file. | Historical |",
    "| `best_interface/linux_export.py` | HEAD with the feature's changed and added files as the working tree holds "
    "them, every top-level entry but `notes/`, exported with core.eol=lf and unpacked on the Linux test computer for "
    "its checks; the computer's address on the command line only. Arguments: the repository's root, user@host, the "
    "remote folder. | The remote `src/` |",
    "| `best_interface/linux_compile_run.sh` | On the Linux test computer while a copy of the program runs there: "
    "`build.sh --checks` in a scratch HOME at the lowest priority, then `device_rank_check`, `layout_check.py` and "
    "`device_rank_tool`, none of which opens an engine or a gateway. Argument: the work folder. | Its `logs/` |",
]


def git(root, *args, data=None, env=None):
    done = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], input=data, capture_output=True,
                          env=env)
    if done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {done.stderr.decode('utf-8', 'replace')}")
    return done.stdout


def long_lines(text):
    return [line for line in text.split("\n") if not line.startswith(("|", "#")) and len(line) > 120]


def subsection(root):
    text = (root / FOLDER / "section185_14.md").read_bytes().decode("utf-8").replace("\r\n", "\n").strip("\n")
    if not text.startswith("### 185.14 "):
        raise SystemExit("section185_14.md does not start with its heading")
    if long_lines(text):
        raise SystemExit(f"section185_14.md: lines over 120 characters: {long_lines(text)}")
    return text


def with_hunks(text, path, root):
    """The text with this script's hunk for the path, or None when its anchor is not there exactly once."""
    if path == PLAN:
        if "\n### 185.14 " in text or "\n### 185.13 " not in text:
            return None
        sub = subsection(root)
        if "\n## 186. " in text:
            head, tail = text.split("\n## 186. ", 1)
            return head.rstrip("\n") + "\n\n" + sub + "\n\n## 186. " + tail
        return text.rstrip("\n") + "\n\n" + sub + "\n"
    lines = text.split("\n")
    at = [i for i, line in enumerate(lines) if line.startswith(ROW_AFTER)]
    if len(at) != 1 or any(line.startswith("| `best_interface/section185_14.md` |") for line in lines):
        return None
    return "\n".join(lines[:at[0] + 1] + ROWS + lines[at[0] + 1:])


def lf(data):
    return data.replace(b"\r\n", b"\n")


def contents(root):
    """What the commit holds, by path, and the notes' HEAD texts."""
    head = git(root, "rev-parse", "HEAD").decode().strip()
    out, old = {}, {}
    for path in CHANGED:
        base_blob = git(root, "rev-parse", f"{BASE}:{path}").decode().strip()
        head_blob = git(root, "rev-parse", f"HEAD:{path}").decode().strip()
        if base_blob != head_blob:
            raise SystemExit(f"{path} changed on main since {BASE}: merge by hand, nothing committed")
        data = lf((root / path).read_bytes())
        before = git(root, "show", f"HEAD:{path}").decode("utf-8").split("\n")
        after = data.decode("utf-8").split("\n")
        added = len(set(after) - set(before))
        removed = len(set(before) - set(after))
        print(f"{path}: about {added} lines new, {removed} gone against HEAD")
        out[path] = data
    for path in ADDED + SCRIPTS:
        exists = subprocess.run(["git", "-C", str(root), "cat-file", "-e", f"HEAD:{path}"],
                                capture_output=True).returncode == 0
        if exists:
            raise SystemExit(f"{path} is in HEAD already: nothing committed")
        out[path] = lf((root / path).read_bytes())
    for path in (PLAN, INDEX):
        old[path] = git(root, "show", "HEAD:" + path).decode("utf-8")
        new = with_hunks(old[path], path, root)
        if new is None:
            raise SystemExit(f"{path}: HEAD's text has no single anchor, or holds the hunk already")
        out[path] = new.encode("utf-8")
    return head, out, old


def write_working(root, path, new, old):
    target = root / path
    raw = target.read_bytes()
    crlf = b"\r\n" in raw
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if text == new:
        return "holds the result already"
    if text == old:
        result = new
    else:
        result = with_hunks(text, path, root)
        if result is None:
            return "LEFT ALONE: it holds other changes and the anchor is not there once"
    target.write_bytes((result.replace("\n", "\r\n") if crlf else result).encode("utf-8"))
    return "written" if text == old else "written, keeping the other changes it held"


def set_shared_index(root, blobs, modes):
    for path, blob in blobs.items():
        for _ in range(60):
            done = subprocess.run(["git", "--no-optional-locks", "-C", str(root), "update-index", "--add",
                                   "--cacheinfo", f"{modes[path]},{blob},{path}"], capture_output=True)
            if done.returncode == 0:
                break
            if b"index.lock" not in done.stderr:
                raise SystemExit(f"update-index {path}: {done.stderr.decode('utf-8', 'replace')}")
            time.sleep(1.0)
        else:
            return f"the index stayed locked for a minute at {path}; set the rest later with git reset -q -- <paths>"
    return f"the shared index's entries for the {len(blobs)} paths are the commit's blobs"


def commit(root, message_file):
    message = Path(message_file).read_bytes()
    if git(root, "symbolic-ref", "HEAD").decode().strip() != "refs/heads/main":
        raise SystemExit("HEAD is not main; nothing committed")
    head, data, old = contents(root)
    blobs = {path: git(root, "hash-object", "-w", "--stdin", data=d).decode().strip() for path, d in data.items()}
    # each file's mode as HEAD has it (build.sh may be executable); a new file's 100644
    modes = {}
    for path in data:
        line = git(root, "ls-tree", head, "--", path).decode().strip()
        modes[path] = line.split()[0] if line else "100644"
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))
        git(root, "read-tree", head, env=env)
        for path, blob in blobs.items():
            git(root, "update-index", "--add", "--cacheinfo", f"{modes[path]},{blob},{path}", env=env)
        tree = git(root, "write-tree", env=env).decode().strip()
    new = git(root, "commit-tree", tree, "-p", head, "-F", "-", data=message).decode().strip()
    git(root, "update-ref", "refs/heads/main", new, head)
    for path, d in data.items():
        same = git(root, "show", f"{new}:{path}") == d
        print(f"{path}: {'committed as written' if same else 'DIFFERS in the commit'}")
    for path in (PLAN, INDEX):
        print(f"{path} (working file): {write_working(root, path, data[path].decode('utf-8'), old[path])}")
    print(f"main {head[:8]} -> {new[:8]}")
    print(set_shared_index(root, blobs, modes))


def main():
    root = Path(sys.argv[1]).resolve()
    if "--commit" in sys.argv[2:]:
        commit(root, sys.argv[sys.argv.index("--commit") + 1])
        return
    head, data, old = contents(root)
    print(f"HEAD {head[:8]}: {len(data)} paths ready")


if __name__ == "__main__":
    main()
