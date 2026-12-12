"""Figures of the plan's section on a package to redistribute (framework_plan.md, Section 38): the three ways of
starting and stopping the packaged program.
  framework_package_launcher: a small launcher program starts the engine and the gateway in its own console, opens
      the page and stops both together; the two programs stay separate processes (chosen).
  framework_package_scripts: scripts only (start.cmd calling start.ps1, a shell script on Linux) (limited).
  framework_package_gateway: the gateway starts the engine as its own child process (rejected).
Diagrams with flow_style.py (the layout check must pass); no numbers in the images.
Run:  python fig_package.py
"""
from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "user": ("Console or terminal", COLORS["neutral"], "#FFFFFF", "-"),
    "new": ("New in the package", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
    "native": ("Engine and gateway", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "script": ("Script", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.88), "-"),
    "ui": ("Pages in a browser", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Messages and results",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Start and stop",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, legend_ncol=3, top_extra=0.06)


def launcher():
    d = Diagram(cols=4, rows=2, verdict="Chosen: a small launcher; the two programs stay apart and stop together",
                verdict_kind="good", **GRID)
    d.block("con", 0, 0, "Console", ["all messages;", "Ctrl+C, closing"], role="user")
    d.block("lau", 1, 0, "Launcher", ["starts both,", "opens the page,", "stops both"], role="new")
    d.block("eng", 2, 0, "Engine", ["its own", "process"], role="native")
    d.block("gw", 2, 1, "Gateway", ["its own", "process"], role="native")
    d.block("page", 3, 1, "Pages", ["default", "browser"], role="ui")
    d.link("con", "lau", kind="control")
    d.link("lau", "eng", kind="control")
    d.link("lau", "gw", sa="b", sb="l", kind="control")
    d.link("eng", "gw", sa="b", sb="t")
    d.link("gw", "page")
    return d


def scripts():
    d = Diagram(cols=4, rows=1, verdict="Limited: scripts only; a system's policy may refuse to run them",
                verdict_kind="limited", **GRID)
    d.block("con", 0, 0, "Console", ["a window", "of its own"], role="user")
    d.block("scr", 1, 0, "Start script", ["command file", "or shell script"], role="script")
    d.block("eng", 2, 0, "Engine and", ["gateway,", "started by", "the script"], role="native")
    d.block("page", 3, 0, "Pages", ["default", "browser"], role="ui")
    d.link("con", "scr", kind="control")
    d.link("scr", "eng", kind="control")
    d.link("eng", "page")
    return d


def gateway_starts():
    d = Diagram(cols=3, rows=2, verdict="Rejected: the gateway would own the engine that its design keeps apart",
                verdict_kind="bad", **dict(GRID, legend_ncol=2, legend_rows=3))
    d.block("con", 0, 0, "Console", ["one", "program"], role="user")
    d.block("gw", 1, 0, "Gateway", ["starts and", "stops the", "engine"], role="new")
    d.block("page", 2, 0, "Pages", ["default", "browser"], role="ui")
    d.block("eng", 1, 1, "Engine", ["the gateway's", "child process"], role="native")
    d.link("con", "gw", kind="control")
    d.link("gw", "page")
    d.link("gw", "eng", sa="b", sb="t", kind="control")
    return d


DIAGRAMS = {"framework_package_launcher": launcher, "framework_package_scripts": scripts,
            "framework_package_gateway": gateway_starts}

if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
    print("total layout problems:", total)
