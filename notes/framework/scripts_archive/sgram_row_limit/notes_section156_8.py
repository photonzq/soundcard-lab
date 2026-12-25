"""Plan Section 156.8, the spectrogram's row limit and combining as built, put after Section 156.7 (before Section 157,
which came after it on main), adding no numbered item; and the rows of this folder in scripts_archive/README.md. Applied
to the working files (their line endings kept); commit_row_limit.py --with-notes commits them with the code.

    python notes_section156_8.py        (from the repository's root)
"""
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")
README = Path("notes/framework/scripts_archive/README.md")

TEXT = r"""### 156.8 The row limit and the combining as built

The user's choices of Section 156.7 are built. The gateway's spectrogram takes two more settings, `max_rows`, the most
rows a second (100, 50, 25, 10 or 5; `kSgramMaxRows`, `processing.h`), and `combine` (`mean` or `peak`), in the
`spectrogram` message, in the state and in presets; a value outside the lists is left out. With `mean` a row is, as
before, the mean of the power of the $k = \lceil S/L \rceil$ segments it takes, $S$ the segments a second and $L$ the
limit; with `peak` it is each bin's largest power over them (`sgram_segment_done`). The spectrogram's FFT dialog shows
two lists for them beside the window, Rows a second, at most and Combined by, for the spectrogram only; its column New
row every gives $k h / f_\mathrm{s}$ with the gateway's own expression for $k$, its basis line ends with the limit and
the combining, and its information says what each does (interfaces.md, Sections 8 and 8.7; preset_file_format.md,
Section 7.3). The defaults are 100 and the power mean, so that nothing changes until the user chooses. The Python
reference (`frontend/scm_client/processing.py`) follows the same rule.

What was checked, on the commit's own build (`check_commit.ps1`, every check of the program):

- **The rows.** `main_check` feeds one second of a 1 kHz tone whose level swings at 3 Hz, a 5 ms burst at 5 kHz and
  noise through the spectrogram at 2048 points and 75 % overlap, once with the default limit and once at 25 rows a
  second for each combining. At 25 the gateway takes four segments a row, the rows are a quarter as many (22 against
  90) and 42.7 ms apart, and every bin of every row equals 10 log10 of the mean of the four unlimited rows' powers to
  within $7.1 \times 10^{-6}$ dB (the rows are 32-bit floats), and with the peak hold the largest of them exactly. A
  limit of 37 and a combining "median" leave the settings as they were.
- **The message, the state and presets.** `preset_check` sets 25 and the peak hold by message, leaves out 37 and
  "median", saves both in a preset's `spectrogram` section and loads them back; every section of a saved preset still
  loads without a field the loader does not know. The reference state of the gateway checks
  (`gateway/checks/data/main_gateway.json`) has the two settings at their defaults in each of its 35 snapshots.
- **The page.** `page_logic_check.js` finds the two lists in the spectrogram's dialog and not in the spectrum's, sends
  25 and then the peak hold with the spectrogram's settings, reads 42.7 ms in the 2048 row, and follows the state into
  the lists; the Generator page's check, whose dialog has no such lists, passes as before.
- **All of it.** The commit's own build passed every check of the program, the engine's, the gateway's (`main_check`
  1077 checks, `preset_check` 172) and the pages'; its compiler warnings were the 15 of `correlation_check.cpp` that
  were there before.

The scripts are in `scripts_archive/sgram_row_limit/`: `edit_row_limit.py` made the changes, `commit_row_limit.py`
committed them through a private index, and this subsection came from `notes_section156_8.py`.
"""

README_BLOCK = """
## The spectrogram's row limit and combining (`sgram_row_limit/`, plan Section 156.8)

| Script | What it does | Output |
|---|---|---|
| `sgram_row_limit/edit_row_limit.py` | The gateway's row limit (`max_rows`: 100, 50, 25, 10 or 5) and combining (`mean` or `peak`) as user settings: the gateway's spectrogram, message, state and presets, its checks and reference data, the Python reference, the main page's FFT dialog and its check, interfaces.md and preset_file_format.md; `python edit_row_limit.py REPO_ROOT` on the working files. | Historical |
| `sgram_row_limit/commit_row_limit.py` | Commits those files on top of main through a private index (a commit object to check first; `--update` moves main, `--with-notes` adds the plan and this README). | Historical |
| `sgram_row_limit/notes_section156_8.py` | Plan Section 156.8, the row limit as built, put after 156.7, and these rows. | Historical |
"""


def rewrite(path, fn):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    out = fn(raw.replace("\r\n", "\n"))
    path.write_bytes((out.replace("\n", "\r\n") if crlf else out).encode("utf-8"))


def plan_edit(text):
    if "\n### 156.8 " in text:
        raise SystemExit("plan: a 156.8 is there already")
    if any(t in TEXT for t in ("@WORST_MEAN@", "@WORST_PEAK@", "@ALL_CHECKS@")):
        raise SystemExit("the check results are not filled in yet")
    anchor = "\n## 157. "
    if text.count(anchor) != 1 or text.count("\n### 156.7 ") != 1:
        raise SystemExit("plan: Section 157 or 156.7 not found once")
    i = text.index(anchor)
    return text[:i].rstrip("\n") + "\n\n" + TEXT.rstrip("\n") + "\n" + text[i:]


def readme_edit(text):
    if "`sgram_row_limit/" in text:
        raise SystemExit("README: the rows are there already")
    return text.rstrip("\n") + "\n" + README_BLOCK


if __name__ == "__main__":
    rewrite(PLAN, plan_edit)
    rewrite(README, readme_edit)
    print("written", PLAN, README)
