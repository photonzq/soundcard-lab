"""Appends this work's section to the scripts archive's index (scripts_archive/README.md): the calibration files and
the fixture calibration sets on the Files page (plan Section 97). Argument: the path of README.md.
"""
import sys

SECTION = """
## The calibration files on the Files page (`cal_files/`, plan Section 97, interfaces.md Section 8.2)

| Script | What it did | Status |
|---|---|---|
| `cal_files/plan_97_design.py` | Plan Section 97 as designs before the user's decisions: what the Files page leaves out and the two kinds of calibration file, which files to list, which actions, and where the rows come from. Argument: the plan's path. | Historical |
| `cal_files/plan_97_decisions.py` | Plan Section 97: Figures 247 to 250, the user's decisions (97.5: both kinds in two tables; Download, Delete and Upload; a listing route) and the tables, the route and the upload as built with the checks (97.6). Argument: the plan's path. | Historical |
| `fig_cal_files.py` | The flow diagrams of plan Section 97: the upload placed by format (Figure 247) and the two ways of filling the tables (Figures 248 and 249), with the layout check. | Figures 247 to 249 |
| `cal_files/edit_gateway_listing.py` | `calibration.h/.cpp`: `cal_files_listing` and `cal_upload_check`; `impedance.h/.cpp`: `impedance_sets_listing`, `impedance_upload_check` and `impedance_sets_changed`. Argument: the repository root. | Historical |
| `cal_files/edit_files_upload.py` | `files.cpp`: `GET /api/calibrations`, and the upload's `.json` files read whole and placed by their format when their own page could read them. Argument: the repository root. | Historical |
| `cal_files/fix_files_long_lines.py` | Three lines of `files.cpp` over 120 characters wrapped. Argument: the repository root. | Historical |
| `cal_files/edit_files_page.py` | `files.html` and `files.js`: the Calibrations and Impedance fixture sets tables, their information, Delete through each page's own request with its question, the refusals on the folder's line, the lists fetched with the others, and the Your files text on the JSON kinds. Argument: the repository root. | Historical |
| `cal_files/fix_files_js_line.py` | The Calibrations table's header line in `files.js` split within 120 characters. Argument: the repository root. | Historical |
| `cal_files/edit_files_css_check.py` | `files.css`: the six tables of the data folder share each rule; `files_page_check.js`: that layout and 17 checks of the two tables. Argument: the repository root. | Historical |
| `cal_files/edit_files_check.py` | `files_check.cpp`: `check_calibration_files`, the uploads placed and refused, the listing route and a download. Argument: the repository root. | Historical |
| `cal_files/fix_files_check_list.py` | `files_check.cpp`: a refusal compared by its beginning, and the list of calibrations checked by name beside the check's own `bench.json`. Argument: the repository root. | Historical |
| `cal_files/edit_docs.py` | `interfaces.md` Section 8.2 (the upload's JSON kinds, the two tables, `GET /api/calibrations`, Delete) and `calibration_file_format.md` (Table 1's Upload, Sections 3.1 and 4.1, the open point on importing settled). Arguments: the two files' paths. | Historical |
| `cal_files/cal_files_build.cmd` | Builds the gateway and its check programs (release, Ninja) from a folder of the sources into `%LOCALAPPDATA%\\soundcard-engine-build\\cal-files-gateway`. Argument: the sources' root. | Reusable |
| `cal_files/cal_files_shots.py` | The Files page in headless Edge against a file server answering its lists with stand-ins: each table's width against its panel and its rows' heights at 1600 and 1280 px, screenshots, and Figure 250. Arguments: the repository root and an output folder. | Figure 250 |
| `cal_files/commit_cal_files.py` | Commits this work on main in two commits, code and notes, through a private index: each blob through git's own conversion, checked against an ordinary read of the file and for NUL bytes, the plan's and this index's built from HEAD's text by this work's scripts (another session's section followed this one in the working tree); main moved only from the HEAD read at the start; the shared index given the new blobs for these paths alone. Arguments: the repository root and the private index's path. | Historical |
| `cal_files/readme_cal_files.py` | This section. Argument: this index's path. | Historical |
"""


def main():
    path = sys.argv[1]
    t = open(path, encoding="utf-8", newline="").read()
    if "(`cal_files/`, plan Section 97" in t:
        sys.exit("the section is there already")
    nl = "\r\n" if "\r\n" in t else "\n"
    t = t.rstrip("\r\n") + nl + SECTION.replace("\n", nl)
    open(path, "w", encoding="utf-8", newline="").write(t)
    print("index section appended")


if __name__ == "__main__":
    main()
