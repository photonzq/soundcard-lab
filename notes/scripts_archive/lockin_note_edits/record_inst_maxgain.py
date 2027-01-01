"""Historical: the commit of the INST mode's and the highest gain's results. notes/lockin_performance.md as edited by
edit_inst_maxgain.py, fixups_1.py to fixups_3.py and one rewrap of Section 3's reserve paragraph (all beside this
script), committed whole once HEAD's blob is still the one the edits were made on; the two new scripts and the figure of
Section 4; these edit scripts; plan Subsection 183.6 inserted before "## 184." of framework_plan.md; and the new
scripts' rows in this archive's index after lockin_dynamic_range.py's. The plan and the index are committed as HEAD's text with
these hunks alone, never the working file, which other sessions may be editing; their working files are written only
when they hold HEAD's text, or the hunk is applied to them as they stand if its anchor is there once. Main moves only if
it is still the HEAD read; the shared index's entries for these paths are then set, and the committed blobs read back.

Usage, from anywhere:  python record_inst_maxgain.py <repository root> <note's base blob> [--commit <message file>]
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

PLAN = "notes/framework/framework_plan.md"
INDEX = "notes/scripts_archive/README.md"
NOTE = "notes/lockin_performance.md"
HERE = "notes/scripts_archive/lockin_note_edits"
WHOLE = [NOTE, "notes/scripts_archive/lockin_inst_and_maxgain.py", "notes/scripts_archive/fig_lockin_maxgain.py",
         f"{HERE}/edit_inst_maxgain.py", f"{HERE}/fixups_1.py", f"{HERE}/fixups_2.py", f"{HERE}/fixups_3.py",
         f"{HERE}/record_inst_maxgain.py"]
PNG = ["notes/figures/lockin_maxgain_response_noise.png"]
PLAN_ANCHOR = "\n## 184. "
SUB = """### 183.6 The input noise measured in volts at the highest gain

Since this section was written, the user took spectra of the E2x2's three inputs at their highest gain, each with a
5 mVpp tone swept by hand and with its input shorted (`notes/lockin_performance.md`, Section 4). They give the first
benchmark of Table 419 in volts at the most sensitive setting: near 1 kHz the shorted inputs' noise referred to the
connector is 1.79 nV/√Hz on the microphone input, 12.3 nV/√Hz on input 2's INST mode and 32.8 nV/√Hz on the line
input, the microphone input's flat to 20 kHz. The volts per full-scale unit come from the generator's 5 mVpp setting,
whose accuracy and load setting were not checked; the calibration stored with the spectra puts the microphone input
1.70 dB higher, at 2.18 nV/√Hz. At that gain all three inputs are 3 dB down at 19 to 23 kHz, which the gain-accuracy
benchmark will meet above 10 kHz. The same note adds the INST mode at a low gain: alone it is like the other inputs,
$-156.7$ dBFS/√Hz near 1 kHz, but through the loop it picks up the odd harmonics of the 60 Hz mains, 10 to 23 dB above
its floor, with the cable into its unbalanced input. The largest clean input per gain, and the noise at the lower gains
in volts, remain to be measured.
"""
ROW_ANCHOR_START = "| `lockin_dynamic_range.py` |"
ROWS = (
    "| `lockin_inst_and_maxgain.py` | The INST mode of input 2 at a low gain, looped and shorted (the noise and range in "
    "bands, the densities, with the floor between the mains lines for the loop, the lock-in's range, the loop's "
    "harmonics and mains lines, the bound on the output's crosstalk), and the three inputs at their highest gain (a "
    "5 mVpp tone swept by hand under the peak hold, a moving maximum over ±1.2 kHz cropped to 1 to 90 kHz: the "
    "response, the volts per full-scale unit and the input-referred noise), from spectra saved with the main page's "
    "Save CSV (kept outside the repository); run as `python lockin_inst_and_maxgain.py inst <loop> <shorted>` or "
    "`python lockin_inst_and_maxgain.py maxgain <six spectra>`. | Tables 2 to 5 of `../lockin_performance.md` |\n"
    "| `fig_lockin_maxgain.py` | The response and the input-referred noise of the three inputs at their highest gain, "
    "by `lockin_inst_and_maxgain.py`'s method. | Figure 5 of `../lockin_performance.md`, "
    "`lockin_maxgain_response_noise` (PDF in the git-ignored "
    "`../framework/research_records/lockin_benchmarks/local/`) |\n"
    "| `lockin_note_edits/` | One-off edits of `../lockin_performance.md` for the INST mode and the highest gain "
    "(`edit_inst_maxgain.py`, then `fixups_1.py` to `fixups_3.py`), and `record_inst_maxgain.py`, their commit with "
    "plan Subsection 183.6 and these rows. Historical. | Note edited |\n")


def git(root, *args, data=None, env=None):
    done = subprocess.run(["git", "-C", str(root), *args], input=data, capture_output=True, env=env)
    if done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {done.stderr.decode('utf-8', 'replace')}")
    return done.stdout


def with_hunk(text, path):
    if path == PLAN:
        if "\n### 183.6 " in text or text.count(PLAN_ANCHOR) != 1:
            return None
        return text.replace(PLAN_ANCHOR, "\n" + SUB + PLAN_ANCHOR, 1)
    if "`lockin_inst_and_maxgain.py`" in text or text.count(ROW_ANCHOR_START) != 1:
        return None
    i = text.index(ROW_ANCHOR_START)
    j = text.index("\n", i) + 1
    return text[:j] + ROWS + text[j:]


def check_lines(text):
    long = [ln for ln in text.split("\n") if not ln.startswith(("|", "#")) and len(ln) > 120]
    if long:
        raise SystemExit(f"lines over 120 characters: {long}")


def main():
    root = Path(sys.argv[1]).resolve()
    note_base = sys.argv[2]
    check_lines(SUB)
    if (root / ".git" / "index.lock").exists():
        raise SystemExit("the index is locked by another git command; nothing committed")
    if git(root, "symbolic-ref", "HEAD").decode().strip() != "refs/heads/main":
        raise SystemExit("HEAD is not main; nothing committed")
    head = git(root, "rev-parse", "HEAD").decode().strip()
    if git(root, "rev-parse", f"{head}:{NOTE}").decode().strip() != note_base:
        raise SystemExit(f"{NOTE}: HEAD's blob is no longer {note_base[:8]}; nothing committed")
    old, new = {}, {}
    for path in (PLAN, INDEX):
        old[path] = git(root, "show", f"{head}:{path}").decode("utf-8")
        new[path] = with_hunk(old[path], path)
        if new[path] is None:
            raise SystemExit(f"{path}: HEAD's text has no single anchor, or holds the hunk already")
    contents = {path: text.encode("utf-8") for path, text in new.items()}
    for path in WHOLE:
        data = (root / path).read_bytes().replace(b"\r\n", b"\n")
        if b"\0" in data:
            raise SystemExit(f"{path}: NUL bytes, a stale read; nothing committed")
        contents[path] = data
    check_lines(contents[NOTE].decode("utf-8"))
    for path in PNG:
        data = (root / path).read_bytes()
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise SystemExit(f"{path}: not a PNG, a stale read; nothing committed")
        contents[path] = data
    if "--commit" not in sys.argv:
        for path in contents:
            print(f"{path}: {len(contents[path])} bytes ready")
        return
    message = Path(sys.argv[sys.argv.index("--commit") + 1]).read_bytes()
    blobs = {p: git(root, "hash-object", "-w", "--stdin", data=d).decode().strip() for p, d in contents.items()}
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))
        git(root, "read-tree", head, env=env)
        for path, blob in blobs.items():
            git(root, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env)
        tree = git(root, "write-tree", env=env).decode().strip()
    commit = git(root, "commit-tree", tree, "-p", head, "-F", "-", data=message).decode().strip()
    git(root, "update-ref", "refs/heads/main", commit, head)
    for path, data in contents.items():
        same = git(root, "show", f"{commit}:{path}") == data
        print(f"{path}: {'committed as written' if same else 'DIFFERS in the commit'}")
    for path in (PLAN, INDEX):
        target = root / path
        raw = target.read_bytes()
        crlf = b"\r\n" in raw
        text = raw.decode("utf-8").replace("\r\n", "\n")
        if text == new[path]:
            state = "holds the result already"
        else:
            result = new[path] if text == old[path] else with_hunk(text, path)
            if result is None:
                state = "LEFT ALONE: it holds other changes and the anchor is not there once"
            else:
                target.write_bytes((result.replace("\n", "\r\n") if crlf else result).encode("utf-8"))
                state = "written" if text == old[path] else "written, keeping the other changes it held"
        print(f"{path} (working file): {state}")
    done = subprocess.run(["git", "-C", str(root), "reset", "-q", "--", *blobs.keys()], capture_output=True)
    print("shared index:", "set for these paths" if done.returncode == 0
          else "NOT set: " + done.stderr.decode("utf-8", "replace").strip())
    print(f"main {head[:8]} -> {commit[:8]}")


if __name__ == "__main__":
    main()
