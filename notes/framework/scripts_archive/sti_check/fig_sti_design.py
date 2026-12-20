"""Figures 308 to 312 and 314 to 318 of plan Section 106: one flow diagram for each design the STI section weighs.
  framework_sti_level_measured: both levels measured at the listener through one chain (possible).
  framework_sti_level_typed: levels typed per band (possible).
  framework_sti_level_curve: a standard curve at a typed level (possible: an estimate).
  framework_sti_level_file: levels analysed from a recording of the data folder (possible).
  framework_sti_level_from_ir: levels derived from the impulse response (limited).
  framework_sti_filter_room: the room panel's octave filters reused (limited: too shallow).
  framework_sti_filter_steep: steeper time-reversed filters of the STI's own (possible).
  framework_sti_filter_fft: bands cut from the spectrum (limited: ringing).
  framework_sti_page_fra: a panel on the FRA page with a Levels dialog (possible).
  framework_sti_page_guided: a page of its own leading through the steps (possible).
Diagrams with flow_style.py (the layout check must pass); no numbers in the diagrams. The PNGs go to ../../figures/,
the PDFs to ../../research_records/sti_check/local/ (git-ignored).
Run:  python fig_sti_design.py [figure name ...]   (all of them without a name)
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "sti_check" / "local"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "meas": ("Program step", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "store": ("Kept: response, levels", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "user": ("Set by the user", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "hw": ("Microphone, loudspeaker, meter", COLORS["neutral"], "#FFFFFF", "-"),
    "out": ("What the page shows", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Signal, levels or values",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Setting or decision",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, top_extra=0.06)


def level_measured():
    d = Diagram(cols=5, rows=2, verdict="Possible: both levels measured at the listener through one chain; their "
                "ratio needs no calibration", verdict_kind="open", **GRID)
    d.block("gen", 0, 0, "Test noise", ["the standard's", "speech spectrum,", "or silence"], role="meas")
    d.block("ls", 1, 0, "Loudspeaker", ["at the talker's", "place"], role="hw")
    d.block("mic", 2, 0, "Microphone", ["at the listener,", "the response's", "input"], role="hw")
    d.block("oct", 3, 0, "Octave levels", ["energy means", "over the set", "time"], role="meas")
    d.block("lev", 4, 0, "Levels kept", ["speech with", "noise, noise", "alone"], role="store")
    d.block("cal", 2, 1, "Calibration", ["only for masking", "and threshold"], role="store")
    d.block("care", 4, 1, "Noise of interest", ["the user's care:", "steady, at the", "right hours"], role="limit")
    d.link("gen", "ls", sa="r", sb="l")
    d.link("ls", "mic", sa="r", sb="l")
    d.link("mic", "oct", sa="r", sb="l")
    d.link("oct", "lev", sa="r", sb="l")
    d.link("cal", "oct", sa="r", sb="b", kind="control")
    d.link("lev", "care", sa="b", sb="t")
    return d


def level_typed():
    d = Diagram(cols=4, rows=2, verdict="Possible: levels typed per band; absolute numbers, which need the calibration "
                "beside a measured one", verdict_kind="open", legend_ncol=2, **GRID)
    d.block("slm", 0, 0, "Level meter", ["with octave", "filters, or a", "specification"], role="hw")
    d.block("typed", 1, 0, "Typed", ["a level per", "band, speech", "or noise"], role="user")
    d.block("lev", 2, 0, "Levels kept", ["absolute, in", "sound pressure"], role="store")
    d.block("sti", 3, 0, "STI", ["the four steps"], role="meas")
    d.block("mix", 1, 1, "Mixed levels", ["beside a measured", "one: needs the", "calibration"], role="limit")
    d.link("slm", "typed", sa="r", sb="l")
    d.link("typed", "lev", sa="r", sb="l")
    d.link("lev", "sti", sa="r", sb="l")
    d.link("typed", "mix", sa="b", sb="t")
    return d


def level_curve():
    d = Diagram(cols=4, rows=2, verdict="Possible: a standard curve at a typed level; an estimate of a condition, not "
                "the room as measured", verdict_kind="open", legend_ncol=2, **GRID)
    d.block("curve", 0, 0, "Curve chosen", ["the standard's", "speech spectrum,", "or a noise curve"], role="user")
    d.block("level", 1, 0, "Level typed", ["the speech's", "weighted level,", "or the rating"], role="user")
    d.block("lev", 2, 0, "Levels kept", ["one per band"], role="store")
    d.block("sti", 3, 0, "STI", ["the four steps"], role="meas")
    d.block("est", 1, 1, "Not measured", ["the curve's source", "cited; the room", "may differ"], role="limit")
    d.link("curve", "level", sa="r", sb="l")
    d.link("level", "lev", sa="r", sb="l")
    d.link("lev", "sti", sa="r", sb="l")
    d.link("level", "est", sa="b", sb="t")
    return d


def level_file():
    d = Diagram(cols=4, rows=2, verdict="Possible: levels from a recording of the data folder; another time's noise, "
                "at the file's known scale", verdict_kind="open", legend_ncol=2, **GRID)
    d.block("rec", 0, 0, "Recording", ["recorded or", "uploaded to the", "data folder"], role="user")
    d.block("scale", 1, 0, "File's scale", ["a calibrated", "channel, or its", "full scale typed"], role="store")
    d.block("oct", 2, 0, "Octave levels", ["energy means", "over the file", "or a stretch"], role="meas")
    d.block("lev", 3, 0, "Levels kept", ["speech or noise"], role="store")
    d.block("unk", 1, 1, "Unknown scale", ["gives relative", "levels only"], role="limit")
    d.link("rec", "scale", sa="r", sb="l")
    d.link("scale", "oct", sa="r", sb="l")
    d.link("oct", "lev", sa="r", sb="l")
    d.link("scale", "unk", sa="b", sb="t")
    return d


def level_from_ir():
    d = Diagram(cols=4, rows=2, verdict="Limited: levels derived from the impulse response rest on the stimulus's "
                "level and a reference", verdict_kind="limited", legend_ncol=2, **GRID)
    d.block("ir", 0, 0, "Impulse response", ["the FRA page's", "run"], role="store")
    d.block("floor", 1, 0, "Noise floor", ["per band, from", "the Lundeby", "iteration"], role="meas")
    d.block("scale", 2, 0, "Rescaled", ["by the stimulus's", "spectrum and", "level"], role="meas")
    d.block("lev", 3, 0, "Levels kept", ["estimated"], role="store")
    d.block("ass", 2, 1, "Assumed", ["the stimulus at", "the listener, a", "talker reference"], role="limit")
    d.link("ir", "floor", sa="r", sb="l")
    d.link("floor", "scale", sa="r", sb="l")
    d.link("scale", "lev", sa="r", sb="l")
    d.link("scale", "ass", sa="b", sb="t")
    return d


def filter_room():
    d = Diagram(cols=4, rows=2, verdict="Limited: the room panel's octave filters reused; one filtering, but too "
                "shallow for the STI", verdict_kind="limited", legend_ncol=2, **GRID)
    d.block("ir", 0, 0, "Impulse response", ["the run picked"], role="store")
    d.block("filt", 1, 0, "Octave filters", ["the room panel's,", "time-reversed"], role="meas")
    d.block("bands", 2, 0, "Bands", ["filtered once"], role="store")
    d.block("both", 3, 0, "Both panels", ["room parameters", "and the STI"], role="out")
    d.block("leak", 1, 1, "Shallow skirts", ["a neighbour's", "decay leaks in"], role="limit")
    d.link("ir", "filt", sa="r", sb="l")
    d.link("filt", "bands", sa="r", sb="l")
    d.link("bands", "both", sa="r", sb="l")
    d.link("filt", "leak", sa="b", sb="t")
    return d


def filter_steep():
    d = Diagram(cols=4, rows=2, verdict="Possible: steeper filters of the STI's own, run on the reversed response",
                verdict_kind="open", legend_ncol=2, **GRID)
    d.block("ir", 0, 0, "Impulse response", ["the run picked"], role="store")
    d.block("filt", 1, 0, "Steeper filters", ["the STI's own,", "time-reversed"], role="meas")
    d.block("bands", 2, 0, "Bands", ["the neighbour's", "decay held out"], role="store")
    d.block("sti", 3, 0, "STI panel", ["from these", "bands"], role="out")
    d.block("room", 1, 1, "Room parameters", ["their own filters", "as now"], role="out")
    d.link("ir", "filt", sa="r", sb="l")
    d.link("filt", "bands", sa="r", sb="l")
    d.link("bands", "sti", sa="r", sb="l")
    d.link("ir", "room", sa="b", sb="l", fa=0.5)
    return d


def filter_fft():
    d = Diagram(cols=5, rows=2, verdict="Limited: bands cut from the spectrum have no skirts but ring over the whole "
                "response", verdict_kind="limited", **GRID)
    d.block("ir", 0, 0, "Impulse response", ["the run picked"], role="store")
    d.block("fft", 1, 0, "Transform", ["of the whole", "response"], role="meas")
    d.block("cut", 2, 0, "Bins cut", ["outside each", "band, set to", "zero"], role="meas")
    d.block("back", 3, 0, "Back to time", ["each band's", "response"], role="meas")
    d.block("sti", 4, 0, "STI panel", ["from these", "bands"], role="out")
    d.block("ring", 2, 1, "Ringing", ["sharp edges", "spread each band", "over the response"], role="limit")
    d.link("ir", "fft", sa="r", sb="l")
    d.link("fft", "cut", sa="r", sb="l")
    d.link("cut", "back", sa="r", sb="l")
    d.link("back", "sti", sa="r", sb="l")
    d.link("cut", "ring", sa="b", sb="t")
    return d


def page_fra():
    d = Diagram(cols=4, rows=2, verdict="Possible: a panel on the FRA page beside Room acoustics, with a Levels dialog",
                verdict_kind="open", legend_ncol=2, **GRID)
    d.block("run", 0, 0, "FRA run", ["sweep or noise:", "the response"], role="meas")
    d.block("ir", 1, 0, "Impulse kept", ["the run picked"], role="store")
    d.block("sti", 2, 0, "STI computed", ["again when the", "levels change"], role="meas")
    d.block("panel", 3, 0, "STI panel", ["index, bands,", "transfer plot,", "levels used"], role="out")
    d.block("dlg", 2, 1, "Levels dialog", ["sources, measure", "noise, measure", "speech"], role="user")
    d.block("csv", 3, 1, "Save STI", ["as CSV"], role="out")
    d.link("run", "ir", sa="r", sb="l")
    d.link("ir", "sti", sa="r", sb="l")
    d.link("sti", "panel", sa="r", sb="l")
    d.link("dlg", "sti", sa="t", sb="b", kind="control")
    d.link("panel", "csv", sa="b", sb="t")
    return d


def page_guided():
    d = Diagram(cols=5, rows=2, verdict="Possible: a page of its own leading through the steps; guided, but it "
                "repeats the FRA page's controls", verdict_kind="open", **GRID)
    d.block("cal", 0, 0, "Calibration", ["checked first"], role="user")
    d.block("noise", 1, 0, "Noise", ["measured"], role="meas")
    d.block("speech", 2, 0, "Speech level", ["measured"], role="meas")
    d.block("resp", 3, 0, "Response", ["a sweep run", "from the page"], role="meas")
    d.block("res", 4, 0, "Result", ["index, bands,", "levels used"], role="out")
    d.block("dup", 3, 1, "Duplication", ["the FRA page's", "controls again,", "or a trip there"], role="limit")
    d.link("cal", "noise", sa="r", sb="l")
    d.link("noise", "speech", sa="r", sb="l")
    d.link("speech", "resp", sa="r", sb="l")
    d.link("resp", "res", sa="r", sb="l")
    d.link("resp", "dup", sa="b", sb="t")
    return d


FIGURES = {
    "framework_sti_level_measured": level_measured,
    "framework_sti_level_typed": level_typed,
    "framework_sti_level_curve": level_curve,
    "framework_sti_level_file": level_file,
    "framework_sti_level_from_ir": level_from_ir,
    "framework_sti_filter_room": filter_room,
    "framework_sti_filter_steep": filter_steep,
    "framework_sti_filter_fft": filter_fft,
    "framework_sti_page_fra": page_fra,
    "framework_sti_page_guided": page_guided,
}


def main():
    names = sys.argv[1:] or list(FIGURES)
    LOCAL.mkdir(parents=True, exist_ok=True)
    bad = []
    for name in names:
        d = FIGURES[name]()
        try:
            d.save(LOCAL / name)
        except SystemExit as e:
            bad.append(str(e))
            continue
        png = LOCAL / (name + ".png")
        (FIG / (name + ".png")).write_bytes(png.read_bytes())
        png.unlink()
        print("wrote", name)
    if bad:
        sys.exit("; ".join(bad))


if __name__ == "__main__":
    main()
