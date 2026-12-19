"""One-off edit of framework_plan.md, Section 97: Figure 247 (the upload placed by format) in 97.3, Figures 248 and 249
(the two ways of filling the tables) in 97.4, the user's decisions (97.5) and what was built, with the page's figure
(97.6, Figure 250). Section 97 need not be the plan's last: the decisions replace 97.5 up to the next section.

Argument: the path of framework_plan.md.
"""
import sys

FIG_247 = r"""
![Figure 247](figures/framework_calfiles_upload.png)

*Figure 247. The upload of a `.json` file as built: the gateway reads it whole and places it by its format, a preset
by its format alone, a calibration file or a fixture set only when the part that owns it reads it as its page's Load
would, and refuses any other JSON without writing anything. From `scripts_archive/fig_cal_files.py`.*
"""

FIGS_248_249 = r"""
![Figure 248](figures/framework_calfiles_state.png)

*Figure 248. Design A of Section 97.4: the tables built from the state the page receives, without a gateway change; a
calibration file's row then has its name alone. From `scripts_archive/fig_cal_files.py`.*

![Figure 249](figures/framework_calfiles_route.png)

*Figure 249. Design B, the one chosen: a listing route gives each file's note, time, size and the calibration in force;
the downloads and Delete go through each page's own route and request, so that its rules hold. From
`scripts_archive/fig_cal_files.py`.*
"""

DECISIONS = r"""### 97.5 Decisions

The user decided:

- **The files: both kinds, each in a table of its own** (Section 97.2, B): Calibrations and Impedance fixture sets,
  under Presets and above Your files.
- **The actions: Download, Delete and Upload** (Section 97.3): the Files page's Upload places a calibration file and a
  fixture set into their folders as it places a preset (Figure 247).
- **The rows: a listing route** (Section 97.4, B; Figure 249), with each file's note, time, size and the calibration
  in force.

### 97.6 The two tables, the route and the upload as built

**The gateway.** `GET /api/calibrations` (`files.cpp`, `calibrations_route`) answers `{calibrations: [...],
fixture_sets: [...]}` under the gateway's lock, since both folders follow the data folder's setting. The Calibration
part gives its list (`cal_files_listing` in `calibration.cpp`): each `.json` file of its folder whose `format` is
`scm-calibration-1`, by name without regard to case, as `list_cal_files` lists them, with `file`, `name`, `note`,
`created`, `instruments`, `bytes`, `mtime` (seconds since 1970) and `in_force` for the file `current.txt` names,
trimmed as `load_current_file` trims it; the files are read again only when the folder's names, sizes or times change.
The Impedance part gives its sets (`impedance_sets_listing` in `impedance.cpp`) in the order its page lists them, with
`file`, `name`, `comment`, `saved_at`, `steps`, `bytes` and `mtime`.

The upload (`data_upload_route`) reads a `.json` body whole, at most 16 MB (a preset's limit was 4 MB; a calibration
file with curves and equalisers runs to some hundreds of kilobytes), and places it by its `format` whatever the Folder
field says. A preset goes to `presets/` as before. A calibration file goes to `calibration/` when `cal_upload_check`
passes: the file's name without `.json` is one the Calibration page takes (letters, digits, spaces, dots, dashes and
underscores, up to 60 characters, not beginning or ending with a space or a dot), and `parse_cal_file_json` reads its
text as Load does. A set goes to `impedance_sets/` when `impedance_upload_check` passes: the name as the Impedance
page's `set_path` takes it, the set's format, and a `version` of at most 1, as Load and Import check them. Any other
JSON is refused with "Not uploaded: NAME is not a preset, a calibration file or a fixture calibration set (its format
is none of soundcard-preset, scm-calibration-1 and soundcard-impedance-calibration); the data folder takes WAV, RF64,
CSV and text files besides.", and a file its page could not read with "Not uploaded: NAME is a calibration file, but
REASON." or "... is a fixture calibration set, but REASON.". A name that exists answers 409 and is replaced only with
`replace=1`, after the page's question; the file is written as `NAME.part` and renamed once whole. After a set's
upload the Impedance part lists its sets again at the next state (`impedance_sets_changed`); the Calibration page's
list follows its folder at every state already.

**The page** (`frontend/web/files.html`, `files.js`, `files.css`). The tables Calibrations (Calibration, Note, Size)
and Impedance fixture sets (Set, Note, Size) take the other tables' columns and layout, the six tables sharing each
rule of `files.css`. A calibration's Note reads "in force, NOTE, saved TIME" and a set's "COMMENT, steps thru open
short load, saved TIME", the parts present only when there is something to say, the times in the browser's local
form as under Your files. Each row has JSON, a download from `GET /calibration/file/NAME.json` or
`GET /impedance/sets/NAME.json`, and Delete. Delete asks "Delete the calibration NAME from the disk? This cannot be
undone." and, for the calibration in force, adds "It is the calibration in force: it stays in force, marked not saved,
until another is loaded."; then it sends the Calibration page's `file` operation `delete` or the Impedance page's
`set_delete`. A refusal of this page's own request shows on the folder's line in the error colour: the calibration's
as "Calibration not deleted: REASON", the set's in the Impedance page's words, "The set was not deleted: REASON";
another page's refusal and a Delete done do not show. The lists come with the page's others on opening, on Refresh,
every 3 s and after an action. The information of the two tables and of Your files says what each holds, where the
Upload puts a `.json` file and which page loads it. Figure 250 shows the panel.

![Figure 250](figures/framework_calfiles_page.png)

*Figure 250. The Files page's Data folder panel with the two tables between Presets and Your files: two calibration
files, the first in force and the second with a note long enough to take two lines, and one fixture set. Stand-in
lists rendered by headless Edge from the page's markup, style sheets and script. From
`scripts_archive/cal_files/cal_files_shots.py`.*

**The checks.** `gateway/checks/files_check.cpp` runs 491 checks, 22 of them new: a calibration file and a fixture set
uploaded under the Folder `sounds` landing in `calibration/` and `impedance_sets/`, the calibration file written as
sent, the same name answered 409 and replaced with `replace=1`; a calibration file whose `outputs` is not a list, a
calibration under a name of 61 characters, a set of version 2 and a JSON file of another format each refused with its
message and nothing left behind; `GET /api/calibrations` listing the calibration files by name (the check's own
`bench` and the uploaded `bench A`, a file of another format left out) with `bench A`'s note, creation time,
instruments, size, modification time and `in_force` as `current.txt` names it, and no longer in force once
`current.txt` names another, and the set with its comment, `saved_at`, steps and size; and the calibration downloaded
through its page's route. `frontend/checks/files_page_check.js` runs 80 checks, 17 of them new: the lists fetched, the
rows, their notes, sizes and links, Delete's questions and the requests sent, the refusals of this page shown and
another page's not, and the empty tables; its check of `files.css` now names the six tables. The other 34 gateway
check programs and the other 26 page checks pass. `scripts_archive/cal_files/cal_files_shots.py` rendered the page in
headless Edge: every table of the data folder fits its panel at 1600 px (1244 px in 1244 px) and at 1280 px (924 px in
924 px), each row one line of 26 px but the long note's, 32 px.

The Size column gives megabytes to one decimal in all six tables (`size` in `files.js`), so that a calibration file of
48 kB reads "0.0 MB", as a preset of a few kilobytes does already; a finer unit for small files would change all six
tables and is left as it is.

Not done: a build and the checks on Linux, and an upload and a Delete through a browser against a running gateway.
"""


def main():
    path = sys.argv[1]
    t = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in t else "\n"
    t = t.replace("\r\n", "\n")

    def sub(old, new):
        nonlocal t
        if t.count(old) != 1:
            sys.exit(f"expected one of {old[:70]!r}, found {t.count(old)}")
        t = t.replace(old, new)

    sub("  is answered 409 and replaced only after the page's question, as for any upload. For the fixture sets the\n"
        "  Impedance page's Import does this already.\n",
        "  is answered 409 and replaced only after the page's question, as for any upload. For the fixture sets the\n"
        "  Impedance page's Import does this already.\n" + FIG_247)
    sub("  fetches it with the other lists on Refresh and when the page opens.\n",
        "  fetches it with the other lists on Refresh and when the page opens.\n" + FIGS_248_249)
    i = t.index("### 97.5 Decisions\n")
    j = t.find("\n## ", i)
    t = t[:i] + DECISIONS + ("\n" + t[j + 1:] if j >= 0 else "")
    t = t.replace("\n", nl)
    open(path, "w", encoding="utf-8", newline="").write(t)
    print("Section 97: figures, decisions and as built written")


if __name__ == "__main__":
    main()
