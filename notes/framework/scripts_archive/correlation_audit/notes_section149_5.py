"""Plan Section 149.5 (bringing the pink noise's estimate closer to its own correlation: Eq. 535, Table 353,
Figure 437), appended after Section 149.4 from section149_5.md beside this script, and the rows of these files in
scripts_archive/README.md. Each edit is a function of a file's text: applied to the working files (no option) or, with
--commit MESSAGE_FILE, to HEAD's blobs, committed with this script, section149_5.md, the model (corr_pink_options.py)
and Figure 437's PNG through a temporary index on top of main (update-ref with the old HEAD as guard). Run from the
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
SECTION_FILE = f"{HERE}/section149_5.md"
TEXT_FILES = [f"{HERE}/notes_section149_5.py", SECTION_FILE, f"{HERE}/corr_pink_options.py"]
PNG = "notes/framework/figures/framework_corr_pink_options.png"

ROW_AFTER = "| `correlation_audit/notes_section149_4.py` |"
ROWS = [
    "| `correlation_audit/corr_pink_options.py` | The ways to bring the circular estimate of the generator's pink noise "
    "closer to the noise's own correlation, as expectations from Eq. 534 with the mean that is removed: each record's "
    "mean at 8192, 65 536 and 524 288 frames, the run's mean, no mean, and the noise high-passed at 20 Hz; the spread "
    "over 40 simulated runs of 32 records; prints Table 353, and with `--figure` writes Figure 437's PNG to "
    "`notes/framework/figures` and its PDF to the ignored `research_records/correlation_audit/local/`. Uses "
    "`corr_negative_model.py` and `corr_pink_model.py`. | Reusable |",
    "| `correlation_audit/section149_5.md` | The text of plan Section 149.5, as `notes_section149_5.py` appends it. "
    "| Historical |",
    "| `correlation_audit/notes_section149_5.py` | Plan Section 149.5 appended after Section 149.4 and these rows; "
    "`--commit MESSAGE_FILE` commits HEAD's blobs with the edits, the section's text, the model and Figure 437's PNG "
    "through a temporary index. Run from the repository's root. | Historical |",
]


def section_text():
    return (REPO / SECTION_FILE).read_bytes().decode("utf-8").replace("\r\n", "\n")


def plan_edit(text):
    if "\n### 149.5 " in text:
        sys.exit("plan: a Section 149.5 is there already")
    i = text.index("\n### 149.4 ")
    if text.find("\n## ", i + 1) >= 0 or text.find("\n### ", i + 1) >= 0:
        sys.exit("plan: Section 149.4 is not the last")
    for n in ("tag{535}", "*Table 353.", "*Figure 437."):
        if n in text:
            sys.exit(f"plan: {n} is taken")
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
    png = (REPO / PNG).read_bytes()
    if not png.startswith(b"\x89PNG\r\n\x1a\n") or not png.endswith(b"IEND\xaeB`\x82"):
        sys.exit(f"{PNG}: not a whole PNG")
    blobs[PNG] = png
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
    git("update-ref", "-m", "commit: plan Section 149.5", "refs/heads/main", c, head)
    os.remove(idx)
    print(head[:8], "->", c[:8])
    print(git("diff", "--stat", head, c).decode())


if __name__ == "__main__":
    main()
