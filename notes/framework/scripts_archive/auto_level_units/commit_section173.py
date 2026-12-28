"""Plan Section 173 and design A as built, committed through a temporary index on top of main, main moved with the old
HEAD as guard:

- the page files, the render check and interfaces.md as the archived edit scripts make them from HEAD's blobs (each run
  on a copy in a temporary folder); a working file must equal that, or still be HEAD's blob, which is then written over;
- framework_plan.md as HEAD's blob with section173.md at its end, after Section 172; Figures 497 and 498's PNGs; the
  scripts; the archive's README with this folder's block at its end.

The plan and the README are written back only if the working file still equals HEAD's blob before the commit.

    python commit_section173.py MESSAGE_FILE [--update]     (from the repository's root)
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = "notes/framework/scripts_archive/auto_level_units"
OWN = [f"{HERE}/{n}" for n in ("section173.md", "fig_auto_level_units.py", "fig_output_curve.py",
                               "edit_auto_level_units.py", "edit_render_check.py", "edit_interfaces_173.py",
                               "commit_section173.py")]
PNGS = ["notes/framework/figures/framework_auto_level_units.png",
        "notes/framework/figures/framework_output_curve_open_loop.png"]
SCRIPTED = {
    "edit_auto_level_units.py": ["frontend/web/auto_level_ui.js", "frontend/web/fra.js"],
    "edit_render_check.py": ["frontend/checks/auto_level_render_check.py"],
    "edit_interfaces_173.py": ["notes/framework/interfaces.md"],
}
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
README_BLOCK = """
## The automatic level's target in the page's units (`auto_level_units/`, plan Section 173)

| Script | What it does | Output |
|---|---|---|
| `auto_level_units/section173.md` | The text of plan Section 173, as `commit_section173.py` puts it into the plan. \
| Historical |
| `auto_level_units/fig_auto_level_units.py` | Figure 497: design A, the target in the page's units held by the \
engine's loop, a flow diagram with `flow_style.py` whose layout check passes. | `figures/framework_auto_level_units.png` |
| `auto_level_units/fig_output_curve.py` | Figure 498: design C, an output curve setting each point's drive, open loop, \
a flow diagram with `flow_style.py` whose layout check passes. | `figures/framework_output_curve_open_loop.png` |
| `auto_level_units/edit_auto_level_units.py` | Design A in `auto_level_ui.js` (the option `units(hold)` and the method \
`syncUnits()`) and `fra.js` (the held input's offset and unit). | Historical |
| `auto_level_units/edit_render_check.py` | The FRA case of `auto_level_render_check.py`: the target in dBV through a \
factor of 1 V/FS, sent in dBFS, back in dBFS for an input without a factor. | Historical |
| `auto_level_units/edit_interfaces_173.py` | interfaces.md, Section 13.11: the target in the page's units. | \
Historical |
| `auto_level_units/commit_section173.py` | Section 173, its figures, design A, the scripts and these rows, committed \
through a temporary index. | Historical |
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
    for f in PNGS:
        png = Path(f).read_bytes()
        if not (png.startswith(b"\x89PNG\r\n\x1a\n") and png[-12:-4] == b"\0\0\0\0IEND"):
            sys.exit(f"{f}: not a whole PNG (a stale read?)")
        blobs[f] = png
    tmp = Path(tempfile.mkdtemp(prefix="scm-173-"))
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
    for f in (PLAN, README):
        before[f] = git("show", f"{head}:{f}")
    plan = before[PLAN].decode("utf-8")
    if "\n## 173. " in plan or "\n## 172. " not in plan:
        sys.exit("plan: a Section 173 is there already, or Section 172 is not")
    sec = blobs[f"{HERE}/section173.md"].decode("utf-8")
    blobs[PLAN] = (plan.rstrip("\n") + "\n\n" + sec.rstrip("\n") + "\n").encode("utf-8")
    readme = before[README].decode("utf-8")
    if "`auto_level_units/" in readme:
        sys.exit("README: the rows are there already")
    blobs[README] = (readme.rstrip("\n") + "\n" + README_BLOCK).encode("utf-8")
    fd, idx = tempfile.mkstemp(prefix="scm-index-")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", head, env=env)
    for f, data in blobs.items():
        mode = (git("ls-tree", head, "--", f).decode().split() or ["100644"])[0]
        args = ["hash-object", "-w", "--stdin"] + ([] if f in PNGS else [f"--path={f}"])
        sha = git(*args, inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{f}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    os.remove(idx)
    print("commit", c, "on", head[:8])
    print(git("diff", "--stat", head, c).decode())
    if "--update" not in sys.argv:
        return
    git("update-ref", "-m", "commit: plan Section 173 and design A", "refs/heads/main", c, head)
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
