"""Follow-ups after the sweeper replaced the level sweep:
  - the figure and check scripts that measured with scm_client.levelsweep take the same functions from scm_client.sweeper;
  - interfaces.md Section 21's heading and its checks paragraph name what is left there;
  - interfaces.md Section 26.5 names the meters' harmonics check.
Each old text must occur once in its file; files keep their line ends; a part already applied is skipped.
Run from the repository root:  python sweeper_followups.py
"""
from pathlib import Path

CRLF, LF = "\r\n", "\n"
ARCHIVE = Path("notes/framework/scripts_archive")
IFACE = Path("notes/framework/interfaces.md")

EDITS = {
    ARCHIVE / "fig_level_sweeps.py": [
        ("from scm_client import levelsweep as LS  # noqa: E402", "from scm_client import sweeper as LS  # noqa: E402"),
        ("by the program's own functions: levelsweep.measure_point", "by the program's own functions: sweeper.measure_point"),
        ("spectrum of levelsweep.power_spectrum.", "spectrum of sweeper.power_spectrum."),
    ],
    ARCHIVE / "fig_margins_level.py": [
        ("from scm_client import levelsweep as LS  # noqa: E402", "from scm_client import sweeper as LS  # noqa: E402"),
        ("(frontend/scm_client/levelsweep.py) on a 0.5 s block", "(frontend/scm_client/sweeper.py, then levelsweep.py) on a 0.5 s block"),
    ],
    ARCHIVE / "harmonic_floor_check.py": [
        ("from scm_client import levelsweep as LS  # noqa: E402", "from scm_client import sweeper as LS  # noqa: E402"),
        ("the gateway's lobe sum (levelsweep.measure_point ->", "the gateway's lobe sum (sweeper.measure_point ->"),
    ],
    IFACE: [
        ("## 21. Loop margins, group delay and distortion against level on the FRA page",
         "## 21. Loop margins and group delay on the FRA page"),
        ("`node frontend/checks/fra_math_check.js` (the calculations of Section 21.1), `frontend/checks/level_sweep_check.py`\n"
         "(the sweep through stand-ins for the engine and the input) and `frontend/checks/fra_level_render_check.py` (the page\n"
         "in a headless Edge with the engine and the gateway; plays sound). Their results are in `framework_plan.md`, Table 53.",
         "`node frontend/checks/fra_math_check.js` (the calculations of Section 21.1); its results are in `framework_plan.md`,\n"
         "Table 53. The level sweep's checks are now those of the sweeper (Section 26.5)."),
        ("`frontend/checks/sweeps_page_check.js`: the page's messages and plots.",
         "`frontend/checks/sweeps_page_check.js`: the page's messages and plots. `frontend/checks/meters_harmonics_check.py`:\n"
         "the gateway's code 82 as pages open and close (Section 26.6)."),
    ],
}


def main():
    for path, reps in EDITS.items():
        raw = open(path, encoding="utf-8", newline="").read()
        crlf = CRLF in raw
        t = raw.replace(CRLF, LF)
        for old, new in reps:
            if new in t:
                continue
            n = t.count(old)
            if n != 1:
                raise SystemExit(f"{path}: found {n} times: {old[:60]!r}")
            t = t.replace(old, new)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(t.replace(LF, CRLF) if crlf else t)
        print("done:", path)


if __name__ == "__main__":
    main()
