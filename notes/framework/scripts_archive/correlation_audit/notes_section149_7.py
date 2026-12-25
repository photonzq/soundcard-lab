"""Plan Section 149.7 (the correlation's averages are complex, as they must be, and what a vector average would be;
no new numbers), placed at the end of Section 149, after 149.6 and before any Section 150, from section149_7.md beside
this script, and the rows of these files in scripts_archive/README.md. Each edit is a function of a file's text:
applied to the working files (no option) or, with --commit MESSAGE_FILE, to HEAD's blobs, committed with this script
and section149_7.md through a temporary index on top of main (update-ref with the old HEAD as guard). Run from the
repository's root."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path.cwd()
HERE = "notes/framework/scripts_archive/correlation_audit"
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
SECTION_FILE = f"{HERE}/section149_7.md"
TEXT_FILES = [f"{HERE}/notes_section149_7.py", SECTION_FILE]

ROW_AFTER = "| `correlation_audit/notes_section149_6.py` |"
ROWS = [
    "| `correlation_audit/section149_7.md` | The text of plan Section 149.7, as `notes_section149_7.py` places it. "
    "| Historical |",
    "| `correlation_audit/notes_section149_7.py` | Plan Section 149.7 placed at the end of Section 149 and these rows; "
    "`--commit MESSAGE_FILE` commits HEAD's blobs with the edits and the section's text through a temporary index. "
    "Run from the repository's root. | Historical |",
]


def section_text():
    return (REPO / SECTION_FILE).read_bytes().decode("utf-8").replace("\r\n", "\n")


def plan_edit(text):
    if "\n### 149.7 " in text:
        sys.exit("plan: a Section 149.7 is there already")
    i = text.index("\n### 149.6 ")
    j = text.find("\n## ", i + 1)
    if text.find("\n### ", i + 1, j if j >= 0 else len(text)) >= 0:
        sys.exit("plan: Section 149.6 is not the last subsection of 149")
    sec = section_text().rstrip("\n") + "\n"
    if j < 0:
        return text.rstrip("\n") + "\n\n" + sec
    return text[:j].rstrip("\n") + "\n\n" + sec + "\n" + text[j + 1:]


def readme_edit(text):
    lines = text.split("\n")
    if ROWS[0] in lines:
        sys.exit("README: the rows are there already")
    at = [k for k, ln in enumerate(lines) if ln.startswith(ROW_AFTER)]
    if len(at) != 1:
        sys.exit("README: the anchor row not found once")
    lines[at[0] + 1:at[0] + 1] = ROWS
    return "\n".join(lines)


EDITS = {PLAN: plan_edit, README: readme_edit}


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], cwd=REPO, env=env, input=inp, capture_output=True)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def main():
    if "--commit" not in sys.argv[1:]:
        for path, fn in EDITS.items():
            p = REPO / path
            raw = p.read_bytes().decode("utf-8")
            crlf = "\r\n" in raw
            out = fn(raw.replace("\r\n", "\n"))
            p.write_bytes((out.replace("\n", "\r\n") if crlf else out).encode("utf-8"))
            print("written", path)
        return
    msg = Path(sys.argv[sys.argv.index("--commit") + 1]).read_text(encoding="utf-8")
    head = git("rev-parse", "HEAD").decode().strip()
    blobs = {path: fn(git("show", f"{head}:{path}").decode("utf-8")).encode("utf-8") for path, fn in EDITS.items()}
    for f in TEXT_FILES:
        blobs[f] = (REPO / f).read_bytes().replace(b"\r\n", b"\n")
    for f, data in blobs.items():
        if b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
    fd, idx = tempfile.mkstemp(prefix="scm-index-")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", head, env=env)
    for f, data in blobs.items():
        sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"100644,{sha},{f}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    git("update-ref", "-m", "commit: plan Section 149.7", "refs/heads/main", c, head)
    os.remove(idx)
    print(head[:8], "->", c[:8])
    print(git("diff", "--stat", head, c).decode())


if __name__ == "__main__":
    main()
