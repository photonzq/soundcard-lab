"""Figures of the plan's section on remote control (framework_plan.md, Section 50).
  framework_remote_layer: one remote layer in the gateway, under a REST front end on the HTTP server and an SCPI front
      end on a TCP socket: the program as one page, commands as page messages, completion and fresh results
      (chosen).
  framework_remote_pages: the pages' WebSocket protocol published as it is (limited: works today, but tied to the pages
      and pushed, not asked).
  framework_remote_engine: programs on the engine's command ring (rejected: the measurements live in the gateway).
  framework_remote_hislip: HiSLIP and discovery for VISA tools on the same remote layer (later, limited).
  framework_remote_vxi11: VXI-11 (rejected: remote procedure calls through a port mapper).
Diagrams with flow_style.py (the layout check must pass); no numbers in the diagrams.
Run:  python fig_remote_control.py
"""
from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "client": ("Program that controls", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "-"),
    "gw": ("Gateway", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "eng": ("Engine", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Commands and results",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Pages",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, legend_ncol=3, top_extra=0.06)


def layer():
    d = Diagram(cols=5, rows=2, verdict="Chosen: one remote layer, a REST and an SCPI front end", verdict_kind="good",
                **GRID)
    d.block("rest", 0, 0, "REST client", ["any language,", "over HTTP"], role="client")
    d.block("scpi", 0, 1, "SCPI client", ["VISA, a socket,", "line by line"], role="client")
    d.block("fe", 1, 0, "Front ends", ["the HTTP routes,", "a TCP listener"], role="gw")
    d.block("rl", 2, 0, "Remote layer", ["the program as", "one page; waits", "for completion"], role="gw")
    d.block("parts", 3, 0, "Gateway parts", ["the same", "handlers as for", "the pages"], role="gw")
    d.block("eng", 4, 0, "Engine", ["commands,", "results with", "their indices"], role="eng")
    d.block("pages", 3, 1, "Pages", ["see the same", "state, and that", "a program rules"], role="gw")
    d.link("rest", "fe")
    d.link("scpi", "fe", sa="r", sb="b")
    d.link("fe", "rl")
    d.link("rl", "parts")
    d.link("parts", "eng")
    d.link("pages", "parts", sa="t", sb="b", kind="control")
    return d


def pages():
    d = Diagram(cols=5, rows=1, verdict="Limited: works today, but tied to the pages, and pushed rather than asked",
                verdict_kind="limited", **GRID)
    d.block("cl", 0, 0, "Program", ["a WebSocket", "client, as the", "checks are"], role="client")
    d.block("ws", 1, 0, "Page protocol", ["page messages", "out, the state", "and traces in"], role="gw")
    d.block("parts", 2, 0, "Gateway parts", ["the handlers"], role="gw")
    d.block("eng", 3, 0, "Engine", ["commands"], role="eng")
    d.block("wait", 4, 0, "Completion", ["read from the", "state stream by", "the program"], role="client")
    d.link("cl", "ws")
    d.link("ws", "parts")
    d.link("parts", "eng")
    d.link("eng", "wait")
    return d


def engine():
    d = Diagram(cols=4, rows=1, verdict="Rejected: the measurements and their analysis live in the gateway",
                verdict_kind="bad", **GRID)
    d.block("cl", 0, 0, "Program", ["the check", "library on the", "shared memory"], role="client")
    d.block("ring", 1, 0, "Command ring", ["the engine's", "codes and", "arguments"], role="eng")
    d.block("eng", 2, 0, "Engine", ["raw results"], role="eng")
    d.block("miss", 3, 0, "Missing", ["the analysis,", "the settings,", "the pages' view"], role="gw")
    d.link("cl", "ring")
    d.link("ring", "eng")
    d.link("eng", "miss")
    return d


def hislip():
    d = Diagram(cols=5, rows=1, verdict="Later: HiSLIP and discovery on the same layer, for VISA users",
                verdict_kind="limited", **GRID)
    d.block("visa", 0, 0, "VISA client", ["finds the", "program on the", "network"], role="client")
    d.block("disc", 1, 0, "Discovery", ["the program", "announces itself"], role="gw")
    d.block("hs", 2, 0, "HiSLIP server", ["two channels:", "commands, and", "clear and locks"], role="gw")
    d.block("rl", 3, 0, "Remote layer", ["the same as", "for SCPI"], role="gw")
    d.block("eng", 4, 0, "Engine", ["commands"], role="eng")
    d.link("visa", "disc")
    d.link("disc", "hs")
    d.link("hs", "rl")
    d.link("rl", "eng")
    return d


def vxi11():
    d = Diagram(cols=4, rows=1, verdict="Rejected: remote procedure calls through a system port mapper",
                verdict_kind="bad", **GRID)
    d.block("visa", 0, 0, "VISA client", ["asks the", "port mapper"], role="client")
    d.block("pm", 1, 0, "Port mapper", ["a system", "service, not", "the program's"], role="gw")
    d.block("rpc", 2, 0, "RPC server", ["the program's", "procedures"], role="gw")
    d.block("rl", 3, 0, "Remote layer", ["the same as", "for SCPI"], role="gw")
    d.link("visa", "pm")
    d.link("pm", "rpc")
    d.link("rpc", "rl")
    return d


DIAGRAMS = {"framework_remote_layer": layer, "framework_remote_pages": pages, "framework_remote_engine": engine,
            "framework_remote_hislip": hislip, "framework_remote_vxi11": vxi11}

if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
        for p in problems:
            print("  ", p)
    raise SystemExit(1 if total else 0)
