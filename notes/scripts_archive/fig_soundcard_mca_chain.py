"""Figure: the signal chain of a software MCA on a USB audio interface, with hardware and software kept apart.

Top row, hardware: the detector and its preamplifier, the prefilter board (analog, built by the user), the
interface's analog input stage (analog, fixed by the maker) and the converter chip, whose delta-sigma modulator,
decimation filter and DC-removal high-pass are digital but fixed in silicon. Bottom row, software: the program on
the PC, everything it does to the samples. Each kind of stage has its own colour, and dashed frames name the three
places where filtering happens.

Writes figures/soundcard_mca_chain.png (600 dpi) and .pdf with flow_style.py; the layout check must pass.
Run:  python fig_soundcard_mca_chain.py
"""

from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "figures" / "soundcard_mca_chain"

# Roles for this figure: analog hardware, fixed digital hardware, software.
flow_style.ROLES["analog"] = ("Analog hardware", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-")
flow_style.ROLES["fixed"] = ("Fixed digital hardware in the converter or interface", COLORS["teal_accent"],
                             _tint(COLORS["teal_accent"], 0.86), "-")
flow_style.ROLES["software"] = ("Software on the PC (the program)", COLORS["purple_accent"],
                                _tint(COLORS["purple_accent"], 0.88), "-")
flow_style.LINES["data"] = ("Signal or samples",) + flow_style.LINES["data"][1:]


def build(verdict, verdict_kind):
    d = Diagram(cols=6, rows=2, cell_w=1.02, cell_h=0.92, gap_x=0.16, gap_y=0.95, verdict=verdict,
                verdict_kind=verdict_kind, top_extra=0.30, bottom_extra=0.30, legend_rows=2, legend_ncol=2)
    # hardware row
    d.block("det", 0, 0, "Detector", ["scintillator with", "PMT or SiPM;", "Si-PIN, SDD", "or CdTe"], role="analog")
    d.block("pre", 1, 0, "Preamplifier", ["charge-sensitive;", "decay or reset"], role="analog")
    d.block("pf", 2, 0, "Prefilter board", ["high-pass with", "pole-zero, clamp,", "gain to the range"],
            role="analog")
    d.block("ain", 3, 0, "Interface input", ["AC coupling,", "input amplifier,", "fixed gain"],
            role="analog")
    d.block("adc", 4, 0, "Converter chip", ["modulator, fixed", "decimation filter,", "DC high-pass"],
            role="fixed")
    d.block("usb", 5, 0, "USB audio", ["interface firmware", "and its driver"], role="fixed")
    # software row
    d.block("cap", 0, 1, "Capture", ["WASAPI or ASIO;", "sample count", "and gaps"], role="software")
    d.block("pz", 1, 1, "Pole-zero", ["undoes the", "high-pass tails"], role="software")
    d.block("trap", 2, 1, "Trapezoid", ["rise and flat top;", "fast filter for", "pile-up"], role="software")
    d.block("blr", 3, 1, "Baseline", ["restorer"], role="software")
    d.block("hist", 4, 1, "Height", ["flat-top sample,", "histogram,", "list mode"], role="software")
    d.block("stab", 5, 1, "Gain", ["stabiliser on a", "reference line"], role="software")

    for a, b in (("det", "pre"), ("pre", "pf"), ("pf", "ain"), ("ain", "adc"), ("adc", "usb"),
                 ("cap", "pz"), ("pz", "trap"), ("trap", "blr"), ("blr", "hist"), ("hist", "stab")):
        d.link(a, b)
    usb, cap = d.blocks["usb"], d.blocks["cap"]
    y_mid = (usb.y + cap.y + cap.h) / 2
    d.link("usb", "cap", sa="b", sb="t", via=[(usb.x + usb.w / 2, y_mid), (cap.x + cap.w / 2, y_mid)])

    # dashed frames around the three places, each named just outside its frame
    for keys, label, top in ((["det", "pre", "pf"], "Analog hardware outside the interface", True),
                             (["ain", "adc", "usb"], "Inside the audio interface", True),
                             (["cap", "pz", "trap", "blr", "hist", "stab"], "Software on the PC", False)):
        x0, y0, x1, y1 = d.group(keys, "", pad=0.08)
        d.other_texts.pop().remove()  # group() always adds a label; this frame is named by the note below instead
        if top:
            d.note(x0 + 0.04, y1 + 0.04, label, va="bottom", color=COLORS["annotation"])
        else:
            d.note(x0 + 0.04, y0 - 0.04, label, va="top", color=COLORS["annotation"])
    return d


if __name__ == "__main__":
    diagram = build("Works for scintillators and silicon X-ray detectors up to a few thousand counts/s; germanium needs gain stabilisation", "limited")
    problems = diagram.save(OUT)
    print("saved", OUT.with_suffix(".png"), "problems:", len(problems))
