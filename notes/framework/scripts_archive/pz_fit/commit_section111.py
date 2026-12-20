"""The commit of plan Section 111 (a curve fit of poles and zeros to a measured response, in the 35670A's and the
SR785's style) on main in the shared checkout, through a temporary index: main's tree with these paths alone replaced,
each from the working file as Python reads it (text with its line endings made LF, as the repository stores it; the PNGs
byte for byte), so that other sessions' staged or unstaged work stays out; then main moved with its old value as a
guard, the real index of these paths reset to it, and every committed blob compared with the working file.

Run from the repository's root:  python notes/framework/scripts_archive/pz_fit/commit_section111.py
"""
import os
import subprocess
import tempfile

PATHS = [
    ".gitignore",
    "notes/framework/framework_plan.md",
    "notes/framework/hp_dsa_comparison.md",
    "notes/framework/scripts_archive/README.md",
    "notes/framework/scripts_archive/pz_fit/pz_fit_candidates.py",
    "notes/framework/scripts_archive/pz_fit/fig_pz_fit.py",
    "notes/framework/scripts_archive/pz_fit/section111.md",
    "notes/framework/scripts_archive/pz_fit/renumber_section111.py",
    "notes/framework/scripts_archive/pz_fit/rewrap_section111.py",
    "notes/framework/scripts_archive/pz_fit/timings_from_record.py",
    "notes/framework/scripts_archive/pz_fit/notes_pz_fit_design.py",
    "notes/framework/scripts_archive/pz_fit/commit_section111.py",
    "notes/framework/research_records/pz_fit/pz_fit_candidates.txt",
    "notes/framework/figures/framework_pzfit_procedure.png",
    "notes/framework/figures/framework_pzfit_cond.png",
    "notes/framework/figures/framework_pzfit_twenty.png",
    "notes/framework/figures/framework_pzfit_climb.png",
    "notes/framework/figures/framework_pzfit_grid.png",
    "notes/framework/figures/framework_pzfit_gateway.png",
    "notes/framework/figures/framework_pzfit_page.png",
]
MESSAGE = (
    "Plan Section 111: a curve fit of poles and zeros to a measured response, kept in tables and synthesized, in the "
    "35670A's and the SR785's style; the instruments' fit and HP's fitter from their manuals, journal and patent; "
    "Levy, Sanathanan-Koerner, orthonormal polynomials, vector fitting and maximum likelihood compared on five "
    "responses of known roots; Max Order judged against each point's noise; weights, grid, delay, tables, where it "
    "runs and the page; decisions D1 to D12 (Eqs. 449-464, Tables 274-282, Figures 349-355, references H15, H17, "
    "H18 and MP4-MP13); Section 34 replaced; hp_dsa_comparison.md's curve-fit rows"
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
fd, index = tempfile.mkstemp(prefix="section111-index-")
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
