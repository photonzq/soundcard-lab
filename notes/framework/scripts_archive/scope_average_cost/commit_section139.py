"""Plan Section 139, how the readout measures while the scope averages and what it costs, with the cases, appended to
framework_plan.md from section139.md beside this script, with this work's rows in scripts_archive/README.md and the
git-ignore line of research_records/scope_average_cost/local/; applied to the working files or committed through a
private index, the shared files built from HEAD's text, the scripts and the figure from their working files, every
committed blob checked, and the shared index given the new blobs for these paths alone. The identity is the
repository's own (git config).

  apply       edits the working plan, README and .gitignore
  prepare     writes the tree on HEAD and prints it with the diff's files
  finish T    commits tree T on the HEAD it was built from and moves main only from that HEAD

Run from the repository root.
"""
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
IGNORE = ".gitignore"
IGNORE_LINE = "notes/framework/research_records/scope_average_cost/local/"
AL = "notes/framework/scripts_archive/scope_average_cost/"
SCRIPTS = [AL + n for n in ("savg_bench.cpp", "fig_savg_flow.py", "section139.md", "commit_section139.py")]
FIGURE = "notes/framework/figures/framework_savg_readings_flow.png"
ROWS = """
## The readout's measurements while the scope averages, and their cost (`scope_average_cost/`, plan Section 139)

| Script | Purpose | Output |
|---|---|---|
| `scope_average_cost/savg_bench.cpp` | The scope's average timed record by record (`scope_average_add`) for spans of 10 ms to 1 s and two or eight channels, beside a prototype that computes four output points a pass and is checked to give the same average bit for bit; compiled with the engine's `scope_average.cpp` alone, run on the Windows computer. | Its printed lines, in Section 139.2 and Table 340 |
| `scope_average_cost/fig_savg_flow.py` | Figure 410, the averaged trace from the input to the readout's waveform readings, with `flow_style.py`. | `figures/framework_savg_readings_flow.png` |
| `scope_average_cost/section139.md` | The text of plan Section 139 as inserted. | Historical |
| `scope_average_cost/commit_section139.py` | Section 139, these rows and the git-ignore line applied to the working files, or committed through a private index from HEAD's text. Arguments: `apply`, `prepare`, `finish T`. Run from the repository's root. | Historical |
"""
MSG = ("Plan Section 139: while the scope averages, the readout measures the full-rate average (slot 9), not the plot's "
       "pairs or the raw records; the engine's resampling costs 18.5 to 22.6 ns a frame and channel and at most "
       "f_s C t_a a second since the averaged traces do not overlap (Eq. 521), the readings cost as a raw trace's of "
       "the same span (Table 340, Figure 410). A four-points-a-pass prototype gave the same average bit for bit but "
       "was not faster. The cases for the user: measure a building average less often, key the kept readings on the "
       "full-rate copy, a guard against the raw fallback, or leave it; nothing built\n")
STATE = pathlib.Path(".git") / "section139_head"


def edit_plan(text):
    if "\n## 139. " in text:
        raise SystemExit("the plan already has a Section 139")
    section = (HERE / "section139.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    return text.rstrip("\n") + "\n\n" + section.rstrip("\n") + "\n"


def edit_readme(text):
    if "(`scope_average_cost/`, plan Section 139)" in text:
        raise SystemExit("the README already has these rows")
    return text.rstrip("\n") + "\n" + ROWS


def edit_ignore(text):
    if IGNORE_LINE in text.splitlines():
        raise SystemExit(".gitignore already has the line")
    return text.rstrip("\n") + "\n" + IGNORE_LINE + "\n"


EDITS = {PLAN: edit_plan, README: edit_readme, IGNORE: edit_ignore}


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def apply():
    for path, edit in EDITS.items():
        p = pathlib.Path(path)
        raw = p.read_bytes()
        crlf = b"\r\n" in raw
        text = edit(lf(raw).decode("utf-8"))
        p.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print("edited", path)


def wanted(head):
    head_text = lambda p: git("cat-file", "-p", f"{head}:{p}").decode("utf-8")
    want = {path: edit(head_text(path)).encode("utf-8") for path, edit in EDITS.items()}
    for path in SCRIPTS:
        want[path] = lf(pathlib.Path(path).read_bytes())
    want[FIGURE] = pathlib.Path(FIGURE).read_bytes()
    return want


def blob(data):
    return git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()


def prepare():
    head = git("rev-parse", "HEAD").decode().strip()
    want = wanted(head)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(tmp) / "index"))
        git("read-tree", head, env=env)
        for path, data in want.items():
            git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    STATE.write_text(head + "\n")
    print("tree", tree, "on", head[:8])
    print(git("diff-tree", "-r", "--stat=150", head, tree).decode())


def finish(tree):
    head = STATE.read_text().strip()
    now = git("rev-parse", "HEAD").decode().strip()
    if now != head:
        raise SystemExit(f"main moved from {head[:8]} to {now[:8]}: prepare again")
    new = git("commit-tree", tree, "-p", head, "-F", "-", data=MSG.encode()).decode().strip()
    git("update-ref", "refs/heads/main", new, head)
    for path, data in wanted(head).items():
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text")
        git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}")
    STATE.unlink()
    print("commit", new[:8])


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "apply":
        apply()
    elif len(sys.argv) == 2 and sys.argv[1] == "prepare":
        prepare()
    elif len(sys.argv) == 3 and sys.argv[1] == "finish":
        finish(sys.argv[2])
    else:
        raise SystemExit(__doc__)
