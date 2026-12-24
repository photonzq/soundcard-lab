"""Figures 433 and 434 of plan Section 148, several copies of the program on one computer.

Figure 433: what a port search alone does. A second launcher finds the first copy's engine through the one directory
mapping (/scm-<uid>-engine), starts only a gateway, and that gateway, on 8766, drives the same engine as the first.
Figure 434: the proposal. Each copy is an instance k with an engine and a directory of its own; instance 1 keeps
today's names, and the gateway's port is searched from 8765.
Both use flow_style.py, whose layout check must pass. The PNGs (600 dpi) go to notes/framework/figures, the PDFs to
the ignored research_records/instances/local/.

Run:  python fig_instances.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402  (flow_style chose the Agg backend)

FW = HERE.parents[1]
FIG = FW / "figures"
LOCAL = FW / "research_records" / "instances" / "local"


def roles():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "asis": ("As it is today", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
        "new": ("New or changed", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
    })
    flow_style.LINES["data"] = ("Starts a program or serves a page",) + flow_style.LINES["data"][1:]
    flow_style.LINES["control"] = ("Finds its engine through a directory",) + flow_style.LINES["control"][1:]


def finish(d, name):
    d.legend()
    problems = d.check()
    for p in problems:
        print("   PROBLEM:", p)
    if problems:
        raise SystemExit(f"{name}: {len(problems)} layout problems")
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    d.fig.savefig(FIG / f"{name}.png", dpi=600)
    d.fig.savefig(LOCAL / f"{name}.pdf")
    plt.close(d.fig)
    print(f"{name}: saved")


def port_only():
    """Figure 433: a port search alone gives a second page for the first copy's engine."""
    roles()
    d = Diagram(cols=4, rows=2, cell_w=1.34, cell_h=0.84, gap_x=0.46, gap_y=0.40, top_extra=0.24,
                bottom_extra=0.24, legend_rows=2, legend_ncol=2,
                verdict="A port search alone: the second page drives the first copy's engine", verdict_kind="bad")
    d.block("l1", 0, 0, "First launcher", ["starts the engine", "and the gateway"], role="asis")
    d.block("g1", 1, 0, "Gateway 1", ["port 8765,", "the first page"], role="asis")
    d.block("l2", 0, 1, "Second launcher", ["an engine runs:", "it starts only", "a gateway"], role="asis")
    d.block("g2", 1, 1, "Gateway 2", ["8765 taken:", "binds 8766,", "the second page"], role="new")
    d.block("dir", 2, 0, "Directory", ["/scm-<uid>-engine", "has one entry:", "one engine for all"],
            role="asis", rowspan=2)
    d.block("e1", 3, 0, "Engine 1", ["the card's streams;", "both pages", "change its settings"],
            role="asis", rowspan=2)
    d.link("l1", "g1")
    d.link("l2", "g2")
    dr = d.blocks["dir"]  # straight arrows: each gateway's middle as a fraction of the tall block's height
    for g in ("g1", "g2"):
        gb = d.blocks[g]
        d.link(g, "dir", fb=(gb.y + gb.h / 2 - dr.y) / dr.h, kind="control")
    d.link("dir", "e1", kind="control")
    top = d.blocks["l1"].y + d.blocks["l1"].h + 0.14
    a, b = d.blocks["l1"].side("t"), d.blocks["e1"].side("t")
    d.link("l1", "e1", sa="t", sb="t", via=[(a[0], top), (b[0], top)])
    low = d.blocks["l2"].y - 0.14
    a, b = d.blocks["l2"].side("b"), d.blocks["dir"].side("b")
    d.link("l2", "dir", sa="b", sb="b", via=[(a[0], low), (b[0], low)], kind="control")
    finish(d, "framework_instances_port_only")


def per_engine():
    """Figure 434: an engine and a directory for each instance; the port searched from 8765."""
    roles()
    d = Diagram(cols=4, rows=2, cell_w=1.34, cell_h=0.84, gap_x=0.46, gap_y=0.40, top_extra=0.24,
                bottom_extra=0.24, legend_rows=2, legend_ncol=2,
                verdict="Open: an engine and a directory for each instance, the port searched from 8765",
                verdict_kind="open")
    d.block("l2", 0, 0, "Second launcher", ["takes instance 2:", "the first with no", "live engine"], role="new")
    d.block("e2", 1, 0, "Engine 2", ["--instance 2,", "directory", "/scm-<uid>-engine-2"], role="new")
    d.block("g2", 2, 0, "Gateway 2", ["--instance 2;", "8765 taken:", "binds 8766"], role="new")
    d.block("p2", 3, 0, "Second page", ["named once the", "launcher finds the", "port it holds"], role="new")
    d.block("l1", 0, 1, "First launcher", ["instance 1,", "as today"], role="asis")
    d.block("e1", 1, 1, "Engine 1", ["directory", "/scm-<uid>-engine,", "as today"], role="asis")
    d.block("g1", 2, 1, "Gateway 1", ["port 8765"], role="asis")
    d.block("p1", 3, 1, "First page", ["port 8765"], role="asis")
    d.link("l2", "e2")
    d.link("g2", "e2", sa="l", sb="r", kind="control")
    d.link("g2", "p2")
    d.link("l1", "e1")
    d.link("g1", "e1", sa="l", sb="r", kind="control")
    d.link("g1", "p1")
    top = d.blocks["l2"].y + d.blocks["l2"].h + 0.14
    a, b = d.blocks["l2"].side("t"), d.blocks["g2"].side("t")
    d.link("l2", "g2", sa="t", sb="t", via=[(a[0], top), (b[0], top)])
    low = d.blocks["l1"].y - 0.14
    a, b = d.blocks["l1"].side("b"), d.blocks["g1"].side("b")
    d.link("l1", "g1", sa="b", sb="b", via=[(a[0], low), (b[0], low)])
    finish(d, "framework_instances_per_engine")


def main():
    port_only()
    per_engine()


if __name__ == "__main__":
    main()
