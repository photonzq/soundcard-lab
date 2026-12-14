"""Inserts plan Section 71.4 (section71_4.md beside this script, the chance runs of exact zeros on an idle input for
16-bit and 24-bit converters) in place of the 16-bit paragraph at the end of Section 71.3, points Section 71's opening
and 71.1 at it, updates Table 137's caption and column, adds the open decision to Table 17 and reference [A16], updates
interfaces.md Section 33's opening sentence, applies the same changes to the inserted copies section71.md and
section33_interfaces.md, and adds this change's rows to the archive's README. Each anchor must occur exactly once; the
files' line endings are kept. Argument: the repository root.

    python notes_chance_runs.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
HERE = Path(__file__).resolve().parent
NOTES = ROOT / "notes" / "framework"


def edit(path, pairs):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"{path.name}: anchor found {n} times: {old[:70]!r}")
        t = t.replace(old, new)
    path.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(f"{path.name}: {len(pairs)} edits")


OPENING = """silence into its capture), it arrives as exact zeros. A live analog input of 24 bits never gives exact zeros, since its
noise fills every sample, so a run of them in a channel that carried signal is a cheap, general sign of such a fault on
any interface, with no pilot signal and no particular routing. The engine now looks for these runs on every input
channel and reports them; it flags them only, and leaves the samples and the measurement as they are. The slip test of
Section 70 counts slips over openings made for that purpose; this check watches every measurement."""
OPENING_NEW = """silence into its capture), it arrives as exact zeros. A live analog input of 24 bits almost never gives exact zeros,
since its noise fills every sample (Section 71.4), so a run of them in a channel that carried signal is a cheap, general
sign of such a fault on any interface, with no pilot signal and no particular routing. The engine now looks for these
runs on every input channel and reports them; it flags them only, and leaves the samples and the measurement as they
are. The slip test of Section 70 counts slips over openings made for that purpose; this check watches every
measurement."""

S711 = """choice among the cases of Table 137; its last column is the one case in which the rule can fire without a fault, an idle
16-bit input, worked out in Section 71.3."""
S711_NEW = """choice among the cases of Table 137; its last column is the case in which the rule can fire without a fault, an idle
input whose noise is small against the converter's step, as on a 16-bit converter, worked out in Section 71.4."""

CAPTION = "The last column is Eq. (257) with the run's length in place of 11.*"
CAPTION_NEW = ("The last column is Eq. (257) with $L$ the shortest run reported, for analog noise of one and of two steps\n"
               "ahead of the rounding (Section 71.4).*")
COLUMN = "| Chance runs on an idle 16-bit input at 48 kHz, noise of 1 and of 2 steps |"
COLUMN_NEW = "| Chance runs on an idle 16-bit input at 48 kHz, analog noise of 1 and of 2 steps |"

PARA_START = "An idle input of a 16-bit capture is the other limit: there the rule can raise a suspicion without a fault."
PARA_END = """16-bit captures out of the check is the user's choice; the rule is built as chosen, for every format.
"""
POINTER = """An idle input whose noise is small against the converter's step is the other limit: there the rule can raise a
suspicion without a fault. Section 71.4 works out how often, for 16-bit and 24-bit converters, and leaves the choice for
16 bits open until a 16-bit interface is at hand.
"""

T17_ANCHOR = ("| The pass-through from the input to an output | Decided in Table 60 (Section 30.5) and built (Section 30.7) "
              "| Done |\n")
T17_ROW = ("| Runs of exact zeros on a 16-bit converter (Section 71.4) | Leave the rule as it is; ask for a run of 48 zeros "
           "or more when the step is $2^{-15}$; leave such converters out of the check, found by the stream's format or "
           "by the step read off the samples; or a level condition, which the user left out for every converter | Before "
           "the check is used with a 16-bit interface; none is at hand yet |\n")

A15 = """- [A15] G. D'Antona, A. Ferrero, Digital Signal Processing for Measurement Systems: Theory and Applications, Springer,
  2006. doi:10.1007/0-387-28666-7 (cited by [D8] for its flat top, p. 70; not read).
"""
A16 = A15 + """- [A16] Z. Šidák, "Rectangular confidence regions for the means of multivariate normal distributions", Journal of the
  American Statistical Association 62 (318), 626–633 (1967): Theorem 1, Eq. (1), pp. 626–627, and Corollary 1,
  Eq. (4), p. 628, for a zero-mean normal vector with any correlation matrix. doi:10.1080/01621459.1967.10482935. Read
  from the copy at https://www.math.utoronto.ca/mccann/assignments/477/Sidak67.pdf
"""

IF_OLD = """channel, is reported as a suspicion: a live input of 24 bits or floating point never gives exact zeros, so such a run
points to data replaced by silence between the converter and the program (framework_plan.md, Sections 69 and 71; an
idle 16-bit input can give them by chance, plan Section 71.3)."""
IF_NEW = """channel, is reported as a suspicion: a live input whose converter has 24 bits almost never gives exact zeros, so such a
run points to data replaced by silence between the converter and the program (framework_plan.md, Sections 69 and 71;
an idle input whose noise is small against the converter's step, as on a 16-bit converter, can give them by chance,
plan Section 71.4)."""

ROW_ANCHOR = ("| `../research_records/e2x2_link/zero_runs/live_openings.txt` | The live test of plan Table 138: five openings "
              "of the engine with the check on the E2x2 at 192 kHz, its events 25 against the probe's runs of exact zeros, "
              "the streams' counters and the five analyses, as printed on the console (the probe's report files were not "
              "kept). | Plan Section 71.3 |\n")
ROWS = ROW_ANCHOR + """| `e2x2_rate/fig_chance_runs.py` | Table 139 and Figure 172 of plan Section 71.4: how often an idle input gives a run of exact zeros by chance, for 16-bit and 24-bit converters, from its noise level; prints the table's rows and the numbers the text quotes. No argument. | `framework_chance_runs`; the rows of Table 139 |
| `e2x2_rate/notes_chance_runs.py` | Inserts plan Section 71.4 from the file beside it in place of the 16-bit paragraph of 71.3, its pointers in Sections 71 and 71.1, Table 137's caption and column, the row of Table 17, reference [A16] and `interfaces.md` Section 33's opening sentence, the same in the inserted copies, and these rows. | Historical |
| `e2x2_rate/section71_4.md` | The text of plan Section 71.4, as inserted. | Plan |
"""


def paragraph_pair(text):
    """The whole 16-bit paragraph of 71.3, from its first sentence to its last line, as an anchor."""
    t = text.replace("\r\n", "\n")
    a = t.index(PARA_START)
    b = t.index(PARA_END, a) + len(PARA_END)
    return t[a:b]


def main():
    section = (HERE / "section71_4.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n"
    plan = NOTES / "framework_plan.md"
    old_para = paragraph_pair(plan.read_bytes().decode("utf-8"))
    edit(plan, [
        (OPENING, OPENING_NEW), (S711, S711_NEW), (CAPTION, CAPTION_NEW), (COLUMN, COLUMN_NEW),
        (old_para, POINTER + "\n" + section),
        (T17_ANCHOR, T17_ANCHOR + T17_ROW), (A15, A16),
    ])
    copy71 = HERE / "section71.md"
    old_copy = paragraph_pair(copy71.read_bytes().decode("utf-8"))
    edit(copy71, [(OPENING, OPENING_NEW), (S711, S711_NEW), (CAPTION, CAPTION_NEW), (COLUMN, COLUMN_NEW),
                  (old_copy, POINTER)])
    edit(NOTES / "interfaces.md", [(IF_OLD, IF_NEW)])
    edit(HERE / "section33_interfaces.md", [(IF_OLD, IF_NEW)])
    edit(NOTES / "scripts_archive" / "README.md", [(ROW_ANCHOR, ROWS)])


if __name__ == "__main__":
    main()
