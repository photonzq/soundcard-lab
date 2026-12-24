"""Plan Section 149 (the correlation computation audited, and why one noise on two inputs reads negative at some
lags), appended after Section 148 from section149.md beside this script; the ignore line of the model's local folder;
the rows of this folder in scripts_archive/README.md. Each edit is a function of a file's text: applied to the working
files (no option) or, with --commit MESSAGE_FILE, to HEAD's blobs, committed with this script, section149.md, its
rewrap (reflow_section149.py), the model (corr_negative_model.py) and Figure 435's PNG through a temporary index on top
of main (update-ref with the old HEAD as guard). Run from the repository's root."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path.cwd()
HERE = "notes/framework/scripts_archive/correlation_audit"
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
IGNORE = ".gitignore"
SECTION_FILE = f"{HERE}/section149.md"
TEXT_FILES = [f"{HERE}/notes_section149.py", SECTION_FILE, f"{HERE}/corr_negative_model.py",
              f"{HERE}/reflow_section149.py"]
PNG = "notes/framework/figures/framework_corr_negative_lags.png"

IGNORE_AFTER = "notes/framework/research_records/instances/local/"
IGNORE_LINE = "notes/framework/research_records/correlation_audit/local/"

README_BLOCK = """
## The correlation of one noise on two inputs (`correlation_audit/`, plan Section 149)

| Script | What it does | Output |
|---|---|---|
| `correlation_audit/corr_negative_model.py` | The correlation of one noise on both signals by the engine's definitions (circular with the periodic Hann window, linear with the $N-\\lvert\\tau\\rvert$ division, the phase transform): white noise, the same noise through a stand-in low-pass at 0.454 fs, and that noise with each input's own noise 100 dB below; prints Table 351, and with `--figure` writes Figure 435's PNG to `notes/framework/figures` and its PDF to the ignored `research_records/correlation_audit/local/`. | Reusable |
| `correlation_audit/section149.md` | The text of plan Section 149, as `notes_section149.py` appends it. | Historical |
| `correlation_audit/reflow_section149.py` | A one-off rewrap of three passages of `section149.md` to lines of at most 120 characters. Run from its folder. | Historical |
| `correlation_audit/notes_section149.py` | Plan Section 149 appended after Section 148, the ignore line of the model's local folder and these rows; `--commit MESSAGE_FILE` commits HEAD's blobs with the edits, the section's text, the model and Figure 435's PNG through a temporary index. Run from the repository's root. | Historical |
"""


def section_text():
    return (REPO / SECTION_FILE).read_bytes().decode("utf-8").replace("\r\n", "\n")


def plan_edit(text):
    if "\n## 149. " in text:
        sys.exit("plan: a Section 149 is there already")
    i = text.index("\n## 148. ")
    if text.find("\n## ", i + 1) >= 0:
        sys.exit("plan: Section 148 is not the last")
    for n in ("tag{531}", "tag{532}", "Table 351.", "Figure 435."):
        if n in text:
            sys.exit(f"plan: {n} is taken")
    return text.rstrip("\n") + "\n\n" + section_text().rstrip("\n") + "\n"


def ignore_edit(text):
    lines = text.split("\n")
    if IGNORE_LINE in lines:
        return text
    at = [k for k, ln in enumerate(lines) if ln == IGNORE_AFTER]
    if len(at) != 1:
        sys.exit(".gitignore: the anchor line not found once")
    lines.insert(at[0] + 1, IGNORE_LINE)
    return "\n".join(lines)


def readme_edit(text):
    if "`correlation_audit/" in text:
        sys.exit("README: the rows are there already")
    return text.rstrip("\n") + "\n" + README_BLOCK


EDITS = {PLAN: plan_edit, IGNORE: ignore_edit, README: readme_edit}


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
    git("update-ref", "-m", "commit: plan Section 149", "refs/heads/main", c, head)
    os.remove(idx)
    print(head[:8], "->", c[:8])
    print(git("diff", "--stat", head, c).decode())


if __name__ == "__main__":
    main()
