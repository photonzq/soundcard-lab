"""Design A's cases as the user chose them (plan Section 173.4), committed through a temporary index on top of main,
main moved with the old HEAD as guard: the pages, the render check, the plan and interfaces.md as the archived edit
scripts make them from HEAD's blobs (each run on a copy in a temporary folder; a working file must equal that, or still
be HEAD's blob, which is then written over), the scripts, and their README rows after commit_section173.py's.

    python commit_cases_173.py MESSAGE_FILE [--update]     (from the repository's root)
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = "notes/framework/scripts_archive/auto_level_units"
OWN = [f"{HERE}/{n}" for n in ("edit_auto_level_units_2.py", "edit_render_check_2.py", "edit_notes_173_cases.py",
                               "commit_cases_173.py")]
SCRIPTED = {
    "edit_auto_level_units_2.py": ["frontend/web/auto_level_ui.js", "frontend/web/fra.js", "frontend/web/sweeps.js"],
    "edit_render_check_2.py": ["frontend/checks/auto_level_render_check.py"],
    "edit_notes_173_cases.py": ["notes/framework/framework_plan.md", "notes/framework/interfaces.md"],
}
README = "notes/framework/scripts_archive/README.md"
ANCHOR = ("| `auto_level_units/commit_section173.py` | Section 173, its figures, design A, the scripts and these rows, "
          "committed through a temporary index. | Historical |\n")
ROWS = """\
| `auto_level_units/edit_auto_level_units_2.py` | The user's cases of design A: the FRA popup's start level in the \
output's units, the Sweeps page's target in the units of the input held, the first re-expression left to the page. \
| Historical |
| `auto_level_units/edit_render_check_2.py` | The render check's cases: the FRA start level in dBV, the Sweeps target \
in dBV sent in dBFS. | Historical |
| `auto_level_units/edit_notes_173_cases.py` | Plan Section 173.4 with the user's choices, and interfaces.md, Section \
13.11. | Historical |
| `auto_level_units/commit_cases_173.py` | These, committed through a temporary index. | Historical |
"""


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def norm(b):
    return b.replace(b"\r\n", b"\n")


def main():
    msg = Path(sys.argv[1]).read_text(encoding="utf-8")
    head = git("rev-parse", "HEAD").decode().strip()
    blobs, before = {}, {}
    for f in OWN:
        data = norm(Path(f).read_bytes())
        if b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
        blobs[f] = data
    tmp = Path(tempfile.mkdtemp(prefix="scm-173b-"))
    try:
        for script, files in SCRIPTED.items():
            for f in files:
                (tmp / f).parent.mkdir(parents=True, exist_ok=True)
                (tmp / f).write_bytes(git("show", f"{head}:{f}"))
            r = subprocess.run([sys.executable, f"{HERE}/{script}", str(tmp)], capture_output=True)
            if r.returncode:
                sys.exit(f"{script}: {r.stderr.decode(errors='replace')}{r.stdout.decode(errors='replace')}")
            for f in files:
                made = norm((tmp / f).read_bytes())
                work = norm(Path(f).read_bytes())
                if work != made and work != norm(git("show", f"{head}:{f}")):
                    sys.exit(f"{f}: the working file is neither HEAD's blob nor HEAD's with this work's edits")
                blobs[f] = made
                before[f] = git("show", f"{head}:{f}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    before[README] = git("show", f"{head}:{README}")
    readme = before[README].decode("utf-8")
    if "`auto_level_units/commit_cases_173.py`" in readme or readme.count(ANCHOR) != 1:
        sys.exit("README: the rows are there already, or the anchor row is not there once")
    blobs[README] = readme.replace(ANCHOR, ANCHOR + ROWS).encode("utf-8")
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
    git("update-ref", "-m", "commit: design A's cases", "refs/heads/main", c, head)
    for f, old in before.items():
        p = Path(f)
        work = p.read_bytes()
        if norm(work) == blobs[f]:
            continue
        if norm(work) != norm(old):
            print(f"{f}: the working file differs from HEAD's blob before the commit: left as it is")
            continue
        p.write_bytes(blobs[f].replace(b"\n", b"\r\n") if b"\r\n" in work else blobs[f])
    r = subprocess.run(["git", "reset", "-q", "--", *blobs.keys()], capture_output=True)
    print("index:", "refreshed" if r.returncode == 0 else r.stderr.decode(errors="replace").strip())
    print("main ->", c[:8])


if __name__ == "__main__":
    main()
