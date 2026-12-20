"""Plan Sections 106.9 (the test noise) and 106.10 (the STI as built) at the end of Section 106, from
section106_9_10.md; Section 106's opening and Table 250's caption pointed to them; Table 29's row, Section 20's counts
and Figure 17's caption, Section 25's comparison and Table 200's fra row brought up to the build; interfaces.md
Section 13.6 from interfaces_13_6.md and the periodic noise's sub-kind 2 in Sections 2, 12 and 22; the state of the STI
in parity_data.py; this archive's rows. Each replacement must find its text exactly once.
Argument: the repository root.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
NOTES = ROOT / "notes" / "framework"
HERE = NOTES / "scripts_archive" / "sti_check"


def edit(path, pairs):
    s = path.read_text(encoding="utf-8")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{path.name}: {n} matches for {old[:70]!r}")
        s = s.replace(old, new)
    path.write_text(s, encoding="utf-8", newline="\n")


# ---- the plan ----------------------------------------------------------------------------------------------------
plan = NOTES / "framework_plan.md"
text = plan.read_text(encoding="utf-8")
last = ("| Scope | Full STI from the response only; later STIPA, direct, played and recorded | STIPA needs its test signal "
        "and the direct analysis |\n")
if text.count(last) != 1:
    sys.exit("Table 250's last row not found once")
add = (HERE / "section106_9_10.md").read_text(encoding="utf-8")
i = text.index(last) + len(last)
text = text[:i] + add + text[i:]
plan.write_text(text, encoding="utf-8", newline="\n")

edit(plan, [
    ("needs; Table 250 lists the decisions. Nothing is built.",
     "needs; Table 250 lists the decisions. Section 106.9 gives the test noise and Section 106.10 what was built."),
    ("*Table 250. The decisions of the STI, each with its cases and what follows; none is taken.*",
     "*Table 250. The decisions of the STI, each with its cases and what follows; the user's choices are in Table "
     "252.*"),
    ("| Speech intelligibility (STI) | ARTA [M2, §8]; partly REW, Pro only [M6, sti.html] | To build | Impulse responses |",
     "| Speech intelligibility (STI) | ARTA [M2, §8]; partly REW, Pro only [M6, sti.html] | Built | Section 106: the "
     "full STI of IEC 60268-16 from the FRA page's impulse response, with the speech and noise levels measured, typed, "
     "from the standard's speech spectrum or from a recording; STIPA and the direct method to build |"),
    ("frequency against time on the Lock-in page (Section 92.5) and the Meters page's speed in RPM (Section 93.10): built "
     "and\noffered to the user",
     "frequency against time on the Lock-in page (Section 92.5), the Meters page's speed in RPM (Section 93.10) and the\n"
     "speech transmission index on the FRA page (Section 106): built and offered to the user"),
    ("Of the 67 features, 60 are built and offered to the user.",
     "Of the 67 features, 61 are built and offered to the user."),
    ("Schroeder decay curves from any complete impulse response (Section 47); it gates",
     "Schroeder decay curves from any complete impulse response (Section 47), and the speech transmission index from it\n"
     "with the speech and noise levels at the listener (Section 106); it gates"),
    ("The remaining 7 are still to build.", "The remaining 6 are still to build."),
    ("features still to build lead with the decay views of a response (6.5 of 16), speech intelligibility (3.5), and the\n"
     "stepped sine with automatic resolution and clock-drift correction (2.5 each).",
     "features still to build lead with the decay views of a response (6.5 of 16), and the stepped sine with automatic\n"
     "resolution and clock-drift correction (2.5 each); speech intelligibility (3.5) is built (Section 106)."),
    ("offer 31 fully and 17 in part. Of the 60 that the program offers, they offer 45 at least in part. The other 15 are "
     "audio",
     "offer 31 fully and 17 in part. Of the 61 that the program offers, they offer 45 at least in part. The other 16 are "
     "audio"),
    ("the J-test, loudspeaker Thiele–Small parameters, the room-acoustic parameters of ISO 3382 and equaliser design.",
     "the J-test, loudspeaker Thiele–Small parameters, the room-acoustic parameters of ISO 3382, the speech transmission\n"
     "index and equaliser design."),
    ("`trigger_level`, `timeout_s`, `tail_s`, `filtered`; `gate`: `{start_ms, end_ms, taper_ms, at_peak}` | a new `fra` "
     "`settings` message |",
     "`trigger_level`, `timeout_s`, `tail_s`, `filtered`; `gate`: `{start_ms, end_ms, taper_ms, at_peak}`; `sti`: "
     "`{measure_s, speech, noise}`, the STI's levels without the measured ones (Section 106.10) | a new `fra` "
     "`settings` message; `sti` `settings` |"),
])

# ---- interfaces.md -----------------------------------------------------------------------------------------------
inter = NOTES / "interfaces.md"
s13 = (HERE / "interfaces_13_6.md").read_text(encoding="utf-8")
edit(inter, [
    ("\n## 14. Requests from the front end to the engine: averaging and the cross-spectrum\n",
     s13 + "\n## 14. Requests from the front end to the engine: averaging and the cross-spectrum\n"),
    ("| Periodic noise | 8 | 0 white, 1 pink | period ($2^k$ frames, at least 16) |",
     "| Periodic noise | 8 | 0 white, 1 pink, 2 IEC 60268-16's speech spectrum (Section 13.6) | period ($2^k$ frames, "
     "at least 16) |"),
    ("| Periodic noise | White or pink in a band, on the bins of a period of $2^k$ frames,",
     "| Periodic noise | White, pink or IEC 60268-16's speech spectrum (Section 13.6) in a band, on the bins of a period "
     "of $2^k$ frames,"),
    ("periodic noise: 0 white, 1 pink; multitone:", "periodic noise: 0 white, 1 pink, 2 speech of IEC 60268-16; multitone:"),
])

# ---- parity_data.py ----------------------------------------------------------------------------------------------
edit(NOTES / "scripts_archive" / "parity_data.py", [
    ('("Speech intelligibility (STI)",         "N Y N P  N N Y Y N  N N N  N N N N  N", "T"),',
     '("Speech intelligibility (STI)",         "N Y N P  N N Y Y N  N N N  N N N N  N", "B"),'),
    ("frequency against time on the Lock-in page (Section 92.5) and the Meters page's speed in RPM (Section 93.10). A",
     "frequency against time on the Lock-in page (Section 92.5), the Meters page's speed in RPM (Section 93.10) and the\n"
     "speech transmission index on the FRA page (Section 106). A"),
])

# ---- this archive's rows -----------------------------------------------------------------------------------------
rows = """
## The STI built: test noise, gateway, page and presets (`sti_check/`, plan Sections 106.9 and 106.10)

| Script | What it did | Status |
|---|---|---|
| `sti_check/sti_testnoise_numbers.py` | Numbers of plan Section 106.9: each octave's bins, $\\sum 1/k$ and gain of Eq. 438 at 65 536 frames and 48 kHz with the octave's power against Table A.4, the spread of an octave level over 10 s for random and periodic noise (Eq. 439), the 125 Hz octave at 4096 frames, the band holding the seven octaves, the table's memory and a shipped recording's size. No arguments. | Current |
| `sti_check/fig_sti_testnoise.py` | Figures 319 to 323 of plan Section 106.9: a flow diagram for each way of making the test noise (the periodic table built, a fitted filter, the graphic equaliser, a file made at the first start, a shipped recording) with verdict badges and the layout check; the PNGs to `figures/`, the PDFs to the git-ignored `research_records/sti_check/local/`. | Current |
| `sti_check/fig_sti_noise_spread.py` | Figure 324 of plan Section 106.9: the spread of an octave level over 10 s, random noise against the periodic table (Eq. 439). | Current |
| `sti_check/fig_sti_built.py` | Figure 325 of plan Section 106.10: the flow diagram of the STI as built, with the layout check. | Current |
| `sti_check/linux_run_all.sh` | The full run on the Linux test computer for the build: every engine diagnostic and gateway check but `engine_link_check` and `recorder_check` through `opt_triage/nuc_checks.sh`, `sti_check` with A-21's `a21.fb`, and every page check under Node, with a status file. Paths under the home folder's work tree. | Current |
| `sti_check/fra_sti_page.py` | The FRA page's STI panel, its Levels dialog and Save STI in `fra.html`, `fra.css` and `fra.js`. Argument: the repository root. | Historical |
| `sti_check/fra_sti_page_check.py` | The STI panel's and Levels dialog's cases in `frontend/checks/fra_page_check.js`. Argument: the repository root. | Historical |
| `sti_check/wrap_sti.py` | The build's lines over 120 characters wrapped in the gateway's STI files. Argument: the repository root. | Historical |
| `sti_check/wrap_fra_js.py` | The STI part's long lines wrapped in `fra.js`. Argument: the repository root. | Historical |
| `sti_check/preset_sti_edit.py` | The FRA section's `sti` in `gateway/src/preset.cpp`: saved without the measured levels and the file, loaded as one `sti` settings message. Argument: the file's path. | Historical |
| `sti_check/preset_check_sti_edit.py` | The `sti` cases of `gateway/checks/preset_check.cpp`. Argument: the file's path. | Historical |
| `sti_check/section106_9_10.md` | The text of plan Sections 106.9 and 106.10 as inserted. | Historical |
| `sti_check/interfaces_13_6.md` | The text of interfaces.md Section 13.6 as inserted. | Historical |
| `sti_check/insert_section106_9_10.py` | Plan Sections 106.9 and 106.10, the plan's updates for the build (Section 106's opening, Tables 29, 200 and 250, Sections 20 and 25, Figure 17's caption), interfaces.md Section 13.6 and the periodic noise's sub-kind 2, the STI's state in `parity_data.py` and these rows. Argument: the repository root. | Historical |
"""
readme = NOTES / "scripts_archive" / "README.md"
edit(readme, [
    ("\n## A rate difference between two devices treated as a PLL problem (`clock_pll/`, plan Section 44.6)\n",
     rows + "\n## A rate difference between two devices treated as a PLL problem (`clock_pll/`, plan Section 44.6)\n"),
])
print("inserted")
