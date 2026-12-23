"""Plan Section 144.4: the user's choices for the FRA page's Nyquist pop-up (the button beside the Loop plot list, the
Range list's first choice fitted to the curves, a mark at each decade "and also allow use colormap to label the freq",
the fit of the measurement picked last), the colour-by-frequency option with Figure 424, and the cases still open; the
archive README's rows. Each edit of a shared file is a function of its text, which commit_fra_nyquist_choices.py
applies to the committed versions; the working files get the same edits right before the commit.

Run:  python notes_fra_nyquist_choices.py --preview OUT.md   (the subsection alone, for the checks)
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pz_fit"))
from notes_pzfit_auto import wrap  # noqa: E402

HEAD = "### 144.4 The user's choices, and the curves coloured by frequency"

S_A = (
    "The user chose the button beside the Loop plot list (case 1a), the view fitted to the curves as the Range list's "
    "first choice (2a), a mark at each decade (3a), \"and also allow use colormap to label the freq\", and the fit of "
    "the measurement picked last (4a). The readout (case 5) and saving (case 6) are still open."
)

S_B = (
    "Colouring by frequency would be a switch in the pop-up. Each curve is drawn in short segments, each in the colour "
    "of its frequency on a logarithmic scale through a colour map; the scale stands beside the plot in hertz, and the "
    "marks of each decade are drawn over it (Figure 424). The pages already hold six colour maps for the spectrogram "
    "and the X-Y window (`frontend/web/colormaps.js`: viridis, magma, inferno, cividis, plasma and turbo), so it needs "
    "no new data. The scale would span the frequencies of the curves drawn. Figure 424 shows what it adds: the flat "
    "band from 100 Hz to 10 kHz, where the marks crowd, reads as one colour, and the measurement's sparse points above "
    "20 kHz as another."
)

FIG = (
    "![Figure 424](figures/framework_fra_nyquist_colour.png)\n\n"
    + wrap("*Figure 424. The E2x2's loop of Figure 423 coloured by frequency, as the pop-up's switch would draw it: "
           "each segment in the colour of its frequency on a logarithmic scale through viridis, the scale beside the "
           "plot, and the marks at each decade over it.*")
)

S_C = "Two cases follow from it, beside the readout and saving:"

ITEMS = [
    "**Which curves take the colours.** (a) Only the measurement picked last, the others keeping their colours of "
    "the history; (b) every curve shown, the measurements then told apart by their dash and marker alone, which reads "
    "poorly beyond two.",
    "**Which colour map.** (a) The one picked for the spectrogram; (b) one fixed map, viridis; (c) a list of the six "
    "in the pop-up, viridis first.",
]

S_D = (
    "Recommendation: 7a, so that the history's colours keep telling the measurements apart; 8c, viridis first, "
    "since it is uniform in lightness and reads for colour-blind eyes, which turbo does not."
)


def subsection():
    items = "\n".join(wrap(f"{n}. {t}", "", "   ") for n, t in enumerate(ITEMS, 7))
    return "\n\n".join([HEAD, wrap(S_A), wrap(S_B), FIG, wrap(S_C), items, wrap(S_D)])


def edit_plan(text):
    assert "\n### 144.4" not in text, "Subsection 144.4 is already in the plan"
    start = text.index("\n### 144.3 The cases for the user\n")
    nxt = text.find("\n## 145.", start)
    block = "\n" + subsection() + "\n"
    if nxt < 0:
        return text.rstrip("\n") + "\n" + block
    return text[:nxt].rstrip("\n") + "\n" + block + text[nxt:]


FIG_ROW_OLD = ("draws it and as the pop-up would, with the fit's response and a mark at each decade. | "
               "`../figures/framework_fra_nyquist_*.png`;")
FIG_ROW_NEW = ("draws it and as the pop-up would, with the fit's response and a mark at each decade; Figure 424, the "
               "same measurement coloured by frequency through viridis (Section 144.4). | "
               "`../figures/framework_fra_nyquist_*.png`;")

ROWS = [
    "| `fra_nyquist/notes_fra_nyquist_choices.py` | Plan Section 144.4: the user's choices, the curves coloured by "
    "frequency and the cases still open, and these rows; each edit a function of the text. | Historical |",
    "| `fra_nyquist/commit_fra_nyquist_choices.py` | The commit of Section 144.4, Figure 424 and these scripts through "
    "a temporary index: the plan and this README as main's versions with these edits alone. | Historical |",
]


def edit_readme(text):
    assert "fra_nyquist/notes_fra_nyquist_choices.py" not in text
    assert text.count(FIG_ROW_OLD) == 1
    text = text.replace(FIG_ROW_OLD, FIG_ROW_NEW)
    anchor = "| `fra_nyquist/commit_fra_nyquist.py` |"
    i = text.index(anchor)
    j = text.index("\n", i)
    return text[:j + 1] + "\n".join(ROWS) + "\n" + text[j + 1:]


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--preview":
        Path(sys.argv[2]).write_text(subsection() + "\n", encoding="utf-8", newline="\n")
        print("preview written")
    else:
        print(__doc__)
