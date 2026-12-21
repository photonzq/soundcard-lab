# Plan Section 123 as built: Table 307 gains the two signals the user added (DIN at 70 Hz, CCIF at 13 kHz; their bins
# from preset_numbers.py), Figure 377's text counts ten signals, Figure 378's caption says the design is built, Table
# 309 gains the case the user chose, and Subsection 123.7 (section123_built.md) goes after Table 309, before Section
# 124. Run from the repository root.
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
p = pathlib.Path("notes/framework/framework_plan.md")
s = p.read_text(encoding="utf-8")

din = ("| DIN | 250, 8000 | 4:1 | −1.94, −13.98 | 4.69 | 249.76, 8000.24 | DIN 45403, which also allows 70 Hz with 7 kHz "
       "(Metzler, pp. 36–38) |\n")
ccif = ("| CCIF | 19 000, 20 000 | 1:1 | −6.02, −6.02 | 6.02 | 18 999.76, 20 000.24 | The CCIF (ITU-R) twin tone; 13 and "
        "14 kHz for systems limited to 15 kHz (Metzler, pp. 38–40) |\n")
table309_old = (
    "*Table 309. The decisions of the standard signals, each with its cases and what follows.*\n"
    "\n"
    "| Decision | Cases | What follows |\n"
    "|---|---|---|\n"
    "| The level field | The sum's peak; the sum's rms; the strongest tone's peak | No clipping at 0 dBFS and the Sweeps "
    "page's meaning; REW's numbers; today's meaning |\n"
    "| A custom signal's levels | One level for all; 1:1 or 4:1 for two tones; a level per tone | Today's behaviour; "
    "REW's custom pair; any ratio |\n"
    "| CCIF at 13 and 14 kHz | Offered beside 19 and 20 kHz; not offered | For systems limited to 15 kHz; REW offers "
    "only one CCIF |\n"
    "| TDFD | Left out until its tones are found; added when IEC 60268-3 is read | Nothing generated or computed for it "
    "meanwhile |\n")
table309_new = (
    "*Table 309. The decisions of the standard signals, each with its cases, what follows, and the case the user chose.*\n"
    "\n"
    "| Decision | Cases | What follows | Chosen |\n"
    "|---|---|---|---|\n"
    "| The level field | The sum's peak; the sum's rms; the strongest tone's peak | No clipping at 0 dBFS and the Sweeps "
    "page's meaning; REW's numbers; today's meaning | The sum's peak |\n"
    "| A custom signal's levels | One level for all; 1:1 or 4:1 for two tones; a level per tone | Today's behaviour; "
    "REW's custom pair; any ratio | A level per tone |\n"
    "| CCIF at 13 and 14 kHz | Offered beside 19 and 20 kHz; not offered | For systems limited to 15 kHz; REW offers "
    "only one CCIF | Offered, with DIN's 70 Hz and 7 kHz besides |\n"
    "| TDFD | Left out until its tones are found; added when IEC 60268-3 is read | Nothing generated or computed for it "
    "meanwhile | Not decided: left out |\n")
edits = [
    (din, din + "| DIN, 70 Hz | 70, 7000 | 4:1 | −1.94, −13.98 | 4.69 | 70.31, 6999.76 | DIN 45403's other lower tone "
     "(Metzler, pp. 36–38); added at the user's choice |\n"),
    (ccif, ccif + "| CCIF, 13 kHz | 13 000, 14 000 | 1:1 | −6.02, −6.02 | 6.02 | 12 999.76, 14 000.24 | The CCIF twin "
     "tone for systems limited to 15 kHz (Metzler, pp. 38–40); added at the user's choice |\n"),
    ("pairs (`sweep_twin_tones` in `gateway/src/sweep_calc.cpp`). Figure 377 shows the eight signals.",
     "pairs (`sweep_twin_tones` in `gateway/src/sweep_calc.cpp`). Figure 377 shows the ten signals."),
    ("*Figure 377. The eight signals of Table 307: each tone at its frequency,",
     "*Figure 377. The ten signals of Table 307: each tone at its frequency,"),
    ("*Figure 378. The design: the Signal list fills the multitone's tones and their levels, the gateway hands each tone its\n"
     "own level to the engine's periodic table, and the main page measures the result.*",
     "*Figure 378. The design as built (Section 123.7): the Signal list fills the multitone's tones and their levels, the\n"
     "level being the peak of the tones' sum, the gateway hands each tone its own level to the engine's periodic table,\n"
     "and the main page measures the result.*"),
    (table309_old, table309_new + "\n" + (HERE / "section123_built.md").read_text(encoding="utf-8")),
]
for old, new in edits:
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"expected one match, found {n}: {old[:70]!r}")
    s = s.replace(old, new)
p.write_text(s, encoding="utf-8", newline="")
i = s.index("### 123.7")
print("plan written; 123.7 at line", s[:i].count("\n") + 1, "; next heading:", s[s.index("\n## 124", i):][:60].strip())
