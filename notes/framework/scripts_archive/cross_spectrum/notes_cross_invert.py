"""Plan Section 85.6 (the user's case 3 of Section 85.5, built) from section85_6.md, inserted after Section 85.5 and before
Section 86; interfaces.md: the spectrum message's `invert`, code 37's iargs[3], the result's flag bit 10, the real
part's note in Section 14.1 and the correlation readout and traces in Section 30.1; scripts_archive/README.md: the rows
of this change's scripts under the cross_spectrum heading. No new equation, table or figure numbers.
Each replacement must find its text exactly once; refuses to run twice. Run from the repository root.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = Path("notes/framework/framework_plan.md")
IFACE = Path("notes/framework/interfaces.md")
README = Path("notes/framework/scripts_archive/README.md")

IFACE_EDITS = [
    ("`pair` ([a, b], two different input channels from 0; a pair of one channel twice is not taken), `action`",
     "`pair` ([a, b], two different input channels from 0; a pair of one channel twice is not taken), `invert` (true: "
     "channel b of the pair taken with the opposite sign, for an input that inverts the signal the two share; "
     "framework_plan.md, Section 85.6), `action`"),
    ("bit 5: the last row is the cross-spectrum of a channel pair, and `channels` counts it; bit 6: the average is held, "
     "and this result stays until it continues |",
     "bit 5: the last row is the cross-spectrum of a channel pair, and `channels` counts it; bit 6: the average is held, "
     "and this result stays until it continues; bit 10, with bit 5: channel $b$ of the pair is taken with the opposite "
     "sign, $G_{ab} = -X_a^{*} X_b$, in the cross row and in the correlations (framework_plan.md, Section 85.6) |"),
    ("| 37 | `SPECTRUM_CROSS` | `iargs[0]` form (0 off, 1 magnitude, 2 real part), `iargs[1]` channel $a$, `iargs[2]` "
     "channel $b$ | none | Adds the cross-spectrum row (or removes it) and starts the average again |",
     "| 37 | `SPECTRUM_CROSS` | `iargs[0]` form (0 off, 1 magnitude, 2 real part), `iargs[1]` channel $a$, `iargs[2]` "
     "channel $b$, `iargs[3]` not 0: channel $b$ taken with the opposite sign (framework_plan.md, Section 85.6) | none | "
     "Adds the cross-spectrum row (or removes it) and starts the average again; with `iargs[3]` the result carries flag "
     "bit 10 |"),
    ("The real part assumes that the common signal\narrives in phase on both channels: a delay $\\tau$ between them "
     "multiplies it by $\\cos(2\\pi f \\tau)$.\n",
     "The real part assumes that the common signal\narrives in phase on both channels: a delay $\\tau$ between them "
     "multiplies it by $\\cos(2\\pi f \\tau)$. An input that inverts the\ncommon signal makes the real part negative; the "
     "spectrum message's `invert` then takes channel $b$ with the opposite sign\n(framework_plan.md, Section 85.6).\n"),
    ("\"peak\", \"a\", \"b\"}` using `meas_correlation_peak` (parabolic three-point interpolation around the maximum "
     "positive lag;\nfields `null` when no positive peak exists). On the Files page,",
     "\"peak\", \"a\", \"b\", \"inverted\"}` using `meas_correlation_peak` (parabolic three-point interpolation around the "
     "value of\nlargest magnitude, the height keeping its sign, so that an inverted input gives the true lag with a "
     "negative height;\nfields `null` only for a row that is zero throughout; `inverted` true while the result carries "
     "flag bit 10;\nframework_plan.md, Section 85.6). On the Files page,"),
    ("`dx = 1 / sample_rate`, column `\"correlation\"`, unit `\"\"`).\n",
     "`dx = 1 / sample_rate`, column `\"correlation\"`, unit `\"\"`). With flag bit 10 both traces carry the key\n"
     "`\"second_input\": \"inverted\"`.\n"),
]

README_ROWS = (
    "| `cross_spectrum/edit_cross_invert.py` | The user's case 3 of plan Section 85.5 in the engine and the gateway: "
    "`welch_set_cross`'s `invert` (channel b with the opposite sign in the average), code 37's `iargs[3]`, the flag "
    "`RESF_CROSS_INVERTED` (bit 10) and its Python mirror, the gateway's `invert` setting, its own spectrum's "
    "`spectrum_set_invert`, the readout's `inverted`, the traces' `second_input`, and `meas_correlation_peak` taking "
    "the value of largest magnitude with its sign (plan Section 85.6). Run from the repository root. | Historical |\n"
    "| `cross_spectrum/edit_cross_invert_checks.py` | The checks of plan Section 85.6: part 5 of "
    "`spectrum_extras_checks`, the inverted cross row in `core_checks`, the negative parabola, the zero row and the "
    "gateway's own spectrum in `main_check`, and `main_gateway.json`'s code 37 commands with `iargs[3]` plus an inverted "
    "case (reference data maintained with the change). Run from the repository root. | Historical |\n"
    "| `cross_spectrum/page_cross_invert.py` | The main page's Invert second tick in the Cross-spectrum box: the tick and "
    "its tip's element (`index.html`), the message, state, summary and correlation line (`app.js`), the Cross-spectrum "
    "tip and the new tip in `frontend_edits/info_tips_texts_main.py`, then written by `info_tips_apply.py --only "
    "cross-help,cross-inv-help`. Run from the repository root. | Historical |\n"
    "| `cross_spectrum/page_check_cross_invert.py` | `page_logic_check.js`: the tick's message and summary, a state from "
    "another page, a negative peak marked inverted. Run from the repository root. | Historical |\n"
    "| `cross_spectrum/section85_6.md` | The text of plan Section 85.6, as inserted. | Plan |\n"
    "| `cross_spectrum/notes_cross_invert.py` | Inserts plan Section 85.6, the interfaces rows of the change and these "
    "rows. Run from the repository root. | Historical |\n"
)


def read(p):
    raw = p.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" if "\r\n" in raw else "\n"


def write(p, t, nl):
    p.write_bytes(t.replace("\n", nl).encode("utf-8"))


def main():
    plan, pnl = read(PLAN)
    if "### 85.6 " in plan:
        raise SystemExit("Section 85.6 is there already: nothing written")
    iface, inl = read(IFACE)
    for old, new in IFACE_EDITS:
        if iface.count(old) != 1:
            raise SystemExit(f"interfaces.md: the text occurs {iface.count(old)} times, expected 1; nothing written:\n{old}")
        iface = iface.replace(old, new)
    at = plan.index("\n## 86. ")
    section = (HERE / "section85_6.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")
    plan = plan[:at].rstrip("\n") + "\n\n" + section + "\n" + plan[at:]
    readme, rnl = read(README)
    anchor = "| `cross_spectrum/notes_cross_gain.py` |"
    i = readme.index(anchor)
    j = readme.index("\n", i) + 1
    readme = readme[:j] + README_ROWS + readme[j:]
    write(IFACE, iface, inl)
    write(PLAN, plan, pnl)
    write(README, readme, rnl)
    print("plan Section 85.6, interfaces rows and README rows written")


if __name__ == "__main__":
    main()
