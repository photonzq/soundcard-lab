"""Figures of the plan's section on a time channel (framework_plan.md, Section 44).
  framework_time_clock: a sample's UTC through the computer's clock, as built (Section 41.7): the converter, the
      driver's packet time, the packet clock, the anchors, the computer's clock kept by NTP from a GPS server (limited:
      the converter's delay and the driver's time stay unknown).
  framework_time_pps: the time channel, planned: a GPS receiver's PPS on a spare input beside the signal, through the
      same converter and clock; its edges fitted in the recording, named by the computer's clock (chosen).
  framework_time_wordclock: the card's sample clock locked to a GPS-disciplined word clock (limited: needs an
      interface with a word-clock input, and still a PPS or a time code for the epoch): the GPS reference's frequency,
      a master clock that makes the sample rate from it, and the interface's PLL that locks the card's own oscillator
      to that word clock (Section 44.4).
Diagrams with flow_style.py (the layout check must pass); no numbers in the diagrams.
Run:  python fig_time_channel.py
"""
from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "dev": ("Sound card and driver", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "pc": ("Computer and program", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "ref": ("Time reference", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Samples and times",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Reference",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, legend_ncol=3, top_extra=0.06)


def clock():
    d = Diagram(cols=5, rows=2, verdict="Limited: the converter's delay and the driver's time stay unknown",
                verdict_kind="limited", **GRID)
    d.block("adc", 0, 0, "Converter", ["signal to", "samples, with", "its own delay"], role="dev")
    d.block("drv", 1, 0, "Driver", ["packets, each", "with a time on", "the packet clock"], role="dev")
    d.block("rec", 2, 0, "Recorder", ["first frame's", "packet time,", "anchors"], role="pc")
    d.block("side", 3, 0, "Sidecar", ["sample time", "in UTC"], role="pc")
    d.block("clk", 2, 1, "Computer clock", ["kept to UTC", "by NTP"], role="pc")
    d.block("gps", 4, 1, "GPS server", ["on the network,", "or public servers"], role="ref")
    d.link("adc", "drv")
    d.link("drv", "rec")
    d.link("rec", "side")
    d.link("clk", "rec", sa="t", sb="b", kind="control")
    d.link("gps", "clk", sa="l", sb="r", kind="control")
    return d


def pps():
    d = Diagram(cols=5, rows=2, verdict="Planned: the reference in the audio; the converter's delay cancels",
                verdict_kind="good", **GRID)
    d.block("gps", 0, 1, "GPS receiver", ["a pulse each", "second"], role="ref")
    d.block("att", 1, 1, "Attenuator", ["to the input's", "level"], role="ref")
    d.block("sig", 1, 0, "Signal", ["on one input"], role="dev")
    d.block("adc", 2, 0, "Converter", ["both inputs,", "one clock,", "one delay"], role="dev")
    d.block("fit", 3, 0, "Edge fit", ["each pulse's", "edge, finer", "than a sample"], role="pc")
    d.block("side", 4, 0, "Sidecar", ["edges with", "their UTC", "seconds"], role="pc")
    d.block("clk", 3, 1, "Computer clock", ["names each", "second"], role="pc")
    d.link("gps", "att", kind="control")
    d.link("att", "adc", sa="r", sb="b", kind="control")
    d.link("sig", "adc")
    d.link("adc", "fit")
    d.link("fit", "side")
    d.link("clk", "fit", sa="t", sb="b", kind="control")
    return d


def wordclock():
    d = Diagram(cols=5, rows=2, verdict="Limited: needs a word-clock input, and a pulse or time code for the epoch",
                verdict_kind="limited", **GRID)
    d.block("gps", 0, 1, "GPS reference", ["disciplined", "oscillator's", "frequency"], role="ref")
    d.block("wc", 1, 1, "Master clock", ["the sample", "rate made", "from it"], role="ref")
    d.block("pll", 2, 1, "Interface PLL", ["locks the", "card's own", "oscillator"], role="dev")
    d.block("sig", 1, 0, "Signal", ["on the inputs"], role="dev")
    d.block("adc", 2, 0, "Converter", ["samples at", "the reference's", "rate"], role="dev")
    d.block("rec", 3, 0, "Recorder", ["rate exact,", "start still", "unknown"], role="pc")
    d.block("side", 4, 0, "Sidecar", ["sample time,", "epoch from", "elsewhere"], role="pc")
    d.link("gps", "wc", kind="control")
    d.link("wc", "pll", kind="control")
    d.link("pll", "adc", sa="t", sb="b", kind="control")
    d.link("sig", "adc")
    d.link("adc", "rec")
    d.link("rec", "side")
    return d


DIAGRAMS = {"framework_time_clock": clock, "framework_time_pps": pps, "framework_time_wordclock": wordclock}

if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
        for p in problems:
            print("  ", p)
    raise SystemExit(1 if total else 0)
