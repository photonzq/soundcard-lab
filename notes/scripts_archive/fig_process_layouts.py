"""Figures: four process layouts with a native capture engine, one flow diagram each.

Each diagram follows the samples from the interface to the user, coloured by language (as in fig_software_stacks.py),
and draws a dashed frame around each operating-system process, so that it shows which stages share a process and
therefore share its pauses and its fate if it crashes. A badge states each layout's verdict.

  layout_engine_python_window   native engine (capture, raw ring, streaming DSP, results) + Python window process,
                                optional Python worker on the raw stream, optional web gateway (suggested)
  layout_three_processes        native capture process + Python processing process + Python window process
  layout_engine_web             native engine with its own web server + browser interface
  layout_engine_in_window       native engine as an extension module inside the window's Python process
  layout_two_interfaces         one engine with two interfaces: the PySide6 window and a browser page through a Python
                                gateway, both built on the same client library
  layout_web_only               one engine, one Python service and one web interface, shown in a desktop window or a
                                browser, locally or on the LAN

Writes figures/<name>.png (600 dpi) and .pdf with flow_style.py; the layout check must pass for every figure.
Run:  python fig_process_layouts.py
"""

from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "hw": ("Audio interface", COLORS["neutral"], "#FFFFFF", "-"),
    "os": ("Operating-system audio path or driver", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "native": ("Native code (C, C++ or Rust)", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "python": ("Python", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "js": ("JavaScript in a browser", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Samples, results or commands",) + flow_style.LINES["data"][1:]
flow_style.LINES["optional"] = ("Optional",) + flow_style.LINES["optional"][1:]

GRID = dict(cell_w=1.02, cell_h=0.86, gap_x=0.16, gap_y=0.62, legend_rows=3, legend_ncol=3, top_extra=0.22,
            bottom_extra=0.22)


def front(d):
    d.block("hw", 0, 0, "Audio interface", ["converters,", "USB firmware"], role="hw")
    d.block("drv", 1, 0, "Driver path", ["WASAPI in", "exclusive mode,", "ASIO, or an", "ALSA hw device"], role="os")
    d.link("hw", "drv")


def chain(d, keys):
    for a, b in zip(keys[:-1], keys[1:]):
        d.link(a, b)


def process_frame(d, keys, label, above=True):
    x0, y0, x1, y1 = d.group(keys, "", pad=0.08)
    d.other_texts.pop().remove()          # group() always adds a label; name the frame just outside it instead
    if above:
        d.note(x0 + 0.04, y1 + 0.04, label, va="bottom", color=COLORS["annotation"])
    else:
        d.note(x0 + 0.04, y0 - 0.04, label, va="top", color=COLORS["annotation"])


def engine_python_window():
    d = Diagram(cols=6, rows=2, verdict="Suggested: the native engine never waits for Python; the window, a Python "
                                         "worker and a web gateway are clients that can stop and restart",
                verdict_kind="good", **GRID)
    front(d)
    d.block("cap", 2, 0, "Capture thread", ["positions and", "gap flags,", "high priority"], role="native")
    d.block("ring", 3, 0, "Raw ring buffer", ["seconds, in", "shared memory;", "raw recording"], role="native")
    d.block("dsp", 4, 0, "Streaming DSP", ["MCA shaping,", "histograms, live", "time; lock-in, FFT"],
            role="native")
    d.block("res", 5, 0, "Results and API", ["shared memory,", "local socket"], role="native")
    chain(d, ["drv", "cap", "ring", "dsp", "res"])
    d.block("wrk", 3, 1, "Python worker", ["experiments on", "the raw stream"], role="python")
    d.block("web", 4, 1, "Web gateway", ["serves browsers", "on the LAN"], role="python")
    d.block("win", 5, 1, "Window", ["PySide6 widgets,", "PyQtGraph plots,", "fits and tools"], role="python")
    d.link("ring", "wrk", sa="b", sb="t", kind="optional")
    d.link("res", "web", sa="b", sb="t", fa=0.25, kind="optional", both=True)
    d.link("res", "win", sa="b", sb="t", fa=0.65, both=True)
    process_frame(d, ["cap", "ring", "dsp", "res"], "Engine process: native code, no Python", above=True)
    process_frame(d, ["wrk"], "Optional worker", above=False)
    process_frame(d, ["web"], "Optional gateway", above=False)
    process_frame(d, ["win"], "Window process", above=False)
    return d


def three_processes():
    d = Diagram(cols=6, rows=2, verdict="Good as a first stage: no dead time while the ring buffer outlasts Python's "
                                         "pauses; results arrive with millisecond jitter", verdict_kind="good",
                **GRID)
    front(d)
    d.block("cap", 2, 0, "Capture", ["positions and", "gap flags;", "raw recording"], role="native")
    d.block("ring", 3, 0, "Raw ring buffer", ["seconds, in", "shared memory"], role="native")
    d.block("dsp", 4, 0, "Processing", ["NumPy, SciPy,", "numba; small", "heap, no big GC"], role="python")
    d.block("res", 5, 0, "Results", ["in shared", "memory"], role="python")
    chain(d, ["drv", "cap", "ring", "dsp", "res"])
    d.block("win", 5, 1, "Window", ["PySide6 widgets,", "PyQtGraph plots"], role="python")
    d.link("res", "win", sa="b", sb="t")
    process_frame(d, ["cap"], "Capture process", above=True)
    process_frame(d, ["dsp", "res"], "Processing process", above=True)
    process_frame(d, ["win"], "Window process", above=False)
    return d


def engine_web():
    d = Diagram(cols=6, rows=2, verdict="Limited: no dead time and remote use built in, but the whole interface is a "
                                         "web page in JavaScript with web controls", verdict_kind="limited", **GRID)
    front(d)
    d.block("cap", 2, 0, "Capture thread", ["positions and", "gap flags"], role="native")
    d.block("ring", 3, 0, "Raw ring buffer", ["seconds;", "raw recording"], role="native")
    d.block("dsp", 4, 0, "Streaming DSP", ["MCA, lock-in,", "FFT, histograms"], role="native")
    d.block("srv", 5, 0, "Web server", ["HTTP and", "WebSocket"], role="native")
    chain(d, ["drv", "cap", "ring", "dsp", "srv"])
    d.block("pg2", 4, 1, "Browser", ["on another PC", "on the LAN"], role="js")
    d.block("pg1", 5, 1, "Browser", ["on the same PC"], role="js")
    d.link("srv", "pg2", sa="b", sb="t", fa=0.25, kind="optional", both=True)
    d.link("srv", "pg1", sa="b", sb="t", fa=0.65, both=True)
    process_frame(d, ["cap", "ring", "dsp", "srv"], "Engine process: native code", above=True)
    return d


def engine_in_window():
    d = Diagram(cols=6, rows=1, verdict="Limited: native threads keep the dead time at zero, but a crash or restart "
                                         "of the window stops the measurement", verdict_kind="limited",
                **{**GRID, "legend_rows": 2, "bottom_extra": 0.10})
    front(d)
    d.block("cap", 2, 0, "Capture thread", ["native, inside", "the window's", "process"], role="native")
    d.block("ring", 3, 0, "Ring buffer", ["native"], role="native")
    d.block("dsp", 4, 0, "Streaming DSP", ["native threads,", "outside the", "interpreter lock"], role="native")
    d.block("win", 5, 0, "Window", ["PySide6 widgets,", "PyQtGraph plots"], role="python")
    chain(d, ["drv", "cap", "ring", "dsp", "win"])
    process_frame(d, ["cap", "ring", "dsp", "win"], "One process: the window's Python interpreter with a native "
                                                    "extension module", above=True)
    return d


def two_interfaces():
    d = Diagram(cols=5, rows=2, verdict="Suggested for a second interface: a Python gateway reuses the window's client "
                                         "library; only the page is new", verdict_kind="good", **GRID)
    d.block("eng", 0, 0, "Engine", ["capture,", "streaming DSP,", "recording;", "all state and", "all logic"],
            role="native", rowspan=2)
    d.block("ifc", 1, 0, "Engine interface", ["shared memory", "for arrays;", "local socket for", "commands, state"],
            role="native", rowspan=2)
    d.block("cl1", 2, 0, "Client library", ["and analysis", "package"], role="python")
    d.block("win", 3, 0, "Window", ["PySide6 widgets,", "PyQtGraph plots"], role="python")
    d.block("cl2", 2, 1, "Client library", ["and analysis", "package"], role="python")
    d.block("gw", 3, 1, "Web gateway", ["origin check,", "token; binary", "frames"], role="python")
    d.block("pg", 4, 1, "Browser page", ["plots and", "controls"], role="js")
    d.link("eng", "ifc", both=True)
    d.link("ifc", "cl1", fa=0.78, both=True)
    d.link("ifc", "cl2", fa=0.22, both=True)
    d.link("cl1", "win", both=True)
    d.link("cl2", "gw", both=True)
    d.link("gw", "pg", both=True)
    process_frame(d, ["eng", "ifc"], "Engine process", above=True)
    process_frame(d, ["cl1", "win"], "Window process", above=True)
    process_frame(d, ["cl2", "gw"], "Gateway process", above=False)
    return d


def web_only():
    d = Diagram(cols=4, rows=2, verdict="Good: one interface for local and remote use, Python tools behind it",
                verdict_kind="good", **{**GRID, "gap_x": 0.40})
    d.block("eng", 0, 0, "Engine", ["capture,", "streaming DSP,", "recording;", "all state and", "all logic"],
            role="native", rowspan=2)
    d.block("ifc", 1, 0, "Engine interface", ["shared memory", "for arrays;", "local socket for", "commands, state"],
            role="native", rowspan=2)
    d.block("svc", 2, 0, "Python service", ["client library,", "analysis package,", "web server with", "origin check",
                                            "and token"], role="python", rowspan=2)
    d.block("win", 3, 0, "Page in a", ["desktop window", "(pywebview) or", "a local browser"], role="js")
    d.block("lan", 3, 1, "Browser", ["on another PC", "or a tablet", "on the LAN"], role="js")
    d.link("eng", "ifc", both=True)
    d.link("ifc", "svc", both=True)
    d.link("svc", "win", fa=0.78, both=True)
    d.link("svc", "lan", fa=0.22, kind="optional", both=True)
    process_frame(d, ["eng", "ifc"], "Engine process", above=True)
    process_frame(d, ["svc"], "Service process", above=True)
    return d


FIGURES = {
    "layout_engine_python_window": engine_python_window,
    "layout_three_processes": three_processes,
    "layout_engine_web": engine_web,
    "layout_engine_in_window": engine_in_window,
    "layout_two_interfaces": two_interfaces,
    "layout_web_only": web_only,
}

if __name__ == "__main__":
    total = 0
    for name, build in FIGURES.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", (FIG / name).with_suffix(".png").name, "problems:", len(problems))
    print("total problems:", total)
