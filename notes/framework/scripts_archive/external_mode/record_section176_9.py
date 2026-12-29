"""Adds 176.9 (section176_9.md: a long free run of the external mode, the input reader, the segments and the table's way
to the page, with Eq. 578, Table 405 and Figures 513 to 517) at the end of Section 176, and commits it with its five
figures (as bytes), its scripts and the index's rows, through a temporary index: the plan and the index are HEAD's
versions with this work's lines alone, so that no other session's uncommitted line goes with them; the working files
get the same edits afterwards, other sessions' lines kept. main moves only if no other commit came first.

Run from the repository's root:
    python notes/framework/scripts_archive/external_mode/record_section176_9.py
"""
import io
import os
import subprocess
import tempfile

from PIL import Image

PLAN = "notes/framework/framework_plan.md"
DIR = "notes/framework/scripts_archive/external_mode"
DRAFT = f"{DIR}/section176_9.md"
SCRIPT = f"{DIR}/record_section176_9.py"
TEXTS = [DRAFT, SCRIPT, f"{DIR}/fig_long_run_designs.py", f"{DIR}/check_section176_9_numbers.py",
         f"{DIR}/edit_check_176_9_numbers.py"]
FIGS = [f"notes/framework/figures/framework_long_run_{n}.png" for n in ("windows", "reader", "rotate", "revision",
                                                                         "slot")]
INDEX = "notes/framework/scripts_archive/README.md"
ROW_AFTER = "| `external_mode/record_choices_176_8.py` |"
ROWS = (
    "| `external_mode/section176_9.md` | The text of 176.9: the user's acceptance of 176.8's three recommendations, and "
    "a long free run: nothing held grows with the run, the input ring bounds only the reader's lateness, the segments "
    "and their equivalent count at half overlap (Eq. 578), what a long run meets, two designs for reading the input and "
    "three for the table's way to the page (Table 405, Figures 513 to 517), the per-hit form and the choices for the "
    "user; added at the end of Section 176 by `record_section176_9.py`. | Historical |\n"
    "| `external_mode/fig_long_run_designs.py` | Figures 513 to 517, a flow diagram for each design of 176.9 "
    "(flow_style.py, its layout check passing). The PNGs to `figures/`, the PDFs to the git-ignored "
    "`research_records/external_mode/local/`. Arguments: figure names, or none for all. | `framework_long_run_*` |\n"
    "| `external_mode/check_section176_9_numbers.py` | Checks of 176.9's numbers, printed as value, reference, error and "
    "tolerance (the Hann window's overlap correlation at half a segment, the equivalent count, the ring, the "
    "cross-spectrum's memory, the running mean's rounding, the slot sizes), and Table 405's rows. | Printed table |\n"
    "| `external_mode/edit_check_176_9_numbers.py` | A one-off edit of `check_section176_9_numbers.py`, first run "
    "inline: the cross-spectrum's memory formula and the equivalent count of ten segments. | Historical |\n"
    "| `external_mode/record_section176_9.py` | 176.9 at the end of Section 176 with its figures (as bytes), scripts "
    "and these rows, through a temporary index with HEAD's plan and index and this work's lines alone. | Historical |\n"
)
MESSAGE = (
    "Plan 176.9: a long free run of the external mode, as the user asked after accepting 176.8's three "
    "recommendations: nothing held grows with the run (the cross-spectrum's segment and averages, about 64 nfft "
    "bytes), the input ring bounds only the reader's lateness, the equivalent count at half overlap 18/19 of the "
    "segments (Eq. 578), gaps, overwrites and overloads costing a segment and not the run, two designs for reading the "
    "input and three for the table's way to the page (Table 405, Figures 513-517), the per-hit form, and the choices "
    "for the user"
)


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def text_of(path):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    return raw.decode("utf-8").replace("\r\n", "\n")


def png_of(path):
    raw = open(path, "rb").read()
    assert raw.startswith(b"\x89PNG\r\n\x1a\n") and raw.endswith(b"IEND\xaeB`\x82"), f"{path}: not a whole PNG"
    Image.open(io.BytesIO(raw)).load()
    return raw


def edit_working(path, edit):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    text = raw.decode("utf-8")
    crlf = "\r\n" in text
    new = edit(text.replace("\r\n", "\n"))
    open(path, "wb").write((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))


SUBSECTION = text_of(DRAFT)
long_lines = [n for n, line in enumerate(SUBSECTION.split("\n"), 1) if len(line) > 120 and not line.startswith("|")]
assert not long_lines, f"{DRAFT}: prose lines over 120 characters: {long_lines}"


def edit_plan(text):
    if "\n### 176.9 " not in text:
        start = text.index("\n### 176.8 ")
        nxt = text.find("\n## ", start + 1)  # a section after 176, if any, stays after
        if nxt < 0:
            text = text.rstrip("\n") + "\n\n" + SUBSECTION.rstrip("\n") + "\n"
        else:
            text = text[:nxt].rstrip("\n") + "\n\n" + SUBSECTION.rstrip("\n") + "\n" + text[nxt:]
    return text


def edit_index(text):
    if "`external_mode/record_section176_9.py`" not in text:
        assert text.count(ROW_AFTER) == 1, "the row of record_choices_176_8.py is not as expected"
        start = text.index(ROW_AFTER)
        end = text.index("\n", start) + 1
        text = text[:end] + ROWS + text[end:]
    return text


def main():
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    assert git("config", "user.email").decode().strip().endswith(".invalid"), "the repository's own identity is not set"
    assert not git("ls-tree", head, "--", SCRIPT).strip(), f"{SCRIPT}: already on main"
    meant = {
        PLAN: edit_plan(git("show", f"{head}:{PLAN}").decode("utf-8")).encode("utf-8"),
        INDEX: edit_index(git("show", f"{head}:{INDEX}").decode("utf-8")).encode("utf-8"),
    }
    for path in TEXTS:
        meant[path] = text_of(path).encode("utf-8")
    for path in FIGS:
        meant[path] = png_of(path)
    fd, index = tempfile.mkstemp(prefix="section176-9-")
    os.close(fd)
    os.remove(index)
    env = dict(os.environ, GIT_INDEX_FILE=index)
    try:
        git("read-tree", head, env=env)
        for path, data in meant.items():
            sha = git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()
            listed = git("ls-tree", head, "--", path).decode().split()
            mode = listed[0] if listed else "100644"
            git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    finally:
        if os.path.exists(index):
            os.remove(index)
    commit = git("commit-tree", tree, "-p", head, "-m", MESSAGE).decode().strip()
    git("update-ref", "refs/heads/main", commit, head)
    edit_working(PLAN, edit_plan)  # other sessions' uncommitted lines kept
    edit_working(INDEX, edit_index)
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in meant:
        working = png_of(path) if path.endswith(".png") else text_of(path).encode("utf-8")
        print(f"{path}: the working file equals the committed version: {working == meant[path]}")


if __name__ == "__main__":
    main()
