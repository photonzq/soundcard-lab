"""Notes for the Impedance spot's Save spot CSV from the lock-in history on disk (plan Section 57, the user's choices):
a paragraph at the end of plan Section 57, the contract's spot and route sentences (interfaces.md, Section 13.1), the
review's Removed table, and this work's rows in the scripts archive's README. Run once from notes/framework; refuses
if an anchor is missing."""

from pathlib import Path

HERE = Path(__file__).resolve().parent.parent.parent


def edit(name, pairs):
    p = HERE / name
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        if s.count(a) != 1:
            raise SystemExit(f"{name}: anchor found {s.count(a)} times: {a[:70]!r}")
        s = s.replace(a, b)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", name)


PARA = r"""**The Impedance spot's readings behind Save spot CSV.** The Impedance page kept its spot readings of the last hour
for its strip chart and its Save spot CSV. The user chose to take the CSV from the lock-in's recording instead, driven
by the lock-in's own Start saving / Stop saving, and to leave the strip chart drawing from the page's readings over its
span (up to an hour). The spot mode reads demodulator 7, set to the ratio of U2 to U1 (`ratio_to`), and the engine
forms that ratio before it writes the lock-in stream (`engine/src/lockin.cpp`), so the recording already holds, frame
by frame, the value the live reading corrects. The gateway's route `/impedance/spot.csv` takes a view of the
recording and copies the correction's inputs under its lock (the steps in use, the mode, $R$, the standard, the input
type, the interpolation and the spot frequency), then reads demodulator 7's frames without the lock
(`lkd_each_frame`), corrects them 8192 at a time with `imp_correct` and writes $Z$ and Eq. (27)'s quantities as it
reads, so that a recording of any length goes out without holding the gateway. Two things the recording does not keep
follow from that: each row uses the spot frequency and the calibration set at the download, and the rows have no
settled, overload, mean or flags columns. A HEAD request answers whether the recording holds frames of demodulator 7;
when it holds none, the page saves its own readings of the last hour, as before. The Spot panel's new button drives
the lock-in's recording (message `lockin`, `history_record`) and follows the state's `lockin.history_recording`.
`gateway/checks/files_check.cpp` checks the route: 404 without frames of demodulator 7 (HEAD and GET); with 50 frames
at 100 Sa/s, ten of them without a value, a header and 40 rows, the time as the index over the rate (20 s, and 20.3 s
after the gap), the frequency 1000 Hz, and $Z = 92.425 + 38.580\,j\ \Omega$ for the ratio $0.5 + 0.1\,j$, as
`imp_correct` gives it with the defaults (series, $R = 100\ \Omega$, line input, no steps; Eq. 1 alone gives
$92.3 + 38.5\,j\ \Omega$, the input's loading the rest). `frontend/checks/impedance_page_check.js` checks the button.

"""


def main():
    plan = HERE / "framework_plan.md"
    raw = plan.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    start = s.index("## 57. The stepped sine with any number of points")
    end = s.index("## 58.", start)
    s = s[:end] + PARA + s[end:]
    plan.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited framework_plan.md")
    edit("interfaces.md", [
        ("""The page keeps the spot readings of the last hour, draws one quantity against time over a span of 30 s to 1 h, and saves them as CSV (every quantity from the latest ratio and from its mean, the spread of $|Z|$ and the flags, against time).""",
         """The page keeps the spot readings of the last hour and draws one quantity against time over a span of 30 s to 1 h. Save spot CSV takes `/impedance/spot.csv` when the lock-in's recording holds frames of demodulator 7 (framework_plan.md, Section 57): every frame, its time in the recording's time base, the spot frequency and the calibration set at the download, $Z$ and every quantity of Eq. 27 from the ratio, without settled, overload, mean or flags columns. Otherwise it saves the page's readings (every quantity from the latest ratio and from its mean, the spread of $|Z|$ and the flags, against time). The Spot panel's Start saving / Stop saving drives the lock-in's recording (`lockin` with `history_record`) and follows `lockin.history_recording`."""),
        ("""Thiele–Small parameters and diagnostics, 404 without a valid T/S fit), `/impedance/sets/{name}.json` (a saved set)""",
         """Thiele–Small parameters and diagnostics, 404 without a valid T/S fit), `/impedance/spot.csv` (the spot readings
  from the lock-in's recording, written as read; 404, HEAD included, without frames of demodulator 7),
  `/impedance/sets/{name}.json` (a saved set)"""),
    ])
    edit("limits_review.md", [
        ("""| Scope span, scope points, spectrum FFT | 1 s, 8192, 262144 | `engine_main.cpp`, `main_page.cpp` | 10 s, 131072, 524288 (the user's sizes; plan Section 57) |
""",
         """| Scope span, scope points, spectrum FFT | 1 s, 8192, 262144 | `engine_main.cpp`, `main_page.cpp` | 10 s, 131072, 524288 (the user's sizes; plan Section 57) |
| Impedance spot CSV | the page's last hour | `impedance.js` | the lock-in's recording on disk, any length (`/impedance/spot.csv`; plan Section 57); the strip chart keeps its hour |
"""),
    ])
    rows = [
        ("impedance_spot_disk.py", "Save spot CSV from the lock-in's recording: `lkd_each_frame`, the route `/impedance/spot.csv`, the files accessors, the Spot panel's Start saving / Stop saving."),
        ("files_check_spot.py", "The spot CSV checks in `gateway/checks/files_check.cpp`."),
        ("impedance_page_check_saving.py", "The Spot panel's saving button in `frontend/checks/impedance_page_check.js`."),
        ("notes_spot_disk.py", "Plan Section 57's paragraph on the spot CSV, the contract's sentences, the review's row and these rows."),
    ]
    p = HERE / "scripts_archive" / "README.md"
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n").rstrip("\n") + "\n" + "".join(f"| `limits/{n}` | {d} | Historical |\n" for n, d in rows)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited README.md")


if __name__ == "__main__":
    main()
