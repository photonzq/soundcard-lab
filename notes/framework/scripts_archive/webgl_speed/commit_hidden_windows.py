"""Plan Section 156.18's choices built (the user's): the 3D and X-Y windows say in their hellos when hidden, the
main page counts a hidden window as open without the 3 s rule, the X-Y window hidden is handed nothing and its traces
and picture are not asked for on its account, its grading kept on, and the main page's spectrogram and the 3D window
keep the rows that come while hidden and reduce them at the first draw after they show. The code, the checks and
interfaces.md as they are in the working tree, the plan with section156_18_hidden.md and section156_18_built.md put at
the end of 156.18, and the archive's README rows, committed through a temporary index on top of main, main moved with
the old HEAD as guard.

A working file is refused if HEAD's blob differs from the one the change was made on (BASE), or if it holds NUL bytes (a
stale read of Drive). The plan and the README are made from HEAD's blobs; afterwards each is written back only if the
working file still equals HEAD's blob as it was before the commit, and is reported when it already equals the commit's.

    python commit_hidden_windows.py MESSAGE_FILE [--update]     (from the repository's root)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = "859cc579"
HERE = "notes/framework/scripts_archive/webgl_speed"
CODE = ["frontend/web/app.js", "frontend/web/waterfall.js", "frontend/web/xy.js", "frontend/checks/page_logic_check.js",
        "frontend/checks/waterfall_page_check.js", "notes/framework/interfaces.md"]
OWN = [f"{HERE}/commit_hidden_windows.py", f"{HERE}/section156_18.md", f"{HERE}/section156_18_hidden.md",
       f"{HERE}/section156_18_built.md", f"{HERE}/edit_views_row_hidden.py", f"{HERE}/rewrap_xy_open_paragraph.py"]
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"

ROW_AFTER = "| `webgl_speed/commit_section156_18_wrap.py` |"
ROWS = [
    "| `webgl_speed/section156_18_hidden.md` | The paragraph of plan Section 156.18 on detecting a hidden window"
    " and what each window could stop, put at the end of 156.18 by `commit_hidden_windows.py`. | Historical |",
    "| `webgl_speed/section156_18_built.md` | The paragraph of plan Section 156.18 on what was built of the user's"
    " choices and what the checks found, put after the one above. | Historical |",
    "| `webgl_speed/edit_views_row_hidden.py` | `interfaces.md`'s `views` row: the X–Y window's traces and picture not"
    " asked for while it says it is hidden, the 3D window's rows asked for hidden or not. | Historical |",
    "| `webgl_speed/rewrap_xy_open_paragraph.py` | `interfaces.md`, Section 33.2: the paragraph on when the X–Y window"
    " counts as open, wrapped again at 120 characters, its words checked unchanged. | Historical |",
    "| `webgl_speed/commit_hidden_windows.py` | The code, the checks, `interfaces.md`, plan Section 156.18's two"
    " paragraphs and these rows, committed through a temporary index; a working file is written back only if it still equals"
    " HEAD's blob. | Historical |",
]


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def plan_edit(text):
    add = "".join(Path(f"{HERE}/{n}").read_bytes().decode("utf-8").replace("\r\n", "\n")
                  for n in ("section156_18_hidden.md", "section156_18_built.md"))
    if "**Detecting a hidden window" in text:
        sys.exit("plan: the paragraphs are there already")
    anchor = "  either, so this closes the gap only while the spectrogram is shown.\n"
    if text.count(anchor) != 1:
        sys.exit("plan: the end of 156.18 not found once")
    return text.replace(anchor, anchor + add)


def readme_edit(text):
    if "`webgl_speed/commit_hidden_windows.py`" in text:
        sys.exit("README: the rows are there already")
    lines = text.split("\n")
    at = [k for k, l in enumerate(lines) if l.startswith(ROW_AFTER)]
    if len(at) != 1:
        sys.exit("README: the 156.18 wrap row not found once")
    lines[at[0] + 1:at[0] + 1] = ROWS
    return "\n".join(lines)


def main():
    msg = Path(sys.argv[1]).read_text(encoding="utf-8")
    head = git("rev-parse", "HEAD").decode().strip()
    for f in CODE:
        a = subprocess.run(["git", "rev-parse", f"{BASE}:{f}"], capture_output=True).stdout.strip()
        b = subprocess.run(["git", "rev-parse", f"{head}:{f}"], capture_output=True).stdout.strip()
        if a != b:
            sys.exit(f"{f}: changed on main since {BASE}; merge by hand")
    blobs = {}
    for f in CODE + OWN:
        data = Path(f).read_bytes().replace(b"\r\n", b"\n")
        if b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
        blobs[f] = data
    before = {f: git("show", f"{head}:{f}") for f in (PLAN, README)}
    blobs[PLAN] = plan_edit(before[PLAN].decode("utf-8")).encode("utf-8")
    blobs[README] = readme_edit(before[README].decode("utf-8")).encode("utf-8")
    fd, idx = tempfile.mkstemp(prefix="scm-index-")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", head, env=env)
    for f, data in blobs.items():
        mode = (git("ls-tree", head, "--", f).decode().split() or ["100644"])[0]
        sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{f}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    os.remove(idx)
    print("commit", c, "on", head[:8])
    print(git("diff", "--stat", head, c).decode())
    if "--update" not in sys.argv:
        return
    git("update-ref", "-m", "commit: hidden windows (plan Section 156.18)", "refs/heads/main", c, head)
    for f in (PLAN, README):
        p = Path(f)
        work = p.read_bytes()
        norm = work.replace(b"\r\n", b"\n")
        if norm == blobs[f]:
            print(f"{f}: the working file equals the commit's blob")
            continue
        if norm != before[f]:
            print(f"{f}: the working file differs from HEAD's blob before the commit (another session's edit?): left "
                  "as it is; bring it to the new HEAD by hand")
            continue
        p.write_bytes(blobs[f].replace(b"\n", b"\r\n") if b"\r\n" in work else blobs[f])
    git("reset", "-q", "--", *blobs.keys())
    print("main ->", c[:8])


if __name__ == "__main__":
    main()
