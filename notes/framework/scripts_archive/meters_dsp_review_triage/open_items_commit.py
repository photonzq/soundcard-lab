"""The open items of meters_csv_and_dsp_review.md read again after plan Sections 131 to 134: open_items_section.md
beside this script appended to the note, with this work's rows in scripts_archive/README.md; applied to the working
files or committed through a private index, the shared files built from HEAD's text, the scripts from their working
files, every committed blob checked, and the shared index given the new blobs for these paths alone. The identity is
the repository's own (git config).

  apply       edits the working note and README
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
REVIEW = "notes/framework/meters_csv_and_dsp_review.md"
README = "notes/framework/scripts_archive/README.md"
AL = "notes/framework/scripts_archive/meters_dsp_review_triage/"
SCRIPTS = [AL + n for n in ("open_items_section.md", "open_items_commit.py")]
ROWS = (
    "| `meters_dsp_review_triage/open_items_section.md` | The section appended to meters_csv_and_dsp_review.md after "
    "plan Sections 131 to 134: the items still open, read again in the code at b0897c99, in order of what they can "
    "cost. | Historical |\n"
    "| `meters_dsp_review_triage/open_items_commit.py` | That section and these rows applied to the working files, or "
    "committed through a private index from HEAD's text. Arguments: `apply`, `prepare`, `finish T`. Run from the "
    "repository's root. | Historical |\n")
MSG = ("meters_csv_and_dsp_review.md: where the open items stand after plan Sections 131 to 134, read again in the "
       "code at b0897c99 and ranked: the trace CSVs still give old results while no page is open (row 7's second "
       "half), then the Meters Save CSV after a log write error (row 4), the calibration at export (row 5), two "
       "gateways on one folder (row 28), the costs, and records out of date in performance_review.md (the queues' "
       "limit, drop reports and 5 s give-up, and the zoom's repeated transform, all built)\n")
STATE = pathlib.Path(".git") / "open_items_head"


def edit_review(text):
    if "### Where the open items stand after plan Sections 131 to 134" in text:
        raise SystemExit("the note already has the section")
    section = (HERE / "open_items_section.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    return text.rstrip("\n") + "\n\n" + section.rstrip("\n") + "\n"


def edit_readme(text):
    if "open_items_section.md" in text:
        raise SystemExit("the README already has these rows")
    lines = text.splitlines(keepends=True)
    at = [i for i, line in enumerate(lines) if line.startswith("| `meters_dsp_review_triage/triage_commit.py` |")]
    if len(at) != 1:
        raise SystemExit("the README's triage_commit.py row was not found once")
    lines.insert(at[0] + 1, ROWS)
    return "".join(lines)


EDITS = {REVIEW: edit_review, README: edit_readme}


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
