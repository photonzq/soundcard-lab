"""Commits the four failures fixed after the third full Linux run through a temporary index, on top of the current main:
the engine's name for the shared stream, the three checks and the scripts as read from the working tree; the plan,
interfaces.md and preset_file_format.md as HEAD's with only notes_check_fixes_07cef767.py's and
default_device_name_notes.py's edits applied; the archive README as HEAD's with only these rows, each after the row
that precedes it in the working file. Other sessions' uncommitted edits stay out. Each blob from bytes Python read (git
on a Drive checkout can read stale content); update-ref with the old HEAD as guard. Run from the repository's root."""
import importlib.util
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path.cwd()
ARCH = "notes/framework/scripts_archive"
LP = f"{ARCH}/linux_port"
AS_READ = [
    "engine/src/alsa_stream.cpp",
    "frontend/checks/loopback_page_check.py",
    "frontend/checks/pages_header_check.py",
    "frontend/checks/histogram_live_check.py",
    f"{LP}/loopback_min_gain.py",
    f"{LP}/pages_header_check_update.py",
    f"{LP}/default_device_name_notes.py",
    f"{LP}/notes_check_fixes_07cef767.py",
    f"{LP}/commit_check_fixes_07cef767.py",
]
ROWS = ["linux_port/loopback_min_gain.py", "linux_port/pages_header_check_update.py",
        "linux_port/default_device_name_notes.py", "linux_port/notes_check_fixes_07cef767.py",
        "linux_port/commit_check_fixes_07cef767.py"]
MSG = """Linux: the shared stream takes the device list's name; loopback, header and histogram checks fixed (plan Section 37.5)

After the third full run at 07cef767, on the user's word: the Linux shared stream named itself "Default input" while
the device list names it "Default input (PipeWire)", so a preset saved in shared mode skipped its own audio interface
when loaded on the same computer; alsa_stream.cpp now gives the open stream the list's name (interfaces.md 27.3,
preset_file_format.md). loopback_page_check.py takes any loop gain at 1 kHz from -40 dB up (--min-loop-gain, the
user's limit) and checks the FRA's gain against the tone's within 1 dB; pages_header_check.py expects the remote mark
span#hdr-remote in the outline and writes a Stop reply longer than the messages' room; histogram_live_check.py takes
the first message at least 1 s after Hold off. All four pass on the Linux computer's loop, the engine rebuilt without a
warning. Plan Section 37.5 records them and corrects the third run's sentence on the preset check.
"""


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], cwd=REPO, env=env, input=inp, capture_output=True)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def load(name):
    spec = importlib.util.spec_from_file_location(name, REPO / LP / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def edited(head, path, edits):
    """HEAD's file with the edits, each of whose results must be in the working file as well."""
    text = git("show", f"{head}:{path}").decode("utf-8")
    work = (REPO / path).read_bytes().decode("utf-8").replace("\r\n", "\n")
    for old, new in edits:
        if text.count(old) != 1:
            sys.exit(f"{path}: anchor found {text.count(old)} times in HEAD's: {old[:60]!r}")
        if new not in work:
            sys.exit(f"{path}: the working file lacks the edit {new[:60]!r}")
        text = text.replace(old, new)
    return text.encode("utf-8")


def readme_blob(head):
    head_lines = git("show", f"{head}:{ARCH}/README.md").decode("utf-8").split("\n")
    work = (REPO / ARCH / "README.md").read_bytes().decode("utf-8").replace("\r\n", "\n").split("\n")
    is_mine = lambda ln: any(ln.startswith(f"| `{r}` |") for r in ROWS)  # noqa: E731
    mine = [k for k, ln in enumerate(work) if is_mine(ln)]
    if len(mine) != len(ROWS):
        sys.exit(f"README: {len(mine)} of {len(ROWS)} rows found")
    out = list(head_lines)
    for k in mine:
        j = k - 1
        while is_mine(work[j]):
            j -= 1
        if out.count(work[j]) != 1:
            sys.exit(f"README: the row before {work[k][:50]!r} is not HEAD's once")
        at = out.index(work[j]) + 1
        while at < len(out) and is_mine(out[at]):
            at += 1
        out.insert(at, work[k])
    return "\n".join(out).encode("utf-8")


def main():
    if git("symbolic-ref", "HEAD").decode().strip() != "refs/heads/main":
        sys.exit("not on main")
    head = git("rev-parse", "HEAD").decode().strip()
    blobs ={f: (REPO / f).read_bytes() for f in AS_READ}
    plan_fix = load("notes_check_fixes_07cef767")
    names = load("default_device_name_notes")
    blobs["notes/framework/framework_plan.md"] = edited(head, "notes/framework/framework_plan.md", plan_fix.EDITS)
    for path, edits in names.EDITS.items():
        blobs[path] = edited(head, path, edits)
    blobs[f"{ARCH}/README.md"] = readme_blob(head)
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
    commit = git("commit-tree", tree, "-p", head, "-F", "-", inp=MSG.encode()).decode().strip()
    git("update-ref", "-m", "commit: Linux check fixes after 07cef767", "refs/heads/main", commit, head)
    os.remove(idx)
    print(head[:8], "->", commit[:8])
    print(git("diff", "--stat", head, commit).decode())


if __name__ == "__main__":
    main()
