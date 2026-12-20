"""The commit of the curve fit's way (b) and Refine and of plan Sections 111.15 and 111.16 (the E2x2's analog loop
fitted live) on main in the shared checkout, through a temporary index: main's tree with these paths alone replaced,
each from the working file as Python reads it (text with its line endings made LF, as the repository stores it; the
PNG as it is). The plan is the exception: another session edits the same file (it committed Section 112, after Section 111, while this
was prepared), so the plan committed is main's plan with its Section 111 replaced by the working file's Section 111
alone, each up to Section 112; section111.md is that Section 111, and the working section111.md is written so again. Then main moved with its old value as a guard, the real index of these paths reset to it, and
every committed blob compared with what was meant.

Run from the repository's root:  python notes/framework/scripts_archive/pz_fit/commit_pzfit_loopback.py
"""
import os
import subprocess
import tempfile

PLAN = "notes/framework/framework_plan.md"
SECTION = "notes/framework/scripts_archive/pz_fit/section111.md"
PZ = "notes/framework/scripts_archive/pz_fit/"
RR = "notes/framework/research_records/pz_fit/"
PATHS = [
    "gateway/src/pz_fit.h",
    "gateway/src/pz_fit.cpp",
    "gateway/src/fra_fit.cpp",
    "gateway/checks/pzfit_check.cpp",
    "gateway/checks/data/pzfit_reference.json",
    "frontend/web/fra_fit.js",
    "frontend/checks/fra_fit_check.js",
    "notes/framework/interfaces.md",
    PLAN,
    SECTION,
    "notes/framework/scripts_archive/README.md",
    "notes/framework/figures/framework_pzfit_loopback.png",
    RR + "pzfit_check_release_windows.txt",
    RR + "loopback_live_first_session.txt",
    RR + "loopback_live_second_session.txt",
    RR + "loopback_refit_first_session.txt",
    RR + "loopback_merged_fits.txt",
    PZ + "pzfit_reference.py",
    PZ + "pzfit_nfev_census.py",
    PZ + "pzfit_dialog_render.py",
    PZ + "pzfit_loopback_live.py",
    PZ + "pzfit_loopback_refit.py",
    PZ + "pzfit_loopback_merge.py",
    PZ + "fig_pzfit_loopback.py",
    PZ + "notes_pzfit_loopback.py",
    PZ + "notes_pzfit_loopback_eq.py",
    PZ + "notes_pzfit_loopback_fix.py",
    PZ + "notes_pzfit_loopback_fix2.py",
    PZ + "commit_pzfit_loopback.py",
]
MESSAGE = (
    "Curve fit: the second start from the largest peak only for the fit that ends a climb without a good fit and in "
    "Fixed Order (way (b)), and the page's Refine, which fits a table again from its own roots; plan Section 111.15 "
    "brought to both, and Section 111.16: the E2x2's analog loop measured and fitted live, its corners at 4.50 Hz and "
    "89.3 kHz a high-pass of four poles and the converters' filter edge, found once the floor admits the converters' "
    "ripple"
)


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def content(path):
    data = open(path, "rb").read()
    return data if b"\0" in data or path.endswith(".png") else data.replace(b"\r\n", b"\n")


def own_section(head):
    """Main's plan with its Section 111 replaced by the working file's Section 111 alone (each up to Section 112, which
    main holds since the other session's commit), and that section."""
    old = git("show", f"{head}:{PLAN}").decode("utf-8")
    work = content(PLAN).decode("utf-8")
    mark = "## 111. A curve fit"
    assert old.count(mark) == 1 and work.count(mark) == 1
    i, j = old.index(mark), work.index(mark)
    k_old, k_work = old.find("\n## 112.", i), work.find("\n## 112.", j)
    end_old = k_old + 1 if k_old >= 0 else len(old)
    end_work = k_work + 1 if k_work >= 0 else len(work)
    plan = old[:i] + work[j:end_work] + old[end_old:]
    sec = work[j:end_work].rstrip("\n") + "\n"
    print(f"plan: main's Section 111 replaced; the result equals the working file: {plan == work}")
    return plan.encode("utf-8"), sec.encode("utf-8")


head = git("rev-parse", "HEAD").decode().strip()
assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
plan, sec = own_section(head)
meant = {p: content(p) for p in PATHS}
meant[PLAN], meant[SECTION] = plan, sec
fd, index = tempfile.mkstemp(prefix="loopback-index-")
os.close(fd)
os.remove(index)
env = dict(os.environ, GIT_INDEX_FILE=index)
try:
    git("read-tree", head, env=env)
    for path in PATHS:
        sha = git("hash-object", "-w", "--no-filters", "--stdin", data=meant[path]).decode().strip()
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
with open(SECTION, "wb") as f:  # the working copy as the section committed, in the working files' CRLF
    f.write(sec.replace(b"\n", b"\r\n"))
bad = [p for p in PATHS if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
changed = git("diff", "--name-only", head, commit).decode().split()
print(f"main {head[:8]} -> {commit[:8]}; {len(PATHS)} paths, {len(changed)} changed; committed unlike meant: "
      f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(PATHS)) or 'none'}")
