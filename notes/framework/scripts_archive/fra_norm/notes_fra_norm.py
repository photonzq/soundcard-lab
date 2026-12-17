"""Notes for the FRA history's 1k Norm switch: inserts plan Section 88 from section88.md at the end of
framework_plan.md (after Section 87), writes the switch and the result's norm_db and norm_deg into interfaces.md
(Sections 8 and 30.6), and adds this folder's rows to scripts_archive/README.md under a heading of their own. Each old
text must occur exactly once; the files keep their CRLF line ends. Refuses to run twice.

Run:  python notes_fra_norm.py REPOSITORY_ROOT
"""
import sys
from pathlib import Path

IFACE_EDITS = [
    ("`reference`, `normalized`, `filtered`, `rows` (the rows of Section 13",
     "`reference`, `normalized` (with `norm_db` and `norm_deg` when true: the value at 1 kHz that H1 was divided by, "
     "after the filter's and the calibration's corrections, so that H1's gain plus `norm_db` and its phase plus "
     "`norm_deg` are the corrected H1 as measured; framework_plan.md, Section 88), `filtered`, `rows` (the rows of "
     "Section 13"),
    ("Which entries are shown, the order they were picked in,\nthe reference, their colours, the deleted keys and the next "
     "id are kept in `localStorage` under `scm-ui:/fra:history`.",
     "Which entries are shown, the order they were picked in,\nthe reference, their colours, the deleted keys, the next "
     "id and the 1k Norm switches that differ from how each measurement was measured (`norm`, by id) are kept in "
     "`localStorage` under `scm-ui:/fra:history`."),
    ("`#fra-hist-ref` (Ref) marks it as the\nreference, or unmarks it;",
     "`#fra-hist-ref` (Ref) marks it as the\nreference, or unmarks it; `#fra-hist-norm` (1k Norm) switches it between "
     "normalized at 1 kHz and as measured (below), pressed while it is shown normalized;"),
    ("\n**What is drawn.** The magnitude, phase and group-delay plots",
     "\n**The 1k Norm switch** (framework_plan.md, Section 88). Each measurement is shown as its switch says "
     "(`shownResult` in `web/fra.js`): as measured while the switch agrees with how the run was measured; normalized "
     "afterwards, H1 (and H2 with a reference input) divided by its own value at 1 kHz, the run's 1 kHz point or the "
     "value between the nearest points either side, linear in dB and in degrees against $\\log f$ (`responseAt` in "
     "`web/fra_math.js`, plan Eq. 327); or, for a run normalized when measured, H1 with the result's `norm_db` and "
     "`norm_deg` added back. A run whose points do not lie on both sides of 1 kHz, or one normalized when measured whose "
     "result lacks `norm_db`, is refused: `#fra-history-note` says why in the caution colour, \"#4 covers 2 kHz to 20 kHz, "
     "not 1 kHz: not normalized\" or \"#4 was measured normalized, its 1 kHz value not kept\" (the user's choice), while that "
     "measurement is picked last and until the next action in the list, and the measurement stays as it was. The list's "
     "1k Norm mark follows the switch, and the row's and the button's titles say how the measurement is normalized: at "
     "its 1 kHz point, interpolated between which two points, or when measured. Everything that reads a measurement reads "
     "it as shown: the plots and their readouts, the units (a normalized gain stays relative), the result line (\"normalized "
     "at 1 kHz (interpolated)\"), Relative to Ref, the loop plots and margins, the limit lines' verdict, Save and Save norm. "
     "Save's CSV names its columns as shown and, when the switch differs from how the run was measured, adds a comment line "
     "after the time lines: \"# normalized at 1 kHz, interpolated between 909 Hz and 1.1 kHz by the 1k Norm switch\" or "
     "\"# as measured: the run's normalization at 1 kHz undone by the 1k Norm switch\".\n\n"
     "**What is drawn.** The magnitude, phase and group-delay plots"),
    ("`localStorage`, 1k Norm, Delete and a result sent again staying deleted,",
     "`localStorage`, 1k Norm, the 1k Norm switch (on by interpolation, refused for a run without 1 kHz, off with "
     "`norm_db` and `norm_deg`, refused without them, the CSV's comment line), Delete and a result sent again staying "
     "deleted,"),
]

ROWS = """
## Normalization at 1 kHz switched per measurement in the FRA history (`fra_norm/`, plan Section 88)

| Script | What it did | Status |
|---|---|---|
| `fra_norm/fra_norm_gateway_build.cmd` | Builds the compiled gateway's checks of the repository given as the first argument in a build folder of its own (`%LOCALAPPDATA%\\soundcard-engine-build\\fra-norm-gateway`), so that the shared builds are left alone. | Historical |
| `fra_norm/fra_norm_examples.py` | The value at 1 kHz interpolated between the default grid's points either side (885.9 Hz and 1128.8 Hz), and the true one, for four responses: plan Table 210 and the references of `fra_math_check.js`, section 9, by NumPy's complex arithmetic. | Plan |
| `fra_norm/fig_fra_norm.py` | Figure 230: the first-order low-pass and the resonance of Q = 5 near 1 kHz, the two points, the line between them and the true and interpolated values; the PNG to `figures/`, the PDF to the git-ignored `research_records/fra_norm/local/`. | Plan |
| `fra_norm/fra_norm_tip.py` | The FRA page's Measurements tip for the 1k Norm switch, in `frontend_edits/info_tips_texts_fra.py`, written into `fra.html` with `info_tips_apply.py --only fra-history-help`. | Historical |
| `fra_norm/section88.md` | The text of plan Section 88, as inserted. | Plan |
| `fra_norm/notes_fra_norm.py` | Inserts plan Section 88, writes the switch and `norm_db` and `norm_deg` into interfaces.md (Sections 8 and 30.6) and adds these rows. Argument: the repository root. | Historical |
"""


def edit(path, edits):
    text = path.read_bytes().decode("utf-8").replace("\r\n", "\n")
    for old, new in edits:
        n = text.count(old)
        if n != 1:
            raise SystemExit(f"{path.name}: {n} matches for {old[:70]!r}")
        text = text.replace(old, new)
    path.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
    print("edited", path.name)


def main():
    root = Path(sys.argv[1])
    fw = root / "notes" / "framework"
    plan = fw / "framework_plan.md"
    section = (Path(__file__).resolve().parent / "section88.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    text = plan.read_bytes().decode("utf-8").replace("\r\n", "\n")
    if "\n## 88. " in text:
        raise SystemExit("the plan already has a Section 88")
    start = text.index("\n## 87. ")
    if "\n## " in text[start + 1:]:
        raise SystemExit("Section 87 is not the plan's last section")
    text = text.rstrip("\n") + "\n\n" + section.strip("\n") + "\n"
    plan.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
    print("Section 88 inserted")
    edit(fw / "interfaces.md", IFACE_EDITS)
    readme = fw / "scripts_archive" / "README.md"
    r = readme.read_bytes().decode("utf-8")
    if "`fra_norm/section88.md`" in r:
        raise SystemExit("the README already has the rows")
    readme.write_bytes((r.rstrip("\r\n") + "\r\n" + ROWS.replace("\n", "\r\n")).encode("utf-8"))
    print("README rows added")


if __name__ == "__main__":
    main()
