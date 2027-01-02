"""Plan 185.18, the checks kept apart from the user's data folder (the text of section185_18.md beside this script, put
at the end of Section 185, before "## 186."): the gateway's option --data-dir, a temporary data folder for every live
check (gateway_cmd.py), every gateway check program (check_data_dir.cpp) and the package checks' launcher. Committed
on main through a temporary index, with its rows in the scripts' index after the row of commit_185_17.py.

The files that only this change touched are committed as the working tree holds them (line endings made LF), after a
check that each one's HEAD blob is still BASE's (a new file: that HEAD has none). interfaces.md, which other sessions
may be editing, is HEAD's text with this change's hunk alone, as are the plan and the scripts' index: never the working
file. Main is moved only if it is still the HEAD read; the committed blobs are read back, the working files of the
shared documents written, and only then are the shared index's entries set, waiting while another git process holds
the index's lock (up to a minute for each path) and never removing a lock.

Usage, from anywhere:
    python commit_185_18.py <repository root> [--check | --commit <message file>]
"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PLAN = "notes/framework/framework_plan.md"
INDEX = "notes/framework/scripts_archive/README.md"
IFACE = "notes/framework/interfaces.md"
FOLDER = "notes/framework/scripts_archive/best_interface"
BASE = "1f163177"  # main when this change began
WORKING = [
    "gateway/src/main.cpp", "gateway/src/record_files.cpp", "gateway/src/record_files.h", "gateway/CMakeLists.txt",
    "gateway/README.md", "frontend/checks/gateway_cmd.py", "frontend/checks/files_live_check.py",
    "frontend/checks/mdns_live_check.py", "frontend/checks/zoom_route_live_check.py", "frontend/checks/options_check.py",
    "frontend/README.md", "packaging/package_check_windows.py", "packaging/package_check_linux.py",
]
NEW = ["gateway/checks/check_data_dir.cpp"] + [f"{FOLDER}/{name}" for name in ("section185_18.md", "commit_185_18.py")]
IFACE_HUNKS = [
    ("- **The data folder** is the recorder's folder (Section 15.5; `soundcard-recordings` in the user's home folder "
     "unless\n"
     "  the Record panel names another). Recordings lie at its top level as the recorder writes them, snapshots in\n"
     "  `snapshots/NAME/`. Nothing outside it is listed, read or deleted: every name a page sends is matched against "
     "these\n"
     "  patterns (letters, digits, dots, hyphens and underscores) and resolved inside the folder.\n",
     "- **The data folder** is the recorder's folder (Section 15.5; `soundcard-recordings` in the user's home folder, or "
     "the\n"
     "  folder the gateway's `--data-dir` names, unless the Record panel names another; the checks give every gateway "
     "they\n"
     "  start a temporary one, framework_plan.md, Section 185.18). Recordings lie at its top level as the recorder "
     "writes\n"
     "  them, snapshots in `snapshots/NAME/`. Nothing outside it is listed, read or deleted: every name a page sends is\n"
     "  matched against these patterns (letters, digits, dots, hyphens and underscores) and resolved inside the "
     "folder.\n"),
]
ROW_AFTER = "| `best_interface/commit_185_17.py` |"
ROWS = [
    "| `best_interface/section185_18.md` | The text of plan 185.18: the checks used the user's data folder (the live "
    "checks' gateways, `meters_check`'s Meters log); every check now keeps a folder of its own (`--data-dir`, "
    "`gateway_cmd.py`, `check_data_dir.cpp`, the package checks' launcher); as `commit_185_18.py` puts it into the "
    "plan. | Historical |",
    "| `best_interface/commit_185_18.py` | The change's commit: its code, check and document files as the working tree "
    "holds them, `interfaces.md` as HEAD's text with its hunk, plan 185.18 and these rows, on main through a temporary "
    "index; the shared index's entries set last, waiting for its lock. Arguments: the repository's root, `--check` or "
    "`--commit` and the message file. | Historical |",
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
    text = (root / FOLDER / "section185_18.md").read_bytes().decode("utf-8").replace("\r\n", "\n").strip("\n")
    if not text.startswith("### 185.18 ") or "<!--" in text:
        raise SystemExit("section185_18.md does not start with its heading, or holds a placeholder")
    if long_lines(text):
        raise SystemExit(f"section185_18.md: lines over 120 characters: {long_lines(text)}")
    return text


def with_hunks(text, path, root):
    """The text with this script's hunks for the path, or None when an anchor is not there exactly once."""
    if path == PLAN:
        if "\n### 185.18 " in text or "\n### 185.17 " not in text or text.count("\n## 186. ") != 1:
            return None
        head, tail = text.split("\n## 186. ", 1)
        return head.rstrip("\n") + "\n\n" + subsection(root) + "\n\n## 186. " + tail
    if path == IFACE:
        for old, new in IFACE_HUNKS:
            if text.count(old) != 1:
                return None
            text = text.replace(old, new)
        return text
    lines = text.split("\n")
    at = [i for i, line in enumerate(lines) if line.startswith(ROW_AFTER)]
    if len(at) != 1 or any(line.startswith("| `best_interface/section185_18.md` |") for line in lines):
        return None
    return "\n".join(lines[:at[0] + 1] + ROWS + lines[at[0] + 1:])


def contents(root):
    head = git(root, "rev-parse", "HEAD").decode().strip()
    out, old = {}, {}
    for path in WORKING:
        if git(root, "rev-parse", f"{BASE}:{path}") != git(root, "rev-parse", f"HEAD:{path}"):
            raise SystemExit(f"{path} changed on main since {BASE}: nothing committed")
        out[path] = (root / path).read_bytes().replace(b"\r\n", b"\n")
    for path in NEW:
        if subprocess.run(["git", "-C", str(root), "cat-file", "-e", f"HEAD:{path}"],
                          capture_output=True).returncode == 0:
            raise SystemExit(f"{path} is in HEAD already: nothing committed")
        out[path] = (root / path).read_bytes().replace(b"\r\n", b"\n")
    for path in (PLAN, INDEX, IFACE):
        old[path] = git(root, "show", "HEAD:" + path).decode("utf-8")
        new = with_hunks(old[path], path, root)
        if new is None:
            raise SystemExit(f"{path}: HEAD's text has no single anchor, or holds the hunk already")
        if path != PLAN and long_lines(new) != long_lines(old[path]):
            raise SystemExit(f"{path}: new lines over 120 characters: "
                             f"{[x for x in long_lines(new) if x not in long_lines(old[path])]}")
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
        target.write_bytes((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))
        return "written"
    result = with_hunks(text, path, root)
    if result is None:
        return "left as it is: it holds other changes, this change's among them"
    target.write_bytes((result.replace("\n", "\r\n") if crlf else result).encode("utf-8"))
    return "written, keeping the other changes it held"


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
    for path in (PLAN, INDEX, IFACE):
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
    for path in (PLAN, INDEX, IFACE):
        print(f"  {path}: {data[path].decode('utf-8').count(chr(10)) - old[path].count(chr(10))} lines added")


if __name__ == "__main__":
    main()
