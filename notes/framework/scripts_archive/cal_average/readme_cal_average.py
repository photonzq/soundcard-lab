"""Appends this work's section to the scripts archive's index (scripts_archive/README.md): the Calibration page's
averaged input reading and the DMM's value in V pp (plan Section 95). Argument: the path of README.md.
"""
import sys

SECTION = """
## The input's reading averaged and the DMM's value in V pp (`cal_average/`, plan Section 95, interfaces.md Sections 22.4 and 22.5)

| Script | What it did | Status |
|---|---|---|
| `cal_average/plan_95_design.py` | Plan Section 95 as designs before the user's decisions: the reading of one second now and the ring's length, three ways of taking the seconds, the three means with Eqs. (356) to (358), what the page shows while a reading runs, the largest number of seconds, and the DMM's value in V pp (Eq. 359). Argument: the plan's path. | Historical |
| `cal_average/plan_95_decisions.py` | Plan Section 95: Figures 239 to 243, the field's name Amplitude (V pp), the user's decisions (95.7: the newest N seconds from the ring at once, the amplitude mean, at most 10 s) and the reading and the field as built with the checks (95.8). Argument: the plan's path. | Historical |
| `fig_cal_average.py` | The flow diagrams of plan Section 95: the three ways of taking the seconds (Figures 239 to 241) and the two DMM fields (Figure 242), with the layout check. | Figures 239 to 242 |
| `cal_average/fix_averages_comment.py` | `gateway/src/calibration.cpp`: the comment on `kReadAveragesMax` (the ring always holds 10 s; the gain-stability record's flicker floor from 1 to 10 s) reflowed within 120 characters. Argument: the file's path. | Historical |
| `cal_average/edit_calibration_js.py` | `frontend/web/calibration.js`: the averages kept in the browser and sent with Read, checked before sending; the DMM's value in V rms or V pp (`dmmFields`, `dmmChecked`), each field filling the other, Set K taking the one typed last; the averaged reading's title. Argument: the file's path. | Historical |
| `cal_average/edit_calibration_html.py` | `frontend/web/calibration.html`: the Amplitude (V pp) columns, the Input reading panel with Averages (s) and its information (Eq. 356 in MathML), and the Outputs' and Inputs' information texts. Argument: the file's path. | Historical |
| `cal_average/edit_page_check.py` | `frontend/checks/calibration_page_check.js`: nine panels with an information icon, the Inputs table's header, the refusals naming V rms or V pp, and 16 new checks (the averages, the V pp fields, the Outputs table's header). Argument: the repository root. | Historical |
| `cal_average/edit_gateway_check.py` | `gateway/checks/calibration_check.cpp`: a stand-in input whose newest second is quieter, and 35 checks of the averaged reading (the amplitude mean against the power and dB means, the reply, the state, clipping, the refusals). Argument: the repository root. | Historical |
| `cal_average/fix_long_lines.py` | Lines of the two checks over 120 characters wrapped, the checks unchanged. Argument: the repository root. | Historical |
| `cal_average/edit_interfaces.py` | `interfaces.md`: the `read` row's `averages` and refusals (Section 22.4), the state's `reading` fields, and the page's Input reading panel, V pp fields and checked fields (Section 22.5). Argument: the file's path. | Historical |
| `cal_average/cal_average_build.cmd` | Builds the gateway and `calibration_check` (release, Ninja) from a folder of the sources into `%LOCALAPPDATA%\\soundcard-engine-build\\cal-average-gateway`. Argument: the sources' root. | Reusable |
| `cal_average/cal_average_shots.py` | The Calibration page in headless Edge against a stand-in state: values typed into the V rms and V pp fields and an averaged reading, every element's box compared before and after (none moved), the tables' widths against their panels at 1600 and 1280 px, screenshots, and Figure 243. Arguments: the repository root and an output folder. | Figure 243 |
| `cal_average/commit_cal_average.py` | Commits this work on main in two commits, code and notes, through a private index: each blob through git's own conversion, checked against an ordinary read of the file and for NUL bytes, the plan's and this index's built from HEAD's text by this work's scripts (another session's section followed this one in the working tree); main moved only from the HEAD read at the start; the shared index given the new blobs for these paths alone. Arguments: the repository root and the private index's path. | Historical |
| `cal_average/readme_cal_average.py` | This section. Argument: this index's path. | Historical |
"""


def main():
    path = sys.argv[1]
    t = open(path, encoding="utf-8", newline="").read()
    if "(`cal_average/`, plan Section 95" in t:
        sys.exit("the section is there already")
    nl = "\r\n" if "\r\n" in t else "\n"
    t = t.rstrip("\r\n") + nl + SECTION.replace("\n", nl)
    open(path, "w", encoding="utf-8", newline="").write(t)
    print("index section appended")


if __name__ == "__main__":
    main()
