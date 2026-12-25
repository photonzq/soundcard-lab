"""performance_review.md's section on the program's memory over a run under heaptrack (from
performance_memory_section.md beside this script, before "Repeating the measurements"), with Figure 11, the scripts
that read the run's records, their rows in scripts_archive/README.md and the records' local folder in .gitignore.
The note, the README and .gitignore are built from HEAD's text with these edits alone; the scripts and the figure are
taken from their working files. Applied to the working files, or committed through a private index, every committed blob
checked, and the shared index given the new blobs for these paths alone. The identity is the repository's own.

  apply       edits the working note, README and .gitignore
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
NOTE = "notes/framework/performance_review.md"
README = "notes/framework/scripts_archive/README.md"
IGNORE = ".gitignore"
AL = "notes/framework/scripts_archive/memory_check/"
FILES = [AL + n for n in ("samples_trend.py", "heap_over_time.py", "fig_memory_run.py",
                          "performance_memory_section.md", "commit_memory_review.py")]
FIGURES = ["notes/framework/figures/performance_memory_run.png"]
LOCAL_LINE = "notes/framework/research_records/memory_check/local/"
NEXT = "## Repeating the measurements"
ROWS_AFTER = "| `memory_check/commit_memory_check.py` |"
ROWS = (
    "| `memory_check/samples_trend.py` | The sampler's record read back: each quantity's first, last, smallest and "
    "largest value, its changes and a least-squares slope per hour after the start-up, with a coarse table. | "
    "Printed |\n"
    "| `memory_check/heap_over_time.py` | The gateway's heap over a heaptrack run, from the massif export of its trace "
    "(the commands in its docstring), per window: the last, largest and smallest value. | Printed |\n"
    "| `memory_check/fig_memory_run.py` | performance_review.md's Figure 11: the gateway's heap from heaptrack and both "
    "programs' resident heap from the sampler over the run of 25 December 2026, the minutes with pages connected "
    "shaded. | `../figures/performance_memory_run.png`; the PDF and the run's records (`samples_0aad79f.txt`, "
    "`heap_over_time_0aad79f.txt`, `heaptrack_report_0aad79f.txt`) in `../research_records/memory_check/local/` "
    "(git-ignored) |\n"
    "| `memory_check/performance_memory_section.md` | The text of performance_review.md's section \"The program's "
    "memory stays flat over hours: a run under heaptrack\" as inserted. | Historical |\n"
    "| `memory_check/commit_memory_review.py` | That section, Figure 11, these rows and the records' local folder in "
    "`.gitignore`, applied to the working files or committed through a private index from HEAD's text. Arguments: "
    "`apply`, `prepare`, `finish T`. Run from the repository's root. | Historical |\n"
)
MSG = ("performance_review.md: the program's memory over a 2.6-hour run on the Linux computer, the gateway under "
       "heaptrack (main 0aad79fd built with symbols). Without pages for two hours the gateway's heap stood at 12.59 MiB "
       "and all 130 samples of both programs were identical; in use the heap rose in steps that level off (to 37.4 MiB "
       "with a larger input configuration) and fell when the pages closed. 117 allocations, 85.9 kB, were held at the "
       "end, each from a single call at the start or the one state copy kept by design (the defaults, the state "
       "document compacted once a minute, the announcement's D-Bus objects, the server threads' storage, the console "
       "buffer). Shared memory: no deleted segment kept mapped, all removed at the stop. The resident heap stays at its "
       "highest level by glibc's arenas and is not the measure. Not covered: the engine under heaptrack, paths not "
       "used in the two short periods of use, the pages in the browser. Figure 11, the scripts in "
       "scripts_archive/memory_check\n")
STATE = pathlib.Path(".git") / "memory_review_head"


def edit_note(text):
    if "![Figure 11]" in text or "a run under heaptrack" in text:
        raise SystemExit("the note already has Figure 11 or the section")
    at = text.find("\n" + NEXT + "\n")
    if at < 0:
        raise SystemExit("the note has no section on repeating the measurements")
    section = (HERE / "performance_memory_section.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")
    return text[:at + 1] + section + "\n\n" + text[at + 1:]


def edit_readme(text):
    if "`memory_check/fig_memory_run.py`" in text:
        raise SystemExit("the README already has these rows")
    at = text.find(ROWS_AFTER)
    if at < 0:
        raise SystemExit("the README has no row of commit_memory_check.py")
    end = text.index("\n", at) + 1
    return text[:end] + ROWS + text[end:]


def edit_ignore(text):
    if LOCAL_LINE in text.split("\n"):
        return text
    return text.rstrip("\n") + "\n" + LOCAL_LINE + "\n"


EDITS = {NOTE: edit_note, README: edit_readme, IGNORE: edit_ignore}


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def png(path):
    b = pathlib.Path(path).read_bytes()
    if not (b.startswith(b"\x89PNG\r\n\x1a\n") and b.endswith(b"IEND\xaeB`\x82")):
        raise SystemExit(f"{path} is not a whole PNG")
    return b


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
    for path in FILES:
        want[path] = lf(pathlib.Path(path).read_bytes())
    for path in FIGURES:
        want[path] = png(path)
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
    print(git("diff-tree", "-r", "--stat=120", head, tree).decode())


def finish(tree):
    head = STATE.read_text().strip()
    now = git("rev-parse", "HEAD").decode().strip()
    if now != head:
        raise SystemExit(f"main moved from {head[:8]} to {now[:8]}: prepare again")
    new = git("commit-tree", tree, "-p", head, "-F", "-", data=MSG.encode()).decode().strip()
    git("update-ref", "refs/heads/main", new, head)
    STATE.unlink()
    for path, data in wanted(head).items():
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text")
        git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}")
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
