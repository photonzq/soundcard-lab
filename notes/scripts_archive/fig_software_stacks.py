"""Figures: five software stacks for a home-built measurement program, one flow diagram each.

Each diagram follows the samples from the audio interface to the user and colours every block by the language or
layer it is written in, so that the five can be compared at a glance: where the samples could be changed (dashed
red frame), where the gap information is read (the capture block), which language does the analysis and which draws
the window. A badge states each stack's verdict.

  stack_python_native   Python program with a small native capture module, all in one process
  stack_cpp_qt          Everything in C++ with Qt Widgets
  stack_csharp_dotnet   Everything in C# on .NET with NAudio and Windows Forms
  stack_web_interface   Capture and analysis on the PC, the interface as a web page (local or on the LAN)
  stack_pure_browser    Everything inside a browser page

Writes figures/<name>.png (600 dpi) and .pdf with flow_style.py; the layout check must pass for every figure.
Run:  python fig_software_stacks.py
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
    "engine": ("Stage that can change the samples", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88),
               "--"),
    "native": ("Native code (C or C++)", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "python": ("Python", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "csharp": ("C# on .NET", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "js": ("JavaScript in a browser", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Samples, results or commands",) + flow_style.LINES["data"][1:]
flow_style.LINES["optional"] = ("Optional",) + flow_style.LINES["optional"][1:]

GRID = dict(cell_w=1.02, cell_h=0.86, gap_x=0.16, gap_y=0.42, legend_rows=3, legend_ncol=3)


def interface_and_driver(d, driver_lines=("WASAPI in", "exclusive mode,", "ASIO, or an", "ALSA hw device")):
    d.block("hw", 0, 0, "Audio interface", ["converters,", "USB firmware"], role="hw")
    d.block("drv", 1, 0, "Driver path", list(driver_lines), role="os")
    d.link("hw", "drv")


def chain(d, keys):
    for a, b in zip(keys[:-1], keys[1:]):
        d.link(a, b)


def down(d, a, b, **kw):
    d.link(a, b, sa="b", sb="t", **kw)


def python_native():
    d = Diagram(cols=6, rows=2, verdict="Limited: no dead time with a long ring buffer, but the analysis shares one "
                                         "process with the window's drawing and garbage collection",
                verdict_kind="limited", **GRID)
    interface_and_driver(d)
    d.block("cap", 2, 0, "Capture thread", ["counts samples,", "reads positions", "and gap flags"], role="native")
    d.block("ring", 3, 0, "Ring buffer", ["seconds of audio;", "rides out pauses", "of the program"],
            role="native")
    d.block("dsp", 4, 0, "Analysis engine", ["NumPy, SciPy;", "numba where a", "loop is needed"], role="python")
    d.block("win", 5, 0, "Desktop window", ["PySide6 widgets,", "PyQtGraph plots"], role="python")
    chain(d, ["drv", "cap", "ring", "dsp", "win"])
    d.block("scr", 3, 1, "Scripts", ["notebooks,", "test sequences"], role="python")
    d.block("api", 4, 1, "Local API", ["REST and", "WebSocket"], role="python")
    d.block("web", 5, 1, "Browser on", ["the LAN: view", "and control"], role="js")
    down(d, "dsp", "api", kind="optional", both=True)
    d.link("scr", "api", kind="optional", both=True)
    d.link("api", "web", kind="optional", both=True)
    return d


def cpp_qt():
    d = Diagram(cols=6, rows=1, verdict="Limited: fastest and one language, but every change to the analysis is "
                                         "compiled C++ with a thinner numerical toolset", verdict_kind="limited",
                **{**GRID, "legend_rows": 2})
    interface_and_driver(d)
    d.block("cap", 2, 0, "Capture thread", ["counts samples,", "reads positions", "and gap flags"], role="native")
    d.block("ring", 3, 0, "Ring buffer", ["lock-free,", "between threads"], role="native")
    d.block("dsp", 4, 0, "Analysis", ["FFT library,", "own filters", "and shaping"], role="native")
    d.block("win", 5, 0, "Qt window", ["Qt Widgets,", "plot widget"], role="native")
    chain(d, ["drv", "cap", "ring", "dsp", "win"])
    return d


def csharp_dotnet():
    d = Diagram(cols=6, rows=2, verdict="Limited: good on Windows with NAudio, but on Linux the window must move to "
                                         "another toolkit that draws its own controls", verdict_kind="limited",
                **GRID)
    interface_and_driver(d, ("WASAPI in", "exclusive mode", "or ASIO"))
    d.block("cap", 2, 0, "NAudio capture", ["packet flags", "and positions"], role="csharp")
    d.block("buf", 3, 0, "Buffer", ["between threads"], role="csharp")
    d.block("dsp", 4, 0, "Analysis", ["Math.NET,", "FftSharp,", "own filters"], role="csharp")
    d.block("win", 5, 0, "Windows Forms", ["window with", "ScottPlot plots"], role="csharp")
    chain(d, ["drv", "cap", "buf", "dsp", "win"])
    d.block("lxa", 2, 1, "On Linux", ["NAudio's", "ALSA package"], role="csharp")
    d.block("lxu", 5, 1, "On Linux", ["another toolkit", "that draws its", "own controls"], role="csharp")
    down(d, "cap", "lxa", kind="optional")
    down(d, "win", "lxu", kind="optional")
    return d


def web_interface():
    d = Diagram(cols=6, rows=2, verdict="Limited: remote use comes free, but the interface is a web page in a second "
                                         "language, fed through the network", verdict_kind="limited", **GRID)
    interface_and_driver(d)
    d.block("cap", 2, 0, "Capture", ["native module:", "positions and", "gap flags"], role="native")
    d.block("dsp", 3, 0, "Analysis engine", ["NumPy, SciPy"], role="python")
    d.block("srv", 4, 0, "Web server", ["HTTP and", "WebSocket"], role="python")
    d.block("page", 5, 0, "Browser page", ["plots and", "controls"], role="js")
    chain(d, ["drv", "cap", "dsp", "srv", "page"])
    d.block("page2", 5, 1, "Browser page", ["on another PC", "on the LAN"], role="js")
    d.link("srv", "page2", sa="b", sb="l", kind="optional")
    return d


def pure_browser():
    d = Diagram(cols=6, rows=1, verdict="Rejected for measurement: shared-mode, resampled capture with no exclusive "
                                         "mode, no ASIO and no gap positions", verdict_kind="bad",
                **{**GRID, "legend_rows": 2})
    d.block("hw", 0, 0, "Audio interface", ["converters,", "USB firmware"], role="hw")
    d.block("eng", 1, 0, "Audio engine", ["shared mode:", "mixing, rate", "conversion,", "effects"], role="engine")
    d.block("gum", 2, 0, "Browser capture", ["voice processing", "to switch off;", "stereo at most"],
            role="engine")
    d.block("wa", 3, 0, "Web Audio", ["resamples to", "the context rate"], role="engine")
    d.block("wk", 4, 0, "AudioWorklet", ["JavaScript or", "WebAssembly"], role="js")
    d.block("page", 5, 0, "Page", ["plots and", "controls"], role="js")
    chain(d, ["hw", "eng", "gum", "wa", "wk", "page"])
    return d


FIGURES = {
    "stack_python_native": python_native,
    "stack_cpp_qt": cpp_qt,
    "stack_csharp_dotnet": csharp_dotnet,
    "stack_web_interface": web_interface,
    "stack_pure_browser": pure_browser,
}

if __name__ == "__main__":
    total = 0
    for name, build in FIGURES.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", (FIG / name).with_suffix(".png").name, "problems:", len(problems))
    print("total problems:", total)
