"""The pages' half of the import of FRD, CSV and ZMA files (plan Section 169), the gateway's later changes, the notes
and the scripts, committed through a temporary index on top of main, main moved with the old HEAD as guard:

- the gateway's files, the new page files and the archived scripts whole from the working tree, the gateway's after a
  check that HEAD's blobs are still those of the milestone 461e9035;
- the page files and interfaces.md as the archived edit scripts make them from HEAD's blobs (each run on a copy in a
  temporary folder), which must equal the working files;
- framework_plan.md as HEAD's blob with section169_5.md put before Section 170; frontend/README.md as HEAD's blob with
  the paragraph of fra_import_check.js after fra_math_check.js's; the archive's README as HEAD's blob with the rows
  after the milestone's.

A shared file is written back only if the working file still equals HEAD's blob or already equals what was committed.

    python commit_import_pages.py MESSAGE_FILE [--update]     (from the repository's root)
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MILESTONE = "461e9035"
HERE = "notes/framework/scripts_archive/import_results"
GATEWAY = ["gateway/src/impedance.cpp", "gateway/src/impedance_calc.cpp", "gateway/src/impedance_calc.h",
           "gateway/src/ts_params.h", "gateway/checks/impedance_check.cpp"]
NEW = ["frontend/web/fra_import.js", "frontend/checks/fra_import_check.js"]
OWN = [f"{HERE}/{n}" for n in ("edit_impedance_page.py", "edit_impedance_page_check.py", "edit_fra_page.py",
                               "edit_fra_page_check.py", "edit_interfaces.py", "static_panels_shot.py",
                               "section169_5.md", "build_impedance_check.cmd", "commit_import_pages.py")]
# the edit scripts and the files each makes from HEAD's blobs
SCRIPTED = {
    "edit_impedance_page.py": ["frontend/web/impedance.html", "frontend/web/impedance.css",
                               "frontend/web/impedance.js"],
    "edit_impedance_page_check.py": ["frontend/checks/impedance_page_check.js"],
    "edit_fra_page.py": ["frontend/web/fra.html", "frontend/web/fra.js"],
    "edit_fra_page_check.py": ["frontend/checks/fra_page_check.js"],
    "edit_interfaces.py": ["notes/framework/interfaces.md"],
}
PLAN = "notes/framework/framework_plan.md"
FRONT_README = "frontend/README.md"
README = "notes/framework/scripts_archive/README.md"

FRONT_ANCHOR = """\
runs `fra_math.js` in Node: the loop margins and the group delay of an integrator with a delay, of a first-order
low-pass and of an integrator with a resonance, against their formulas.
"""
FRONT_ADD = """
```powershell
node frontend\\checks\\fra_import_check.js
```

runs the FRA page's reader of a response from a file (`fra_import.js`, framework_plan.md, Section 169) in Node: an FRD
file, a file of two columns, this page's own CSV files of Save and Save norm., semicolons, more than three columns,
points out of order, repeated or without a gain or a phase, a wrapped phase, the files it refuses with their reasons,
and the history entry it makes.
"""

ROW_ANCHOR = ("| `import_results/commit_gateway_zma.py` | The gateway's half of the ZMA import committed as a "
              "milestone through a temporary index. | Historical |\n")
OLD_BUILD_ROW = ("| `import_results/build_impedance_check.cmd` | Builds the gateway and its impedance check alone "
                 "in the release build folder that `build.ps1` configured. | `impedance_check.exe` |\n")
NEW_BUILD_ROW = ("| `import_results/build_impedance_check.cmd` | Builds the gateway and the checks of the import "
                 "(impedance, T/S, files) in the release build folder that `build.ps1` configured. | "
                 "The checks' programs |\n")
ROWS = """\
| `import_results/edit_impedance_page.py` | The Impedance page's Import ZMA… with its information, the message \
`device_import` and the page's size limit, the result bar, the T/S captures and the readouts an imported file has none \
for. | Historical |
| `import_results/edit_impedance_page_check.py` | The Impedance page check's block for the button Import ZMA… and \
its file. | Historical |
| `import_results/edit_fra_page.py` | The FRA page's Import… with its information listing the layouts read, the \
entry, the minimum phase asked of the gateway, the note line, the list's text, the result line and Save's name. \
| Historical |
| `import_results/edit_fra_page_check.py` | The FRA page check's block for the button Import… and the minimum \
phase. | Historical |
| `import_results/edit_interfaces.py` | interfaces.md, Sections 13.1 and 30.6, for the two imports. | Historical |
| `import_results/static_panels_shot.py` | Screenshots of the FRA and Impedance pages served without a gateway, to \
see the two buttons in their rows. | PNGs in a folder given |
| `import_results/section169_5.md` | The text of plan Section 169.5, what was built, as `commit_import_pages.py` puts \
it into the plan. | Historical |
| `import_results/commit_import_pages.py` | The pages' half, the gateway's later changes, the notes and these rows, \
committed through a temporary index. | Historical |
"""


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def norm(b):
    return b.replace(b"\r\n", b"\n")


def insert_once(text, anchor, add, where="after"):
    if text.count(anchor) != 1:
        sys.exit(f"anchor not found once: {anchor[:60]!r}")
    return text.replace(anchor, anchor + add if where == "after" else add + anchor)


def main():
    msg = Path(sys.argv[1]).read_text(encoding="utf-8")
    head = git("rev-parse", "HEAD").decode().strip()
    blobs, before = {}, {}
    for f in GATEWAY:
        if git("rev-parse", f"{MILESTONE}:{f}") != git("rev-parse", f"{head}:{f}"):
            sys.exit(f"{f}: changed on main since {MILESTONE}; merge by hand")
    for f in GATEWAY + NEW + OWN:
        data = norm(Path(f).read_bytes())
        if b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
        blobs[f] = data
    # the scripted files: the edit scripts run on HEAD's blobs in a temporary copy
    tmp = Path(tempfile.mkdtemp(prefix="scm-import-"))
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
                if made != norm(Path(f).read_bytes()):
                    sys.exit(f"{f}: the working file is not HEAD's blob with this work's edits; merge by hand")
                blobs[f] = made
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for f in (PLAN, FRONT_README, README):
        before[f] = git("show", f"{head}:{f}")
    sec = norm(Path(f"{HERE}/section169_5.md").read_bytes()).decode("utf-8")
    plan = before[PLAN].decode("utf-8")
    if "\n### 169.5 " in plan:
        sys.exit("plan: a Section 169.5 is there already")
    blobs[PLAN] = insert_once(plan, "\n## 170. ", "\n" + sec.rstrip("\n") + "\n", "before").encode("utf-8")
    blobs[FRONT_README] = insert_once(before[FRONT_README].decode("utf-8"), FRONT_ANCHOR, FRONT_ADD).encode("utf-8")
    readme = before[README].decode("utf-8")
    if "`import_results/commit_import_pages.py`" in readme:
        sys.exit("README: the rows are there already")
    readme = insert_once(readme, OLD_BUILD_ROW, "").replace(OLD_BUILD_ROW, NEW_BUILD_ROW)
    blobs[README] = insert_once(readme, ROW_ANCHOR, ROWS).encode("utf-8")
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
    git("update-ref", "-m", "commit: the import's pages and notes", "refs/heads/main", c, head)
    for f in (PLAN, FRONT_README, README):
        p = Path(f)
        work = p.read_bytes()
        if norm(work) == blobs[f]:
            continue
        if norm(work) != norm(before[f]):
            print(f"{f}: the working file differs from HEAD's blob before the commit: left as it is")
            continue
        p.write_bytes(blobs[f].replace(b"\n", b"\r\n") if b"\r\n" in work else blobs[f])
    r = subprocess.run(["git", "reset", "-q", "--", *blobs.keys()], capture_output=True)
    print("index:", "refreshed" if r.returncode == 0 else r.stderr.decode(errors="replace").strip())
    print("main ->", c[:8])


if __name__ == "__main__":
    main()
