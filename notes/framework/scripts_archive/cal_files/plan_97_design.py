"""One-off edit of framework_plan.md: Section 97, the calibration files on the Files page, as designs with their cases,
before the user's decisions.

Argument: the path of framework_plan.md. The section is appended at the end; the script refuses to run twice, and
refuses when the plan's last section is not 96.
"""
import sys

SECTION = r"""

## 97. The calibration files on the Files page

The user asked that the saved calibration files also be shown on the Files page, for download. This section says
where they are and what the Files page shows now (Section 97.1), and gives the choices with their cases: which files
(Section 97.2), which actions each row has (Section 97.3), and what a row shows and where the list comes from
(Section 97.4). The decisions follow in Section 97.5.

### 97.1 The Files page leaves out the program's own folders, the calibration folders among them

The Files page's Data folder panel has four tables: Recordings, Saved snapshots, Presets and Your files. Presets
(`GET /api/presets`, Section 86.13) lists the data folder's `presets/` with each preset's name, its note and the time
it was saved, its size, a JSON download and Delete. Your files (`GET /api/data/files`, Section 86.18) lists the files
of the data folder's subfolders that are not the program's own; `rec_data_reserved` in `record_files.cpp` names those
as `snapshots`, `presets`, `calibration`, `impedance_sets`, `lockin_history` and `meters_log`, so that no calibration
file appears there, and the page's Upload and Delete cannot reach them.

The program keeps two kinds of calibration file (`calibration_file_format.md`, Table 1):

- **The Calibration page's files**, `calibration/NAME.json` (format `scm-calibration-1`), with `calibration/current.txt`
  naming the file in force. Each downloads from `GET /calibration/file/NAME.json` as it is on disk; the state's
  `calibration.files` lists their names (`list_cal_files`), and the Calibration page's file panel offers New, Save,
  Load and Delete. A file made elsewhere has no upload: it is copied into the folder by hand.
- **The Impedance page's fixture calibration sets**, `impedance_sets/NAME.json` (format
  `soundcard-impedance-calibration`), each with its comment and the time it was saved. Each downloads from
  `GET /impedance/sets/NAME.json`; the Impedance page lists them in its sets panel and imports a downloaded set.

Only the page that owns each kind lists it now.

### 97.2 Which files the Files page lists

- **A. The Calibration page's files only.** One table, "Calibrations". The fixture sets stay on the Impedance page
  alone.
- **B. Both kinds, each in a table of its own**, "Calibrations" and "Impedance fixture sets", under Presets and above
  Your files. Both are calibration data that the user may want to back up or move to another computer, and neither
  shows anywhere on the Files page now. The Impedance page keeps its own list and Import.

Recommended: B, since both kinds are hidden from the Files page in the same way and both download already.

### 97.3 Which actions each row has

- **Download only**, as the request names it: a JSON link per row to the route that serves the file already. Nothing
  on the page changes a file, so the owning page's rules (the file in force, its unsaved changes) are not touched.
- **Download and Delete**, as the Presets table has them. Delete sends the owning page's own request (the calibration
  `file` operation `delete`, or the impedance set's delete), so that its rules hold: the Calibration page's Delete
  marks the calibration in force as not saved when its file is the one deleted. The Files page would ask first, as
  its other Deletes do.
- **Download, Delete and Upload.** The Files page's Upload, which already sends a preset to `presets/` whatever the
  Folder field says, would also send a calibration file to `calibration/` and a fixture set to `impedance_sets/`
  when the JSON's `format` names one, refusing any other JSON as now. A calibration file made on another computer
  then needs no copying by hand; it is listed on the Calibration page and loaded there with Load. A name that exists
  is answered 409 and replaced only after the page's question, as for any upload. For the fixture sets the
  Impedance page's Import does this already.

Recommended: Download only, as asked; Upload is the natural partner of a download for moving a calibration between
computers, and is offered rather than built unasked.

### 97.4 What a row shows, and where the list comes from

- **A. The names only, from the state the page already receives.** Every state message carries every field
  (`interfaces.md`, Section 8.11), so the Files page can read `calibration.files` and the impedance state's sets and
  build the tables with a link each. No gateway change; but a calibration file's row has only its name (the state
  gives no note, time or size), while a set's row has its comment, when it was saved and its steps, as the
  Impedance page shows them, without the file's size.
- **B. A listing route**, `GET /api/calibrations`, giving for each file its name, its note (a calibration file's
  `note`, a set's `comment`), when it was made or saved (`created`, `saved_at`), the file's size and modification
  time, and, for a calibration file, whether it is the one in force (`current.txt`). The tables then read as Presets
  does: Name, Note (with "in force" and the time), Size and the links. The gateway reads each file's top-level fields
  when the list changes, keyed on the files' names, sizes and times as `list_cal_files` caches its list, and the page
  fetches it with the other lists on Refresh and when the page opens.

Recommended: B, which makes the tables as informative as Presets at the cost of one route.

### 97.5 Decisions

Open: the files (Section 97.2), the actions (Section 97.3) and the rows' source (Section 97.4).
"""


def main():
    path = sys.argv[1]
    with open(path, "r", encoding="utf-8", newline="") as f:
        text = f.read()
    if "\n## 97. " in text:
        sys.exit("Section 97 is there already")
    last = text.rfind("\n## ")
    if not text[last:].startswith("\n## 96. "):
        sys.exit("the plan's last section is not 96")
    nl = "\r\n" if "\r\n" in text else "\n"
    body = SECTION.strip("\n").replace("\n", nl)
    text = text.rstrip("\r\n") + nl + nl + body + nl
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    print("appended Section 97,", len(body), "characters")


if __name__ == "__main__":
    main()
