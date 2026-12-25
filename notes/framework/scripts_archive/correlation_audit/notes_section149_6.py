"""Plan Section 149.6 (each record's own mean removed only when asked, the user's choice, as built), appended after
Section 149.5 from section149_6.md beside this script, and the rows of these files in scripts_archive/README.md;
with --commit MESSAGE_FILE --patch PATCH also the change itself (the engine, the gateway, the page, their checks,
interfaces.md and preset_file_format.md) as the patch `git diff --binary` wrote of the working files: HEAD read into a
temporary index, the patch applied to it (git apply --cached, so that only these hunks enter, whatever else the
working files hold), the plan's and the README's blobs made from HEAD's with the edits, this script and
section149_6.md added, and a commit on top of main (update-ref with the old HEAD as guard). Without --commit the plan
and README edits are applied to the working files. Run from the repository's root."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path.cwd()
HERE = "notes/framework/scripts_archive/correlation_audit"
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
SECTION_FILE = f"{HERE}/section149_6.md"
TEXT_FILES = [f"{HERE}/notes_section149_6.py", SECTION_FILE, f"{HERE}/corr_pink_scatter.py"]

ROW_AFTER = "| `correlation_audit/notes_section149_5.py` |"
ROWS = [
    "| `correlation_audit/corr_pink_scatter.py` | The spread of one reading of the generator's pink noise's "
    "autocorrelation, records as they are, against the records averaged (1, 32 and 320 of 8192 frames), over 20 "
    "simulated runs each, at four lags beside the noise's own coefficient; the numbers of plan Section 149.6. Uses "
    "`corr_negative_model.py`, `corr_pink_model.py` and `corr_pink_options.py`. | Reusable |",
    "| `correlation_audit/section149_6.md` | The text of plan Section 149.6, as `notes_section149_6.py` appends it. "
    "| Historical |",
    "| `correlation_audit/notes_section149_6.py` | Plan Section 149.6 appended after Section 149.5 and these rows; "
    "`--commit MESSAGE_FILE --patch PATCH` commits HEAD with the patch of the change (each record's mean removed only "
    "when asked: engine, gateway, page, checks, interfaces.md, preset_file_format.md) applied through a temporary "
    "index, and the edits. Run from the repository's root. | Historical |",
]


def section_text():
    t = (REPO / SECTION_FILE).read_bytes().decode("utf-8").replace("\r\n", "\n")
    if "PLACEHOLDER" in t:
        sys.exit("section149_6.md: the checks are not written in yet")
    return t


def plan_edit(text):
    if "\n### 149.6 " in text:
        sys.exit("plan: a Section 149.6 is there already")
    i = text.index("\n### 149.5 ")
    if text.find("\n## ", i + 1) >= 0 or text.find("\n### ", i + 1) >= 0:
        sys.exit("plan: Section 149.5 is not the last")
    return text.rstrip("\n") + "\n\n" + section_text().rstrip("\n") + "\n"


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
    argv = sys.argv[1:]
    if "--commit" not in argv:
        for path, fn in EDITS.items():
            p = REPO / path
            raw = p.read_bytes().decode("utf-8")
            crlf = "\r\n" in raw
            out = fn(raw.replace("\r\n", "\n"))
            p.write_bytes((out.replace("\n", "\r\n") if crlf else out).encode("utf-8"))
            print("written", path)
        return
    msg = Path(argv[argv.index("--commit") + 1]).read_text(encoding="utf-8")
    patch = Path(argv[argv.index("--patch") + 1]).resolve()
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
    git("apply", "--cached", str(patch), env=env)
    for f, data in blobs.items():
        sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"100644,{sha},{f}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    git("update-ref", "-m", "commit: correlation mean option, plan Section 149.6", "refs/heads/main", c, head)
    os.remove(idx)
    print(head[:8], "->", c[:8])
    print(git("diff", "--stat", head, c).decode())


if __name__ == "__main__":
    main()
