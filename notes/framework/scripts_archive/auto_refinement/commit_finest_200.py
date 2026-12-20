"""The commit of the finest spacing's new default (1/200; framework_plan.md, Section 108.10) on main in the shared
checkout, through a temporary index: main's tree with these paths alone replaced, each from the working file as Python
reads it (text with its line endings made LF, as the repository stores it; the PNG byte for byte), so that other
sessions' staged or unstaged work stays out; then main moved with its old value as a guard, the real index of these
paths reset to it, and every committed blob compared with the working file.

Run from the repository's root:  python notes/framework/scripts_archive/auto_refinement/commit_finest_200.py
"""
import os
import subprocess
import tempfile

PATHS = [
    "engine/src/refine.h",
    "engine/diagnostics/dsp_checks.cpp",
    "gateway/src/refine_msg.h",
    "gateway/src/state_defaults.inc",
    "gateway/checks/fra_check.cpp",
    "frontend/web/refine_ui.js",
    "frontend/checks/fra_page_check.js",
    "frontend/checks/sweeps_page_check.js",
    "notes/framework/framework_plan.md",
    "notes/framework/interfaces.md",
    "notes/framework/scripts_archive/README.md",
    "notes/framework/scripts_archive/auto_refinement/section108_10.md",
    "notes/framework/scripts_archive/auto_refinement/refine_check_references.py",
    "notes/framework/scripts_archive/auto_refinement/refine_as_built_numbers.py",
    "notes/framework/scripts_archive/auto_refinement/fig_refine_built.py",
    "notes/framework/scripts_archive/auto_refinement/notes_finest_200.py",
    "notes/framework/scripts_archive/auto_refinement/commit_finest_200.py",
    "notes/framework/research_records/auto_refinement/refine_check_references.txt",
    "notes/framework/research_records/auto_refinement/refine_as_built_numbers.txt",
    "notes/framework/figures/framework_refine_built.png",
]
MESSAGE = (
    "Automatic refinement: the finest spacing's default is 1/200 of the grid's, the user's choice after plan Section "
    "108.10's comparison (Table 265: the design's accuracy, a Q = 50 peak within 0.074 dB), in refine.h, the gateway's "
    "kept FRA form, the popup and the checks; dsp_checks' rule check at the new default (refine_check_references.py); "
    "Section 108.10, Table 266 and Figure 343's note; interfaces.md Section 13.7"
)


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def content(path):
    data = open(path, "rb").read()
    return data if b"\0" in data or path.endswith(".png") else data.replace(b"\r\n", b"\n")


head = git("rev-parse", "HEAD").decode().strip()
fd, index = tempfile.mkstemp(prefix="finest200-index-")
os.close(fd)
os.remove(index)
env = dict(os.environ, GIT_INDEX_FILE=index)
try:
    git("read-tree", head, env=env)
    for path in PATHS:
        sha = git("hash-object", "-w", "--no-filters", "--stdin", data=content(path)).decode().strip()
        listed = git("ls-tree", head, "--", path).decode().split()
        mode = listed[0] if listed else "100644"
        git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{path}", env=env)
    tree = git("write-tree", env=env).decode().strip()
finally:
    if os.path.exists(index):
        os.remove(index)
commit = git("commit-tree", tree, "-p", head, "-m", MESSAGE).decode().strip()
git("update-ref", "refs/heads/main", commit, head)
git("reset", "-q", "--", *PATHS)
bad = [p for p in PATHS if git("cat-file", "blob", f"{commit}:{p}") != content(p)]
print(f"main {head[:8]} -> {commit[:8]}; {len(PATHS)} paths; committed unlike the working file: {bad or 'none'}")
