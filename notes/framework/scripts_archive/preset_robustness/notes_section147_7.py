"""Plan Section 147.7, the table resampled to at most 2^26 samples (the user's choice), placed after Section 147.6;
preset_file_format.md, Section 5.4, one sentence; this script's row in scripts_archive/README.md. Each edit is a
function of a file's text: applied to the working files (no option) or, with --commit MESSAGE_FILE, to HEAD's blobs,
committed with this script through a temporary index on top of main (update-ref with the old HEAD as guard). Run from
the repository's root."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path.cwd()
PLAN = "notes/framework/framework_plan.md"
FORMAT = "notes/framework/preset_file_format.md"
README = "notes/framework/scripts_archive/README.md"
SELF = "notes/framework/scripts_archive/preset_robustness/notes_section147_7.py"

SECTION = """### 147.7 A table resampled to at most $2^{26}$ samples, the user's choice

Section 147.6 left one path open: a table file whose header states a low rate. The user chose a bound of $2^{26}$
samples on the length the resampler makes (`kMaxResampledTable` in `arb_table.cpp`), 256 MiB of floats and 23 min at
48 kHz. `arb_prepare` gives `arb_resample` the smaller of its caller's limit and that bound, and `arb_resample`
refuses a longer result before it allocates anything, with its own reason ("resampled waveform is too long (DURATION;
max DURATION)"). A table played at its own rate keeps the 32-bit limit of plan Section 57. The 4 194 304 frames
stated at 47 Hz of Section 147.6, $4.28\\times10^{9}$ samples at 48 kHz, are now refused at once (c2de47b2).
`arb_table_check`'s `check_resampled_limit` shows it, nothing being kept, and the same samples played at their own
rate are still taken (102 checks); `gen_check` passes (1837).
"""

FORMAT_OLD = "is refused before it is read. A played file may state a sample rate"
FORMAT_NEW = ("is refused before it is read; a table resampled to the output's rate may be at most $2^{26}$ samples long "
              "(23 min at 48 kHz), and a longer result is refused before it is made. A played file may state a sample "
              "rate")

ROW_AFTER = "| `preset_robustness/fix_e_calibration_paths.py` |"
ROW = ("| `preset_robustness/notes_section147_7.py` | Plan Section 147.7 (the table resampled to at most 2^26 samples, "
       "the user's choice) after Section 147.6, a sentence in preset_file_format.md, Section 5.4, and this row; "
       "`--commit MESSAGE_FILE` commits HEAD's blobs with the edits through a temporary index. Run from the "
       "repository's root. | Historical |")


def plan_edit(text):
    if "### 147.7 " in text:
        sys.exit("plan: a Section 147.7 is there already")
    i = text.index("### 147.6 ")
    j = text.find("\n## ", i)
    if j < 0:
        return text.rstrip("\n") + "\n\n" + SECTION
    return text[:j + 1] + SECTION + "\n" + text[j + 1:]


def format_edit(text):
    if text.count(FORMAT_OLD) != 1:
        sys.exit("preset_file_format.md: the anchor not found once")
    return text.replace(FORMAT_OLD, FORMAT_NEW)


def readme_edit(text):
    lines = text.split("\n")
    if ROW in lines:
        sys.exit("README: the row is there already")
    at = [k for k, ln in enumerate(lines) if ln.startswith(ROW_AFTER)]
    if len(at) != 1:
        sys.exit("README: the anchor row not found once")
    lines.insert(at[0] + 1, ROW)
    return "\n".join(lines)


EDITS = {PLAN: plan_edit, FORMAT: format_edit, README: readme_edit}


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
    blobs[SELF] = (REPO / SELF).read_bytes().replace(b"\r\n", b"\n")
    fd, idx = tempfile.mkstemp(prefix="scm-index-")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", head, env=env)
    for f, data in blobs.items():
        if b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
        sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"100644,{sha},{f}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    git("update-ref", "-m", "commit: plan Section 147.7", "refs/heads/main", c, head)
    os.remove(idx)
    print(head[:8], "->", c[:8])
    print(git("diff", "--stat", head, c).decode())


if __name__ == "__main__":
    main()
