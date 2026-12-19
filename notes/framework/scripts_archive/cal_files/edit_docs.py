"""One-off edit for plan Section 97: interfaces.md Section 8.2 (the upload's .json files placed by their format, and the
Calibrations and Impedance fixture sets tables with GET /api/calibrations and Delete through each page's own request),
and calibration_file_format.md (Table 1's Upload row, Sections 3.1 and 4.1, and the open point on importing a
calibration file, now settled).

Arguments: the path of interfaces.md and the path of calibration_file_format.md (the working files, or copies of the
committed texts).
"""
import sys


def edit(path, pairs):
    t = open(path, encoding="utf-8", newline="").read()
    crlf = "\r\n" in t
    t = t.replace("\r\n", "\n")
    for old, new in pairs:
        if t.count(old) != 1:
            sys.exit(f"{path}: expected one of {old[:70]!r}, found {t.count(old)}")
        t = t.replace(old, new)
    if crlf:
        t = t.replace("\n", "\r\n")
    open(path, "w", encoding="utf-8", newline="").write(t)
    print("edited", path)


edit(sys.argv[1], [
    ("  once whole. It takes WAV, RF64, CSV and text files; a `.json` file goes to `presets/` and only when it is a preset.\n"
     "  The answer is `{ok, message, file, bytes}`, status 200; 409 with `exists: true` when the file is there and `replace`\n"
     "  is not 1 (the page then asks and sends it again with `replace=1`); 400 for a kind, a folder (the program's own, `..`,\n"
     "  another character) or a body that did not arrive whole; 507 when the disk lacks room for the body and 64 MiB.\n",
     "  once whole. It takes WAV, RF64, CSV and text files. A `.json` file is read whole first, 16 MB at most, and goes by\n"
     "  its `format` whatever `dir` says (framework_plan.md, Section 97): a preset (`soundcard-preset`) to `presets/`; a\n"
     "  calibration file (`scm-calibration-1`) to `calibration/` when its name is one the Calibration page takes and its\n"
     "  text reads as that page's Load reads it; a fixture calibration set (`soundcard-impedance-calibration`) to\n"
     "  `impedance_sets/` when its name is one the Impedance page takes and its `version` one that page's Load reads; any\n"
     "  other JSON is refused (\"Not uploaded: NAME is not a preset, a calibration file or a fixture calibration set ...\",\n"
     "  or \"Not uploaded: NAME is a calibration file, but REASON.\"). After an upload into `impedance_sets/` the state\n"
     "  lists the sets again. The answer is `{ok, message, file, bytes}`, status 200; 409 with `exists: true` when the file\n"
     "  is there and `replace` is not 1 (the page then asks and sends it again with `replace=1`); 400 for a kind, a folder\n"
     "  (the program's own, `..`, another character), a JSON file of another format or one its page could not read, or a\n"
     "  body that did not arrive whole; 507 when the disk lacks room for the body and 64 MiB.\n"),
    ("  former in a table Presets below the saved snapshots, with a JSON download and Delete (Section 36.6).\n",
     "  former in a table Presets below the saved snapshots, with a JSON download and Delete (Section 36.6).\n"
     "- **Calibrations and Impedance fixture sets** lie in the folder's `calibration/` and `impedance_sets/`. The page\n"
     "  lists them in two tables below Presets, from `GET /api/calibrations`: `{calibrations: [{file, name, note, created,\n"
     "  instruments, bytes, mtime, in_force}], fixture_sets: [{file, name, comment, saved_at, steps, bytes, mtime}]}`, the\n"
     "  calibration files whose `format` is `scm-calibration-1` by name without regard to case, `in_force` true for the\n"
     "  file `current.txt` names, and the sets as the Impedance page lists them, `mtime` in seconds since 1970\n"
     "  (framework_plan.md, Section 97). A row's Note gives \"in force\", the note or the set's comment and steps, and when\n"
     "  the file was saved. Each row has a JSON download from its page's own route (`GET /calibration/file/NAME.json`,\n"
     "  Section 22.4; `GET /impedance/sets/NAME.json`) and Delete, which asks first, saying of the calibration in force that\n"
     "  it stays in force, marked not saved, and sends the owning page's own request (`{type: \"calibration\", action:\n"
     "  \"file\", op: \"delete\", name}`; `{type: \"impedance\", action: \"set_delete\", name}`). A refusal of this page's\n"
     "  request shows on the folder's line (\"Calibration not deleted: REASON\", or the Impedance page's \"The set was not\n"
     "  deleted: REASON\"); a Delete done shows only as the row leaving its table.\n"),
])

edit(sys.argv[2], [
    ("| Upload | Import on the page | None: a file is copied into the folder by hand |",
     "| Upload | Import on the page; the Files page's Upload | The Files page's Upload (`interfaces.md`, Section 8.2) |"),
    ("Section 4), which writes it into the sets' folder (Section 3.5).\n",
     "Section 4), which writes it into the sets' folder (Section 3.5). The Files page lists the sets too, with the same\n"
     "download and Delete, and its Upload writes a set into the folder under the file's own name when the format is the\n"
     "set's and its `version` one Load reads (`interfaces.md`, Section 8.2; `framework_plan.md`, Section 97).\n"),
    ("`GET /calibration/file/NAME.json` downloads a file as it is on disk. There is no import of a whole file: a file made\n"
     "elsewhere is copied into the folder and then loaded.",
     "`GET /calibration/file/NAME.json` downloads a file as it is on disk. A file made elsewhere comes in through the Files\n"
     "page's Upload, which writes a `.json` file whose `format` is `scm-calibration-1` into this folder when its name is\n"
     "one the page takes and it reads as Load reads it (`interfaces.md`, Section 8.2; `framework_plan.md`, Section 97), or\n"
     "is copied into the folder by hand; Load then puts it in force. The Files page also lists the files, with the same\n"
     "download and Delete."),
    ("- **Importing a calibration file.** The Calibration page has no import of a whole JSON file, so a file from another\n"
     "  computer is copied into the folder by hand. The cases are: keep it so, or add an Import like the impedance page's,\n"
     "  checking the format and choosing a free name.\n",
     "- **Importing a calibration file**, settled: the Files page's Upload writes a calibration file from another computer\n"
     "  into the folder under its own name, after checking it as Load reads it, and asks before replacing one of that\n"
     "  name (Section 4.1; `framework_plan.md`, Section 97). The Calibration page itself still has no Import.\n"),
])
