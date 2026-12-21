"""The REST front end's three gaps fixed (framework_plan.md, Section 50.11): the plan's record of the fixes and their
checks, and interfaces.md's Sections 39.2 (the runs a wait follows), 13.6 (the STI levels' replies) and 40.3 (the zoom
spectrum's single acquisition). The plan and interfaces.md are shared by several sessions: the commit is built from
HEAD's blobs plus these edits only (a temporary index, update-ref guarded by the old HEAD), together with the source and
check files named on the command line, which are this work's alone; the shared index is then reset for every path
committed, and each note's working file is written only while it equals HEAD's blob. Run from the repository's root:

    python remote_gap_fixes.py <commit message file> <source or check path> ...
"""
import os
import subprocess
import sys
import tempfile

PLAN = "notes/framework/framework_plan.md"
IFACE = "notes/framework/interfaces.md"
README = "notes/framework/scripts_archive/README.md"

# The checks and their results, as one paragraph's sentences.
CHECKS = """
- `gateway/checks/sti_check.cpp`, 101 of 101: a measurement of a 2 s WAV of noise in a data folder of its own, started
  by page 7, is going for page 7 and for the wait, not for page 8; page 8's refusal meanwhile answers page 8; two of the
  main loop's passes end it, and its end, "File's noise measured.", answers page 7.
- `gateway/checks/zoom_check.cpp`, 118 of 118: the single acquisition is going for the page that asked and for the
  wait, not for another page; once its records are in it is going no more, and its end's reply answers that page.
- `gateway/checks/replies_check.cpp`, 266 of 266: the STI levels' refusals answer the page that asked, and an accepted
  request leaves no reply.
- `gateway/checks/remote_check.cpp`, 83 of 83: over HTTP, the file's measurement answers "not done" after a wait of
  0.4 s, and a later request's wait ends when the main loop's passes end the measurement, 0.44 s in, with "File's
  noise measured." among its replies.
- `gateway/checks/preset_check.cpp`, 135 of 135, and the Windows build with MSVC at warning level 4, no warning.
"""

PLAN_EDITS = [
    ("""   remedy is the page that asked, kept beside `g_single`, and a `zoom_run_going` in the list.
""",
     """   remedy is the page that asked, kept beside `g_single`, and a `zoom_run_going` in the list.

**The three gaps fixed.** The remedies were then built as written. The STI levels' part keeps the page whose request
started its measurement (`g_job_page`), answers `sti_levels_run_going`, and keeps its reply as a tagged reply written
with `jset_reply` at `sti.status.message`: a refusal answers the page that asked, and a measurement's end, which the
main loop's pass reads (`sti_levels_tick`, `sti_levels_stream_closed`), answers the page that started it. The zoom
part keeps the page beside its single acquisition and answers `zoom_run_going`, and the acquisition's end, read by the
main loop's pass as well, answers that page too. Both questions joined `remote_runs_going`, so that `wait=` follows
them. The checks and their results:

CHECKS_TEXT
"""),
]

README_ANCHOR = "| `remote_later_features.py` |"
README_ROW = ("| `remote_gap_fixes.py` | `../framework_plan.md`, Section 50.11's three gaps fixed (the plan's record of the fixes "
              "and their checks) and `../interfaces.md`, Sections 39.2, 13.6 and 40.3; commits HEAD's blobs of the shared "
              "notes plus its edits, with the source and check files named on its command line, through a temporary index "
              "guarded by the old HEAD. Run from the repository's root. | Historical |\n")

IFACE_EDITS = [
    ("""a curve fit (Section 13.8), until its reply is sent.
""",
     """a curve fit (Section 13.8), until its reply is sent; the STI levels' measurement (Section 13.6), until its levels
are taken, it is stopped or its input stream changes; and the zoom spectrum's single acquisition (Section 40.3), until
a result holds the records it waits for.
"""),
    ("""**The requests.** A page sends `{type: "sti", action, ...}`; a refusal or what a measurement gave appears in the state's
`sti.status.message`.
""",
     """**The requests.** A page sends `{type: "sti", action, ...}`; a refusal or what a measurement gave appears in the state's
`sti.status.message`, tagged with the page whose request it answers (Section 8.3): a refusal with the page that asked,
a measurement's end, which the gateway's loop reads, with the page that started the measurement.
"""),
    ("""The reply reads "single acquisition: N records", then "single acquisition done: N records".""",
     """The reply reads "single acquisition: N records", then "single acquisition done: N records", both answering the page that asked (Section 8.3), the second also when the gateway's loop reads the result that ends it."""),
]


def run(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def edited(text, edits, checks_text):
    for old, new in edits:
        if text.count(old) != 1:
            sys.exit(f"anchor found {text.count(old)} times: {old[:70]!r}")
        text = text.replace(old, new.replace("CHECKS_TEXT", checks_text))
    return text


def main():
    msg_file, paths = sys.argv[1], sys.argv[2:]
    checks_text = CHECKS.strip("\n")
    old_head = run("rev-parse", "HEAD").decode().strip()
    notes = {}
    for path, edits in ((PLAN, PLAN_EDITS), (IFACE, IFACE_EDITS)):
        base = run("show", f"{old_head}:{path}")
        notes[path] = (base, edited(base.decode("utf-8"), edits, checks_text).encode("utf-8"))
    base = run("show", f"{old_head}:{README}")
    text = base.decode("utf-8")
    if text.count(README_ANCHOR) != 1 or "remote_gap_fixes.py" in text:
        sys.exit("the archive index's anchor is not found once, or the row is there")
    i = text.index(README_ANCHOR)
    j = text.index("\n", i) + 1
    notes[README] = (base, (text[:j] + README_ROW + text[j:]).encode("utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(tmp, "index"))
        run("read-tree", old_head, env=env)
        for path, (_, new) in notes.items():
            blob = run("hash-object", "-w", "--stdin", "--path", path, data=new).decode().strip()
            run("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env)
        for path in paths:  # this work's own files, from their working files (filters applied)
            blob = run("hash-object", "-w", "--path", path, path).decode().strip()
            run("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env)
        tree = run("write-tree", env=env).decode().strip()
    commit = run("commit-tree", tree, "-p", old_head, "-F", msg_file).decode().strip()
    run("update-ref", "-m", "REST gaps fixed", "refs/heads/main", commit, old_head)
    run("reset", "-q", "--", *notes.keys(), *paths)
    for path, (base, new) in notes.items():
        with open(path, "rb") as f:
            work = f.read()
        if work.replace(b"\r\n", b"\n") == base:
            with open(path, "wb") as f:
                f.write(new)
            print(f"{path}: working file written")
        else:
            print(f"{path}: the working file differs from the old HEAD; insert the edits into it by hand")
    print(commit)


if __name__ == "__main__":
    main()
