"""Plan Section 149.4 (the generator's pink noise and each record's own mean: Eqs. 533-534, Table 352, Figure 436),
appended after Section 149.3 from section149_4.md beside this script; Section 149's opening, the first sentence of
149.2 and the last bullet of 149.3 changed to name it; the rows of these files in scripts_archive/README.md. Each edit
is a function of a file's text: applied to the working files (no option) or, with --commit MESSAGE_FILE, to HEAD's
blobs, committed with this script, section149_4.md, the model (corr_pink_model.py) and Figure 436's PNG through a
temporary index on top of main (update-ref with the old HEAD as guard). Run from the repository's root."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path.cwd()
HERE = "notes/framework/scripts_archive/correlation_audit"
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
SECTION_FILE = f"{HERE}/section149_4.md"
TEXT_FILES = [f"{HERE}/notes_section149_4.py", SECTION_FILE, f"{HERE}/corr_pink_model.py"]
PNG = "notes/framework/figures/framework_corr_pink_lags.png"

PLAN_SWAPS = [
    (r"""average scatters around it with either sign (Eq. 531); and a noise band-limited by the converters' anti-alias filters
has an autocorrelation that rings around its peak, its sign alternating from one lag to the next (Eq. 532, Table 351,
Figure 435; Section 149.2). Section 149.3 says how to read the page. Nothing was run on a device: the numbers come from
a model with the engine's definitions and a stand-in filter.
""",
     r"""average scatters around it with either sign (Eq. 531); a noise band-limited by the converters' anti-alias filters
has an autocorrelation that rings around its peak, its sign alternating from one lag to the next (Eq. 532, Table 351,
Figure 435; Section 149.2); and a noise with its power at low frequencies, such as the generator's pink noise, reads
negative over a broad region of larger lags, because each record's own mean is removed (Eq. 533, Table 352,
Figure 436; Section 149.4). Section 149.3 says how to read the page. Nothing was run on a device: the numbers come
from models with the engine's definitions and a stand-in filter.
"""),
    (r"""$\rho(\tau)=R(\tau)/R(0)$. Three things make it negative at some lags, and none of them is an error.
""",
     r"""$\rho(\tau)=R(\tau)/R(0)$. For white noise, and for any noise whose correlation dies out within a few frames, three
things make it negative at some lags, and none of them is an error; a noise with its power at low frequencies adds a
fourth (Section 149.4).
"""),
    (r"""- **A value well outside both**, such as a negative peak or a dip that stays as the records grow, is a property of the
  paths: an inverted path, or two paths that differ.
""",
     r"""- **A broad negative region at larger lags**, with a noise of much power at low frequencies such as the pink noise,
  comes from each record's own mean (Section 149.4, Eq. 533): it starts near $0.17N$ (circular) or $0.20N$ (linear)
  and moves when the Record length changes.
- **A value well outside these**, such as a negative peak, or a dip that stays at its lag when the Record length
  changes, is a property of the paths: an inverted path, two paths that differ, or a path's coupling high-pass
  (Section 149.4).
"""),
]

ROW_AFTER = "| `correlation_audit/notes_section149.py` |"
ROWS = [
    "| `correlation_audit/corr_pink_model.py` | The correlation of the generator's pink noise (16 Voss-McCartney rows "
    "and a white one) on both signals by the engine's definitions: its own coefficient, each estimator's expectation "
    "with each record's mean removed (Eq. 534) and one run of 32 records; prints Table 352, with `--scaling` the "
    "negative region for records of 2048, 8192 and 32 768 frames, and with `--figure` writes Figure 436's PNG to "
    "`notes/framework/figures` and its PDF to the ignored `research_records/correlation_audit/local/`. Uses "
    "`corr_negative_model.py`. | Reusable |",
    "| `correlation_audit/section149_4.md` | The text of plan Section 149.4, as `notes_section149_4.py` appends it. "
    "| Historical |",
    "| `correlation_audit/notes_section149_4.py` | Plan Section 149.4 appended after Section 149.3, Section 149's "
    "opening, 149.2's first sentence and 149.3's last bullet changed to name it, and these rows; `--commit "
    "MESSAGE_FILE` commits HEAD's blobs with the edits, the section's text, the model and Figure 436's PNG through a "
    "temporary index. Run from the repository's root. | Historical |",
]


def section_text():
    return (REPO / SECTION_FILE).read_bytes().decode("utf-8").replace("\r\n", "\n")


def plan_edit(text):
    if "\n### 149.4 " in text:
        sys.exit("plan: a Section 149.4 is there already")
    i = text.index("\n### 149.3 ")
    if text.find("\n## ", i + 1) >= 0 or text.find("\n### ", i + 1) >= 0:
        sys.exit("plan: Section 149.3 is not the last")
    for n in ("tag{533}", "tag{534}", "*Table 352.", "*Figure 436."):
        if n in text:
            sys.exit(f"plan: {n} is taken")
    start = text.index("\n## 149. ")
    for old, new in PLAN_SWAPS:
        if text.count(old) != 1 or text.index(old) < start:
            sys.exit("plan: a passage of Section 149 not found once")
        text = text.replace(old, new)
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
    git("update-ref", "-m", "commit: plan Section 149.4", "refs/heads/main", c, head)
    os.remove(idx)
    print(head[:8], "->", c[:8])
    print(git("diff", "--stat", head, c).decode())


if __name__ == "__main__":
    main()
