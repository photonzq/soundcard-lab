"""Plan 186.9, the ways G2 and G3 of Section 186.6 as built (the text of section186_9.md beside this script, put at the
end of Section 186, before "## 187." if that section exists by then): a page's queue starts with its gap flag set and
sets it again when the page asks for the spectrogram's rows again; the main page reads each message's time0, flags a
gap and keeps its length, which the spectrogram's cursor readout gives. Committed on main through a temporary index,
with its rows in the scripts' index after the row of record_section186.py.

The files that only this change touched are committed as the working tree holds them (line endings made LF), after a
check that each one's HEAD blob is still BASE's. interfaces.md and the manual's Chapter 5, which other sessions may be
editing, are HEAD's text with this change's hunk alone, as are the plan and the scripts' index: never the working file.
Main is moved only if it is still the HEAD read; the committed blobs are read back, the working files of the shared
documents written, and only then are the shared index's entries set, waiting while another git process holds the
index's lock (up to a minute for each path) and never removing a lock.

Usage, from anywhere:
    python commit_186_9.py <repository root> [--check | --commit <message file>]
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
MANUAL = "notes/manual/ch05_main_page.md"
FOLDER = "notes/framework/scripts_archive/hidden_pages"
BASE = "6a090488"  # main when this change began
WORKING = [
    "gateway/src/server.cpp", "gateway/src/gw.h", "gateway/checks/queue_check.cpp", "frontend/web/app.js",
    "frontend/checks/page_logic_check.js",
]
NEW = [f"{FOLDER}/{name}" for name in ("section186_9.md", "commit_186_9.py")]
IFACE_HUNKS = [
    ("break of Section 8's spectrogram layout), in a copy for that page, so that the page's history shows the gap where "
     "it is.\n"
     "Lock-in frames dropped show as a forward jump of `x0`, across which the page draws on (Section 8); a dropped "
     "`meters`\n",
     "break of Section 8's spectrogram layout), in a copy for that page, so that the page's history shows the gap where "
     "it is.\n"
     "The first rows of a new connection, and the first after a page asks for the rows again (its `views` adds\n"
     "`spectrogram`), carry the flag as well, since a page that connects or asks again may hold rows from before the "
     "pause\n"
     "(framework_plan.md, Section 186.6, the way G2). The main page also reads each message's `time0`: where it lies "
     "more than\n"
     "half a row interval after the time that follows on from the page's newest row, the page flags the message's "
     "first row\n"
     "itself, in the message that it hands on to the 3D window too, and keeps the gap's length, which the spectrogram's "
     "cursor\n"
     "readout gives within 4 pixels of the break's tick (\"gap 12.5 s\", or \"break\" where no length is known). A "
     "time that goes\n"
     "back, as at a new stream, whose first row the spectrogram flags itself, and a break inside the last message, "
     "after which\n"
     "the rows' times are not known, only set the time that the next message follows on from (the way G3, Eq. 589).\n"
     "Lock-in frames dropped show as a forward jump of `x0`, across which the page draws on (Section 8); a dropped "
     "`meters`\n"),
]
MANUAL_HUNKS = [
    ("in the right margin, and a short tick on the time axis marks each break in the data. [@fig:main-spectrogram] "
     "shows\n"
     "the panel.\n",
     "in the right margin, and a short tick on the time axis marks each break in the data: a pause of the input, rows "
     "that\n"
     "the connection could not carry, or a page that the browser froze or that connected again. With the pointer near "
     "a tick,\n"
     "the cursor readout gives the gap's length, for example \"gap 12.5 s\", or \"break\" where no length is known.\n"
     "[@fig:main-spectrogram] shows the panel.\n"),
]
ROW_AFTER = "| `hidden_pages/record_section186.py` |"
ROWS = [
    "| `hidden_pages/section186_9.md` | The text of plan 186.9, the ways G2 and G3 as built: a page's queue starts with "
    "its gap flag set and sets it again when the page asks for the spectrogram's rows again; the main page reads each "
    "message's time0, flags a gap and keeps its length for the cursor's readout; as `commit_186_9.py` puts it into the "
    "plan. | Historical |",
    "| `hidden_pages/commit_186_9.py` | The change's commit: its code and check files as the working tree holds them, "
    "`interfaces.md` and the manual's Chapter 5 as HEAD's text with their hunks, plan 186.9 and these rows, on main "
    "through a temporary index; the shared index's entries set last, waiting for its lock. Arguments: the repository's "
    "root, `--check` or `--commit` and the message file. | Historical |",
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
    text = (root / FOLDER / "section186_9.md").read_bytes().decode("utf-8").replace("\r\n", "\n").strip("\n")
    if not text.startswith("### 186.9 "):
        raise SystemExit("section186_9.md does not start with its heading")
    if long_lines(text):
        raise SystemExit(f"section186_9.md: lines over 120 characters: {long_lines(text)}")
    return text


def apply(text, hunks):
    for old, new in hunks:
        if text.count(old) != 1:
            return None
        text = text.replace(old, new)
    return text


def with_hunks(text, path, root):
    """The text with this script's hunks for the path, or None when an anchor is not there exactly once."""
    if path == PLAN:
        if "\n### 186.9 " in text or "\n### 186.8 " not in text:
            return None
        sub = subsection(root)
        if "\n## 187. " in text:
            head, tail = text.split("\n## 187. ", 1)
            return head.rstrip("\n") + "\n\n" + sub + "\n\n## 187. " + tail
        return text.rstrip("\n") + "\n\n" + sub + "\n"
    if path == IFACE:
        return apply(text, IFACE_HUNKS)
    if path == MANUAL:
        return apply(text, MANUAL_HUNKS)
    lines = text.split("\n")
    at = [i for i, line in enumerate(lines) if line.startswith(ROW_AFTER)]
    if len(at) != 1 or any(line.startswith("| `hidden_pages/section186_9.md` |") for line in lines):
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
    for path in (PLAN, INDEX, IFACE, MANUAL):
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
    for path in (PLAN, INDEX, IFACE, MANUAL):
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
    for path in (PLAN, INDEX, IFACE, MANUAL):
        print(f"  {path}: {data[path].decode('utf-8').count(chr(10)) - old[path].count(chr(10))} lines added")


if __name__ == "__main__":
    main()
