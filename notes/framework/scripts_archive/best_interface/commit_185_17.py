"""Plan 185.17, the user's choice K3 as built (the text of section185_17.md beside this script, put at the end of
Section 185, before "## 186." if that section exists by then): the active channels kept on the host, the kept files
written by
the gateway's own program only, and the packages' README files on what the program keeps on the computer and how to
remove it. Committed on main through a temporary index, with its rows in the scripts' index after the row of
record_185_16.py.

The files that only this change touched are committed as the working tree holds them (line endings made LF), after a
check that each one's HEAD blob is still BASE's. interfaces.md, which another session was editing at the same time, is
HEAD's text with this change's two hunks alone, as are the plan and the scripts' index: never the working file. Main is
moved only if it is still the HEAD read; the committed blobs are read back, the working files of the plan and the index
written, and only then are the shared index's entries set, waiting while another git process holds the index's lock
(up to a minute for each path) and never removing a lock.

Usage, from anywhere:
    python commit_185_17.py <repository root> [--check | --commit <message file>]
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
BASE = "1bc23933"  # main when this change began
WORKING = [
    "gateway/src/correlation.cpp", "gateway/src/main.cpp", "gateway/src/modules.h", "gateway/src/preset.cpp",
    "gateway/src/preset.h", "gateway/checks/correlation_check.cpp", "frontend/web/settings.js",
    "packaging/README-windows.txt", "packaging/README-linux.txt", "notes/manual/manual_outline.md",
    f"{FOLDER}/linux_export.py", f"{FOLDER}/linux_compile_run.sh",
]
NEW = [f"{FOLDER}/{name}" for name in ("section185_17.md", "commit_185_17.py")]
IFACE_HUNKS = [
    ("**The state.** `correlation_settings` (null until a page sends its browser's copy, then the settings), "
     "`active_channels`\n"
     "(null until a page sends its table, then the table), `active` (`input_device`, `inputs`, `output_device`, "
     "`outputs`: the\n",
     "**The state.** `correlation_settings` (null until a page sends its browser's copy, then the settings), "
     "`active_channels`\n"
     "(the table the gateway took at its start from its data folder's `settings/active_channels.json`, else null "
     "until a\n"
     "page sends its table, then the table), `active` (`input_device`, `inputs`, `output_device`, `outputs`: the\n"),
    ("the reply. `{\"type\": \"correlation\", \"action\": \"clear\" | \"stop\" | \"continue\"}` sends code 26, refused "
     "while no entry\n"
     "runs.\n",
     "the reply. `{\"type\": \"correlation\", \"action\": \"clear\" | \"stop\" | \"continue\"}` sends code 26, refused "
     "while no entry\n"
     "runs.\n"
     "\n"
     "**The table kept on the host** (`framework_plan.md`, Sections 185.16 and 185.17). The gateway's own program "
     "writes the\n"
     "whole table to `settings/active_channels.json` in its data folder at each change, from a page or a preset, and "
     "takes\n"
     "that file when it starts, so that the table survives a restart without a page and is the same in every "
     "browser. A\n"
     "page's browser sends the table it kept only while the gateway holds none, which is then only at the first "
     "start\n"
     "without the file. A file that is not a table is refused with a console line, and the next change replaces it. "
     "The\n"
     "check programs keep nothing (`correlation_keep_table`, off unless `gateway/src/main.cpp` turns it on), and\n"
     "`correlation_check` uses a file of its own.\n"),
]
ROW_AFTER = "| `best_interface/record_185_16.py` |"
ROWS = [
    "| `best_interface/section185_17.md` | The text of plan 185.17, the user's choice K3 as built: the active channels "
    "kept on the host, the kept files written by the gateway's program only, and what the program keeps on the "
    "computer with its removal; as `commit_185_17.py` puts it into the plan. | Historical |",
    "| `best_interface/commit_185_17.py` | The change's commit: its files as the working tree holds them, "
    "`interfaces.md` as HEAD's text with its two hunks, plan 185.17 and these rows, on main through a temporary "
    "index; the shared index's entries set last, waiting for its lock. Arguments: the repository's root, `--check` "
    "or `--commit` and the message file. | Historical |",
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
    text = (root / FOLDER / "section185_17.md").read_bytes().decode("utf-8").replace("\r\n", "\n").strip("\n")
    if not text.startswith("### 185.17 "):
        raise SystemExit("section185_17.md does not start with its heading")
    if long_lines(text):
        raise SystemExit(f"section185_17.md: lines over 120 characters: {long_lines(text)}")
    return text


def with_hunks(text, path, root):
    """The text with this script's hunks for the path, or None when an anchor is not there exactly once."""
    if path == PLAN:
        if "\n### 185.17 " in text or "\n### 185.16 " not in text:
            return None
        sub = subsection(root)
        if "\n## 186. " in text:
            head, tail = text.split("\n## 186. ", 1)
            return head.rstrip("\n") + "\n\n" + sub + "\n\n## 186. " + tail
        return text.rstrip("\n") + "\n\n" + sub + "\n"
    if path == IFACE:
        for old, new in IFACE_HUNKS:
            if text.count(old) != 1:
                return None
            text = text.replace(old, new)
        return text
    lines = text.split("\n")
    at = [i for i, line in enumerate(lines) if line.startswith(ROW_AFTER)]
    if len(at) != 1 or any(line.startswith("| `best_interface/section185_17.md` |") for line in lines):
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
