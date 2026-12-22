"""Figures 419 to 421 of plan Section 143: three ways the engine's stepped sine (the FRA page's and the Impedance
page's runs) could set each point's level automatically, as flow diagrams (flow_style.py, its layout check passing; no
numbers in them; PNG to ../../figures/ at 600 dpi, PDF to ../../research_records/hp_autolevel/local/):

  419  framework_auto_level_point  one step at a time, measured before the next is posted, as HP's analysers
                                   do (suggested)
  420  framework_auto_level_passes  the whole grid at the start level, then passes of the points outside the band
                                   at corrected levels (limited)
  421  framework_auto_level_ahead   steps back to back, each level predicted from an older point, retries queued
                                   after (limited)

Run:  python fig_auto_level_designs.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # flow_style.py, in the archive's top folder
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIGURES = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "hp_autolevel" / "local"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "page": ("FRA or Impedance page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "cmd": ("Engine, command thread", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "io": ("Output, device, input", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "worker": ("Engine, worker", COLORS["primary"], _tint(COLORS["primary"], 0.86), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Signal or numbers",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Decision or request",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=3, legend_ncol=2, top_extra=0.06)


def point_design():
    d = Diagram(cols=5, rows=2, verdict="Suggested: one step at a time, each measured before the next is posted, as "
                "HP's analysers do", verdict_kind="good", **GRID)
    d.block("page", 0, 0, "Start", ["the level rule's", "settings, from", "the gear"], role="page")
    d.block("post", 1, 0, "One step", ["posted at the", "level chosen,", "ramped in, out"], role="cmd")
    d.block("io", 2, 0, "The step plays", ["through the", "device to", "the inputs"], role="io")
    d.block("meas", 3, 0, "Measured", ["its window at", "its frequency,", "both inputs"], role="worker")
    d.block("rule", 3, 1, "Level rule", ["in the band, at", "the ceiling or", "turned: accept"], role="worker")
    d.block("res", 4, 0, "Result", ["each point's", "response and", "level used"], role="page")
    d.link("page", "post", sa="r", sb="l", kind="control", label="start")
    d.link("post", "io", sa="r", sb="l")
    d.link("io", "meas", sa="r", sb="l")
    d.link("meas", "rule", sa="b", sb="t")
    d.link("rule", "post", sa="l", sb="b", kind="control", label="again, or the next point")
    d.link("rule", "res", sa="r", sb="b", label="accepted")
    return d


def passes_design():
    d = Diagram(cols=5, rows=2, verdict="Limited: the first pass plays every point at the start level, the stress "
                "the automatic level is meant to avoid", verdict_kind="limited", **GRID)
    d.block("page", 0, 0, "Start", ["the level rule's", "settings, from", "the gear"], role="page")
    d.block("first", 1, 0, "First pass", ["every point at", "the start level,", "one schedule"], role="limit")
    d.block("meas", 2, 0, "Measured", ["each point's", "response at", "that level"], role="worker")
    d.block("lev", 3, 1, "Levels", ["from each point's", "gain, for the", "target"], role="worker")
    d.block("pass", 1, 1, "Next pass", ["the points out", "of the band, at", "their levels"], role="cmd")
    d.block("res", 4, 0, "Result", ["each point's", "response and", "level used"], role="page")
    d.link("page", "first", sa="r", sb="l", kind="control", label="start")
    d.link("first", "meas", sa="r", sb="l")
    d.link("meas", "lev", sa="r", sb="t")
    d.link("lev", "pass", sa="l", sb="r", kind="control", label="out of band")
    d.link("pass", "meas", sa="t", sb="b")
    d.link("lev", "res", sa="r", sb="b", label="all in band")
    return d


def ahead_design():
    d = Diagram(cols=5, rows=2, verdict="Limited: no wait between steps, but each level comes from an older point, "
                "and the retries come out of order", verdict_kind="limited", **GRID)
    d.block("page", 0, 0, "Start", ["the level rule's", "settings, from", "the gear"], role="page")
    d.block("post", 1, 0, "Steps", ["back to back,", "each level from", "an older point"], role="limit")
    d.block("io", 2, 0, "Steps play", ["through the", "device to", "the inputs"], role="io")
    d.block("meas", 3, 0, "Measured", ["each window", "as it arrives,", "both inputs"], role="worker")
    d.block("retry", 2, 1, "Retries", ["the points out", "of the band,", "queued after"], role="limit")
    d.block("res", 4, 0, "Result", ["each point's", "response and", "level used"], role="page")
    d.link("page", "post", sa="r", sb="l", kind="control", label="start")
    d.link("post", "io", sa="r", sb="l")
    d.link("io", "meas", sa="r", sb="l")
    d.link("meas", "retry", sa="b", sb="r", kind="control", label="out of band")
    d.link("retry", "post", sa="l", sb="b", kind="control", label="appended")
    d.link("meas", "res", sa="r", sb="l")
    return d


DIAGRAMS = {"framework_auto_level_point": point_design, "framework_auto_level_passes": passes_design,
            "framework_auto_level_ahead": ahead_design}


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    for name, make in DIAGRAMS.items():
        d = make()
        d.check()
        d.save(FIGURES / name)
        pdf = (FIGURES / name).with_suffix(".pdf")
        if pdf.exists():
            pdf.replace(LOCAL / pdf.name)
        print(f"written {name}.png")


if __name__ == "__main__":
    main()
