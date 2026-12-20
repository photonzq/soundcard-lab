"""Figures of the plan's section on announcing the program on the network (framework_plan.md, Section 112).
  framework_discovery_system: the system's own responder on each system, through its interface: the DNS Client's
      DnsServiceRegister on Windows, Avahi over D-Bus on Linux (recommended).
  framework_discovery_own: a responder of the program's own, the same code on both systems, beside the system's
      responder on the same port (limited).
  framework_discovery_ssdp: UPnP's SSDP and a device description, for Windows Explorer's Network folder (limited:
      for people at Windows computers, not for VISA).
  framework_discovery_none: nothing announced; the computer's own name, which the system answers for already
      (limited: no services, so VISA finds nothing).
Diagrams with flow_style.py (the layout check must pass); no numbers in the diagrams.
Run:  python fig_discovery.py
"""
from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "gw": ("Gateway", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "sys": ("Operating system's service", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "client": ("What finds the program", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "-"),
    "limit": ("Where it falls short", COLORS["warm_accent"], "#FFFFFF", "--"),
})
flow_style.LINES["data"] = ("Announcement or answer",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Request from a person",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, legend_ncol=2, top_extra=0.06)


def system():
    d = Diagram(cols=4, rows=1, verdict="Recommended: the system's own responder, through its interface",
                verdict_kind="good", **GRID)
    d.block("gw", 0, 0, "Gateway", ["registers at", "start, withdraws", "at the end"], role="gw")
    d.block("api", 1, 0, "Interface", ["DNS Client on", "Windows, Avahi", "on Linux"], role="sys")
    d.block("resp", 2, 0, "Responder", ["answers for the", "name and the", "services"], role="sys")
    d.block("cl", 3, 0, "Finders", ["VISA tools", "and browsers,", "by name.local"], role="client")
    d.link("gw", "api")
    d.link("api", "resp")
    d.link("resp", "cl")
    return d


def own():
    d = Diagram(cols=4, rows=1, verdict="Limited: a second responder beside the system's on the same port",
                verdict_kind="limited", **GRID)
    d.block("gw", 0, 0, "Gateway", ["a responder", "of its own,", "one code"], role="gw")
    d.block("port", 1, 0, "Shared port", ["beside the", "system's own", "responder"], role="limit")
    d.block("resp", 2, 0, "Two answerers", ["one host,", "two sets of", "records"], role="limit")
    d.block("cl", 3, 0, "Finders", ["VISA tools,", "browsers"], role="client")
    d.link("gw", "port")
    d.link("port", "resp")
    d.link("resp", "cl")
    return d


def ssdp():
    d = Diagram(cols=4, rows=1, verdict="Limited: a device in Explorer's Network folder, which VISA does not read",
                verdict_kind="limited", **GRID)
    d.block("gw", 0, 0, "Gateway", ["notices and", "answers to", "searches"], role="gw")
    d.block("desc", 1, 0, "Description", ["a route with", "the device and", "its page"], role="gw")
    d.block("exp", 2, 0, "Network folder", ["Windows shows", "the device;", "opens its page"], role="client")
    d.block("visa", 3, 0, "VISA tools", ["look for", "other services,", "find none"], role="limit")
    d.link("gw", "desc")
    d.link("desc", "exp")
    return d


def none():
    d = Diagram(cols=4, rows=1, verdict="Limited: the computer's own name works, but no service is listed",
                verdict_kind="limited", **GRID)
    d.block("resp", 0, 0, "Responder", ["answers for", "the computer's", "own name"], role="sys")
    d.block("user", 1, 0, "A person", ["types the", "name and", "the port"], role="client")
    d.block("pages", 2, 0, "Pages", ["open as", "today"], role="gw")
    d.block("visa", 3, 0, "VISA tools", ["find no", "service"], role="limit")
    d.link("resp", "user")
    d.link("user", "pages", kind="control")
    return d


DIAGRAMS = {"framework_discovery_system": system, "framework_discovery_own": own,
            "framework_discovery_ssdp": ssdp, "framework_discovery_none": none}

if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
        for p in problems:
            print("  ", p)
    raise SystemExit(1 if total else 0)
