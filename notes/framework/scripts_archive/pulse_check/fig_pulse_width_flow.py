"""Figure 384 of plan Section 126.8, framework_pulse_width_flow: the pulse width as built, a flow diagram with
flow_style.py (the layout check must pass; no numbers in the diagram). The width and its unit go from either page's
dialog to the gateway, which keeps them with the source and turns them into the square's duty at every change, the
frequency's included; the engine refuses a duty outside 0 to 1 and plays the band-limited pulse. The PNG to
../../figures/, the PDF to ../../research_records/pulse_check/local/. No arguments.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS as FCOL, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "pulse_check" / "local"


def flow():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "user": ("Set by the user", FCOL["brown_accent"], _tint(FCOL["brown_accent"], 0.86), "-"),
        "page": ("Page", FCOL["purple_accent"], _tint(FCOL["purple_accent"], 0.88), "-"),
        "eng": ("Gateway or engine step", FCOL["cool_accent"], _tint(FCOL["cool_accent"], 0.86), "-"),
        "out": ("Output", FCOL["teal_accent"], _tint(FCOL["teal_accent"], 0.86), "-"),
    })
    flow_style.LINES["data"] = ("Width, duty or samples",) + flow_style.LINES["data"][1:]
    flow_style.LINES["control"] = ("Setting or change",) + flow_style.LINES["control"][1:]
    d = Diagram(cols=5, rows=2, verdict="Built: a square set by its pulse width keeps the width when the frequency "
                "changes", verdict_kind="good", legend_ncol=2, cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46,
                legend_rows=3, top_extra=0.06)
    d.block("width", 0, 0, "Pulse width", ["in samples", "or microseconds"], role="user")
    d.block("dlg", 1, 0, "Source dialog", ["shows the duty,", "refuses a width", "past the period"], role="page")
    d.block("gw", 2, 0, "Gateway", ["keeps the width,", "sets the duty", "at each change"], role="eng")
    d.block("eng", 3, 0, "Engine", ["refuses a duty", "outside 0 to 1"], role="eng")
    d.block("out", 4, 0, "Output", ["band-limited", "pulse"], role="out")
    d.block("freq", 2, 1, "Frequency", ["dialog, knob,", "preset or script"], role="user")
    d.link("width", "dlg", sa="r", sb="l")
    d.link("dlg", "gw", sa="r", sb="l")
    d.link("gw", "eng", sa="r", sb="l")
    d.link("eng", "out", sa="r", sb="l")
    d.link("freq", "gw", sa="t", sb="b", kind="control")
    return d


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_pulse_width_flow"
    flow().save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)


if __name__ == "__main__":
    main()
