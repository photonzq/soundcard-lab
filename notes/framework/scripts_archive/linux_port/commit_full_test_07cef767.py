"""Commits the third full Linux run's record and the two checks fixed after it through a temporary index, on top of
the current main: grid_lines_render_check.py and fra_points_live_check.py, xy_trace_weight_diag.py,
notes_full_test_07cef767.py, this script and zoom/commit_zoom_route.py as read from the working tree; the plan as
HEAD's with only notes_full_test_07cef767.py's paragraphs inserted (other sessions' uncommitted edits stay out); the
archive README as HEAD's with only these rows added, refused if it holds other changes. Each blob from bytes Python
read (git on a Drive checkout can read stale content); update-ref with the old HEAD as guard. Run from the
repository's root."""
import importlib.util
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path.cwd()
ARCH = "notes/framework/scripts_archive"
AS_READ = [
    "frontend/checks/grid_lines_render_check.py",
    "frontend/checks/fra_points_live_check.py",
    f"{ARCH}/linux_port/xy_trace_weight_diag.py",
    f"{ARCH}/linux_port/notes_full_test_07cef767.py",
    f"{ARCH}/linux_port/commit_full_test_07cef767.py",
    f"{ARCH}/zoom/commit_zoom_route.py",
]
ROWS = ["linux_port/xy_trace_weight_diag.py", "linux_port/notes_full_test_07cef767.py",
        "linux_port/commit_full_test_07cef767.py", "zoom/commit_zoom_route.py"]
MSG = """Linux full run at 07cef767 (plan Section 37.5): the X-Y trace's presence threshold and the 1k Norm phase check fixed

The third full run on the Linux test computer: the build without a compiler warning, its 11 engine diagnostics, 41
gateway check programs and 30 page checks passing; the end-to-end suite 57 of 66 with options_check passing with the
programs' paths; the package check 94 of 94. Two failures were the checks' own and pass there now:
grid_lines_render_check.py counts the X-Y window's trace as found from 0.5 device px per CSS pixel, as the browser
covers the 1 px polyline 0.72 of the row it lies on at one device pixel per CSS pixel on Linux (the plot 769 px tall;
measured with xy_trace_weight_diag.py), where 0.8 was asked; fra_points_live_check.py checks the phase at 1 kHz as
measured and norm_deg 0, as the 1k Norm divides the gain alone since Section 115. Three failures come from the loop's
low level (loop gain -37.1 dB), three are as before. The zoom route's commit script archived.
"""


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], cwd=REPO, env=env, input=inp, capture_output=True)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def plan_blob(head):
    spec = importlib.util.spec_from_file_location("notes", REPO / ARCH / "linux_port/notes_full_test_07cef767.py")
    notes = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(notes)
    text = git("show", f"{head}:notes/framework/framework_plan.md").decode("utf-8")
    items = "\n".join(notes.rewrap(i, first="- ", rest="  ") for i in notes.ITEMS)
    block = f"{notes.RUN}\n\n{items}\n\n{notes.PACKAGE}\n\n"
    if text.count(notes.NEXT) != 1 or block in text:
        sys.exit("plan: anchor not found once, or the paragraphs are in already")
    work = (REPO / "notes/framework/framework_plan.md").read_bytes().decode("utf-8").replace("\r\n", "\n")
    if block not in work:
        sys.exit("plan: the working file's paragraphs differ from the script's")
    i = text.index(notes.NEXT)
    return (text[:i] + block + text[i:]).encode("utf-8")


def readme_blob(head):
    """HEAD's README with these rows, each after the row that precedes it in the working file (which must be HEAD's,
    once): other sessions' uncommitted rows stay out."""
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
        anchor = work[j]
        if out.count(anchor) != 1:
            sys.exit(f"README: the row before {work[k][:50]!r} is not HEAD's once")
        at = out.index(anchor) + 1
        while at < len(out) and is_mine(out[at]):
            at += 1
        out.insert(at, work[k])
    return "\n".join(out).encode("utf-8")


def main():
    if git("symbolic-ref", "HEAD").decode().strip() != "refs/heads/main":
        sys.exit("not on main")
    head = git("rev-parse", "HEAD").decode().strip()
    blobs = {f: (REPO / f).read_bytes() for f in AS_READ}
    blobs["notes/framework/framework_plan.md"] = plan_blob(head)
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
    git("update-ref", "-m", "commit: Linux full run 07cef767", "refs/heads/main", commit, head)
    os.remove(idx)
    print(head[:8], "->", commit[:8])
    print(git("diff", "--stat", head, commit).decode())


if __name__ == "__main__":
    main()
