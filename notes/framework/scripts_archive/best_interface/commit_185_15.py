"""Plan 185.15, the Android build of the best interface (the text of section185_15.md beside this script, put at the end
of Section 185, before "## 186." if that section exists by then): gateway/src/preset.cpp, whose writer of the
interface picked last returns at once on Android instead of leaving its code out, committed with this subsection, its
rows in the scripts' index after the row of linux_compile_run.sh, the run script of the Android build and this
script, on main through a temporary index.

preset.cpp is committed as the working file holds it (line endings made LF), after a check that its HEAD blob is still
the one of 15dbc0d7, on which it was changed. The plan and the index are HEAD's text with their hunks alone, never the
working file. Main is moved only if it is still the HEAD read; the committed blobs are read back, the working files
of the plan and the index written, and only then are the shared index's entries set, waiting while another git process
holds the index's lock (up to a minute for each path) and never removing a lock.

Usage, from anywhere:
    python commit_185_15.py <repository root> [--check | --commit <message file>]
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
BASE = "15dbc0d7"  # main when the fix began: preset.cpp's HEAD blob must still be this commit's
CHANGED = ["gateway/src/preset.cpp"]
ADDED = []
SCRIPTS = [f"{FOLDER}/{name}" for name in ("section185_15.md", "linux_android_run.sh", "commit_185_15.py")]
ROW_AFTER = "| `best_interface/linux_compile_run.sh` |"
ROWS = [
    "| `best_interface/section185_15.md` | The text of plan 185.15, the best interface's Android build: the "
    "writer of the interface picked last returns at once on Android, and the APK built before and after, as "
    "`commit_185_15.py` puts it into the plan. | Historical |",
    "| `best_interface/linux_android_run.sh` | On the Linux test computer: `android/build_apk.sh --build "
    "--debuggable` on a tree in <work>/src, the build folders under <work>/android-root so that a second run "
    "rebuilds only what changed, HOME pointed at the folder holding HDF5 for the phone; the compiler's warnings "
    "counted; nothing installed. Arguments: the work folder, the Android home, the keystore, a label. "
    "| Its `logs/` |",
    "| `best_interface/commit_185_15.py` | The fix's commit: `preset.cpp`, plan 185.15 and these rows, on main "
    "through a temporary index; the shared index's entries set last, waiting for its lock. Arguments: the "
    "repository's root, `--check` or `--commit` and the message file. | Historical |",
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
    text = (root / FOLDER / "section185_15.md").read_bytes().decode("utf-8").replace("\r\n", "\n").strip("\n")
    if not text.startswith("### 185.15 "):
        raise SystemExit("section185_15.md does not start with its heading")
    if long_lines(text):
        raise SystemExit(f"section185_15.md: lines over 120 characters: {long_lines(text)}")
    return text


def with_hunks(text, path, root):
    """The text with this script's hunk for the path, or None when its anchor is not there exactly once."""
    if path == PLAN:
        if "\n### 185.15 " in text or "\n### 185.14 " not in text:
            return None
        sub = subsection(root)
        if "\n## 186. " in text:
            head, tail = text.split("\n## 186. ", 1)
            return head.rstrip("\n") + "\n\n" + sub + "\n\n## 186. " + tail
        return text.rstrip("\n") + "\n\n" + sub + "\n"
    lines = text.split("\n")
    at = [i for i, line in enumerate(lines) if line.startswith(ROW_AFTER)]
    if len(at) != 1 or any(line.startswith("| `best_interface/section185_15.md` |") for line in lines):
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
