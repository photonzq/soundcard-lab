"""Plan Section 147.8, the last two folder walks that could throw, placed after Section 147.7; this script's row in
scripts_archive/README.md. Each edit is a
function of a file's text: applied to the working files (no option) or, with --commit MESSAGE_FILE, to HEAD's blobs,
committed with this script through a temporary index on top of main (update-ref with the old HEAD as guard). Run from
the repository's root."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path.cwd()
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
SELF = "notes/framework/scripts_archive/preset_robustness/notes_section147_8.py"

SECTION = """### 147.8 The last two folder walks that could throw

Section 147.6 named two more folder walks that stepped with the form of `directory_iterator` that throws: the lock-in's
history on disk and the Meters log, which each delete an earlier run's segment files when they first write into a data
folder (`remove_leftovers` in `lockin_disk.cpp` and `meters_log.cpp`). A folder that failed while it was read, such as
a network share that drops or a disk taken out, threw there. Since fix E the main loop's boundary caught it, but that
pass's frames or values were not written, and the earlier run's files stayed, since the folder is recorded as current
before the walk. Both walks now take each step with an error code, as the calibration's listing does, and end the walk
instead of throwing (abb285c2). No walk of the throwing form remains in the gateway: the Files page's and the tables'
recursive walks already took error codes. `lockin_disk_check` (66 checks) and `meters_log_check` (140) pass, the
earlier run's file removed in both.
"""

ROW_AFTER = "| `preset_robustness/notes_section147_7.py` |"
ROW = ("| `preset_robustness/notes_section147_8.py` | Plan Section 147.8 (the lock-in history's and the Meters log's "
       "folder walks step with an error code) after Section 147.7, and this row; "
       "`--commit MESSAGE_FILE` commits HEAD's blobs with the edits through a temporary index. Run from the "
       "repository's root. | Historical |")


def plan_edit(text):
    if "### 147.8 " in text:
        sys.exit("plan: a Section 147.8 is there already")
    i = text.index("### 147.7 ")
    j = text.find("\n## ", i)
    if j < 0:
        return text.rstrip("\n") + "\n\n" + SECTION
    return text[:j + 1] + SECTION + "\n" + text[j + 1:]


def readme_edit(text):
    lines = text.split("\n")
    if ROW in lines:
        sys.exit("README: the row is there already")
    at = [k for k, ln in enumerate(lines) if ln.startswith(ROW_AFTER)]
    if len(at) != 1:
        sys.exit("README: the anchor row not found once")
    lines.insert(at[0] + 1, ROW)
    return "\n".join(lines)


EDITS = {PLAN: plan_edit, README: readme_edit}


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], cwd=REPO, env=env, input=inp, capture_output=True)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def main():
    if "--commit" not in sys.argv[1:]:
        for path, fn in EDITS.items():
            p = REPO / path
            raw = p.read_bytes().decode("utf-8")
            crlf = "\r\n" in raw
            out = fn(raw.replace("\r\n", "\n"))
            p.write_bytes((out.replace("\n", "\r\n") if crlf else out).encode("utf-8"))
            print("written", path)
        return
    msg = Path(sys.argv[sys.argv.index("--commit") + 1]).read_text(encoding="utf-8")
    head = git("rev-parse", "HEAD").decode().strip()
    blobs = {path: fn(git("show", f"{head}:{path}").decode("utf-8")).encode("utf-8") for path, fn in EDITS.items()}
    blobs[SELF] = (REPO / SELF).read_bytes().replace(b"\r\n", b"\n")
    fd, idx = tempfile.mkstemp(prefix="scm-index-")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", head, env=env)
    for f, data in blobs.items():
        if b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
        sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"100644,{sha},{f}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    git("update-ref", "-m", "commit: plan Section 147.8", "refs/heads/main", c, head)
    os.remove(idx)
    print(head[:8], "->", c[:8])
    print(git("diff", "--stat", head, c).decode())


if __name__ == "__main__":
    main()
