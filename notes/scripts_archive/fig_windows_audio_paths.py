"""Figure: the six ways a Windows program reaches a sound card, and which of them pass the Windows audio engine.

Draws figures/windows_audio_paths.png (600 dpi) and .pdf with flow_style.py. The layout check in flow_style must pass
before the files are written. The image carries no figure or section numbers; the note's caption gives them.

Run:  python fig_windows_audio_paths.py   (from this folder)
"""

from pathlib import Path

import flow_style
from flow_style import Diagram

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "figures" / "windows_audio_paths"

# Legend wording for this figure: samples travel both ways (playback down, capture up).
flow_style.LINES["data"] = ("Audio samples, both directions",) + flow_style.LINES["data"][1:]
flow_style.LINES["optional"] = ("Path of a universal ASIO driver",) + flow_style.LINES["optional"][1:]


def build():
    d = Diagram(cols=6, rows=5, cell_w=1.02, cell_h=0.62, gap_x=0.16, gap_y=0.34, legend_rows=2, legend_ncol=3)

    d.block("prog", 0, 0, "Measurement program", ["opens an input and an output stream through one of the six "
                                                  "interfaces below"], role="program", colspan=6, h=0.46)

    d.block("mme", 0, 1, "MME", ["waveIn, waveOut"], role="api", h=0.46)
    d.block("ds", 1, 1, "DirectSound", ["capture and play"], role="api", h=0.46)
    d.block("wss", 2, 1, "WASAPI", ["shared mode"], role="api", h=0.46)
    d.block("wex", 3, 1, "WASAPI", ["exclusive mode"], role="api", h=0.46)
    d.block("ks", 4, 1, "WDM-KS", ["kernel streaming"], role="api", h=0.46)
    d.block("asio", 5, 1, "ASIO", ["Steinberg's API"], role="api", h=0.46)

    d.block("eng", 0, 2, "Windows audio engine", ["mixing, sample-rate conversion,", "volume and effects (APOs)"],
            role="engine", colspan=3, h=0.50)
    d.block("asiodll", 5, 2, "ASIO driver", ["DLL from the", "card's maker"], role="vendor", h=0.50)

    d.block("kern", 0, 3, "Windows kernel-mode audio driver",
            ["port-class or AVStream miniport, or the USB Audio Class driver"], role="kernel", colspan=5, h=0.46)
    d.block("vkern", 5, 3, "Maker's kernel", ["driver"], role="vendor", h=0.46)

    d.block("hw", 0, 4, "Sound card", ["ADC and DAC, normally clocked from one oscillator"], role="hw", colspan=6,
            h=0.46)

    prog, kern, hw = d.blocks["prog"], d.blocks["kern"], d.blocks["hw"]

    def frac(outer, inner):
        """Fraction along `outer`'s width at which `inner`'s centre lies."""
        return (inner.x + inner.w / 2 - outer.x) / outer.w

    for k in ("mme", "ds", "wss", "wex", "ks", "asio"):
        d.link("prog", k, sa="b", sb="t", fa=frac(prog, d.blocks[k]), both=True)
    eng = d.blocks["eng"]
    for k in ("mme", "ds", "wss"):
        d.link(k, "eng", sa="b", sb="t", fb=frac(eng, d.blocks[k]), both=True)
    d.link("eng", "kern", sa="b", sb="t", fa=frac(eng, d.blocks["ds"]), fb=frac(kern, d.blocks["ds"]), both=True)
    for k in ("wex", "ks"):
        d.link(k, "kern", sa="b", sb="t", fb=frac(kern, d.blocks[k]), both=True)
    d.link("asio", "asiodll", sa="b", sb="t", both=True)
    d.link("asiodll", "vkern", sa="b", sb="t", both=True)
    d.link("kern", "hw", sa="b", sb="t", fa=frac(kern, d.blocks["ds"]), fb=frac(hw, d.blocks["ds"]), both=True)
    d.link("vkern", "hw", sa="b", sb="t", fb=frac(hw, d.blocks["vkern"]), both=True)
    # A universal ASIO driver (ASIO4ALL, FlexASIO) hands the data to the ordinary Windows driver instead.
    asiodll = d.blocks["asiodll"]
    x_join = kern.x + kern.w - 0.18
    d.link("asiodll", "kern", sa="l", sb="t", fa=0.5, fb=(x_join - kern.x) / kern.w, kind="optional",
           via=[(x_join, asiodll.y + asiodll.h / 2)])
    return d


if __name__ == "__main__":
    diagram = build()
    problems = diagram.save(OUT)
    print("saved", OUT.with_suffix(".png"), "problems:", len(problems))
