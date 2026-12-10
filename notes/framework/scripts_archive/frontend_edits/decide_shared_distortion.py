"""Recorded the user's decisions on the shared distortion measurement in framework_plan.md Section 35 (Tables 69 and 70)
on the sweeper branch. Each old text must occur once; the plan keeps its line ends."""
from pathlib import Path

PLAN = Path(__file__).resolve().parents[2] / "framework_plan.md"
CRLF, LF = "\r\n", "\n"

REPS = [
    ("| Harmonics of the stepped sine | `fra_stepped_point`'s loop over harmonics 2 to 5 (`engine/src/fra.cpp`); rows 6 to 9 of the response result (THD and harmonics 2 to 4) | The loop becomes the engine's shared harmonic demodulator, harmonics 2 to 10; the response run reports the response only |",
     "| Harmonics of the stepped sine | `fra_stepped_point`'s loop over harmonics 2 to 5 (`engine/src/fra.cpp`); rows 6 to 9 of the response result (THD and harmonics 2 to 4) | The loop becomes the engine's shared harmonic demodulator, harmonics 2 to 10; the response run keeps rows 6 to 9, now from it |"),
    ("| Distortion against frequency | A plot on the frequency-response page; CSV columns `thd_dbc` and `hd2_dbc` to `hd4_dbc` | A sweep of frequency on the sweep page |",
     "| Distortion against frequency | A plot on the frequency-response page; CSV columns `thd_dbc` and `hd2_dbc` to `hd4_dbc` | Kept on the frequency-response page, from the shared demodulator; also a sweep of frequency, with THD+N, on the sweep page |"),
    ("| The response result's layout | 10 rows (`kFraRows`, `engine/src/results_layout.h`) | 6 rows and a new layout version, or rows 6 to 9 left empty |",
     "| The response result's layout | 10 rows (`kFraRows`, `engine/src/results_layout.h`) | Unchanged |"),
    ("Table 70 lists the decisions with their cases; none is decided yet.",
     "Table 70 lists the decisions with their cases. The user decided the split by method; that the response result keeps its harmonic rows, which the shared demodulator fills almost for free; a sweeper that steps the level, the frequency or both as a grid, which can in principle also work as a stepped-sine response measurement; a window that the user selects, whole periods by default; and the main page's harmonics from the demodulator later, not in the first build."),
    ("(Figure 86), proposed | Each quantity in one place;",
     "(Figure 86), decided | Each quantity in one place;"),
    ("| The response result's harmonic rows | Removed, with a new layout version | A clean result; every reader of the layout changes once |\n| | Kept and left empty | No layout change; four unused rows |",
     "| The response result's harmonic rows | Kept and filled by the shared demodulator, decided | No change to the response result; the stepped sine's distortion comes almost for free |\n| | Removed, with a new layout version | A smaller result; every reader of the layout changes once |\n| | Kept and left empty | No layout change; four unused rows |"),
    ("| How harmonics are read | Coherently where the frequency is known, as lobes otherwise | The lower floor of Eq. (113) in both sweeps; the main page's free-running reading unchanged |",
     "| How harmonics are read | Coherently where the frequency is known, as lobes otherwise, decided | The lower floor of Eq. (113) in both sweeps; the main page's free-running reading unchanged |\n| The demodulator's window | Selectable, a mean over whole periods by default, decided | 1 bin of noise (Eq. 113); Hann (1.5 bins) for any block length |\n| | Hann only | As the stepped sine has used |\n| The main page's harmonics | From the demodulator while the generator's tone plays, later (decided) | The 10 dB lower floor on the main page too |\n| | Lobes, as now | Unchanged |"),
    ("| The sweep page's steps | Level, frequency, or both as a grid, in one runner | One runner for every distortion sweep; a grid's time is the product of the two counts |",
     "| The sweep page's steps | Level, frequency, or both as a grid, in one runner, decided | One runner for every distortion sweep, which can in principle also measure as the stepped sine does; a grid's time is the product of the two counts |"),
]


def main():
    raw = open(PLAN, encoding="utf-8", newline="").read()
    crlf = CRLF in raw
    t = raw.replace(CRLF, LF)
    for a, b in REPS:
        n = t.count(a)
        if n != 1:
            raise SystemExit(f"found {n} times: {a[:70]!r}")
        t = t.replace(a, b)
    with open(PLAN, "w", encoding="utf-8", newline="") as f:
        f.write(t.replace(LF, CRLF) if crlf else t)
    print("Section 35: decisions recorded")


if __name__ == "__main__":
    main()
