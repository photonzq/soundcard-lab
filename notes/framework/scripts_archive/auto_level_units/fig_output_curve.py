"""Figure 498 of plan Section 173, framework_output_curve_open_loop: design C, for later, a constant level at the
output's connector from an output curve (a flow diagram with flow_style.py; the layout check must pass; no numbers in
it). The curve from DMM readings, a loopback through an input known otherwise or a CSV, or from the drives of a run
with the automatic level holding the reference input on the output; the gateway turns the run's level and the curve
into a drive per point (Eq. 571); the engine plays each given drive once; the level is then constant at the
connector as far as the curve is right, the device's load and wiring not seen. The PNG to ../../figures/, the PDF to
../../research_records/waterfall_webgl/local/ (ignored). No arguments.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS as FCOL, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "waterfall_webgl" / "local"


def flow():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "cal": ("The calibration in force", FCOL["neutral"], "#FFFFFF", "-"),
        "gateway": ("The gateway", FCOL["primary"], _tint(FCOL["primary"], 0.88), "-"),
        "engine": ("The engine's stepped sine", FCOL["teal_accent"], _tint(FCOL["teal_accent"], 0.86), "-"),
        "device": ("The device and its wiring", FCOL["brown_accent"], _tint(FCOL["brown_accent"], 0.86), "-"),
    })
    flow_style.LINES["data"] = ("A curve, a level or a signal",) + flow_style.LINES["data"][1:]
    flow_style.LINES["optional"] = ("Another way to the curve",) + flow_style.LINES["optional"][1:]
    d = Diagram(cols=4, rows=2,
                verdict="For later: open loop, as good as the curve; it needs an output curve and a drive per point",
                verdict_kind="open", legend_ncol=2, cell_w=1.30, cell_h=0.84, gap_x=0.42, gap_y=0.44,
                legend_rows=3, top_extra=0.06)
    d.block("curve", 0, 0, "An output curve", ["DMM readings, a", "loopback or a CSV"], role="cal")
    d.block("drives", 1, 0, "A drive per point", ["the run's level less", "the output's gain,", "under the ceiling"],
            role="gateway")
    d.block("play", 2, 0, "Each point", ["played once at", "its given drive"], role="engine")
    d.block("out", 3, 0, "The output", ["constant at its", "connector, as the", "curve says"], role="device")
    d.block("learn", 0, 1, "A run holding", ["the reference input", "on the output,", "its drives kept"],
            role="engine")
    d.block("unseen", 3, 1, "Not seen", ["the device's load,", "a cable, an", "amplifier's load"], role="device")
    d.link("curve", "drives", sa="r", sb="l")
    d.link("drives", "play", sa="r", sb="l")
    d.link("play", "out", sa="r", sb="l")
    d.link("learn", "curve", sa="t", sb="b", kind="optional")
    d.link("out", "unseen", sa="b", sb="t")
    return d


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_output_curve_open_loop"
    flow().save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)


if __name__ == "__main__":
    main()
