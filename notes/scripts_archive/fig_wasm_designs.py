"""Figures: three places for WebAssembly in the program, one flow diagram each.

  wasm_in_page_processing   raw samples stream to the page, which does the processing in WebAssembly (rejected)
  wasm_page_helpers         the engine stays authoritative; the page uses WebAssembly only for small rendering
                            help and data decoding (chosen)
  wasm_engine_plugins       the native engine runs processing stages as WebAssembly plug-ins in an embedded runtime,
                            swappable without stopping the capture (set aside: no WebAssembly in the main processing)

Writes figures/<name>.png (600 dpi) and .pdf with flow_style.py; the layout check must pass for every figure.
Run:  python fig_wasm_designs.py
"""

from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "native": ("Native code (C, C++ or Rust)", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "python": ("Python", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "js": ("JavaScript in the page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "wasm": ("WebAssembly module", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
})
flow_style.LINES["data"] = ("Samples, results or commands",) + flow_style.LINES["data"][1:]
flow_style.LINES["optional"] = ("Optional",) + flow_style.LINES["optional"][1:]

GRID = dict(cell_w=1.02, cell_h=0.86, gap_x=0.30, gap_y=0.50, legend_rows=2, legend_ncol=3)


def chain(d, keys):
    for a, b in zip(keys[:-1], keys[1:]):
        d.link(a, b)


def in_page():
    d = Diagram(cols=5, rows=1, verdict="Rejected as the processing core: the browser can freeze the page, and every "
                                         "viewer needs the raw stream",
                verdict_kind="bad", **GRID)
    d.block("cap", 0, 0, "Engine", ["capture and", "raw ring", "buffer only"], role="native")
    d.block("svc", 1, 0, "Service", ["forwards the", "raw stream to", "each viewer"], role="python")
    d.block("wrk", 2, 0, "Page worker", ["receives raw", "blocks"], role="js")
    d.block("dsp", 3, 0, "Processing", ["filters, MCA,", "spectra in", "WebAssembly"], role="wasm")
    d.block("view", 4, 0, "Page", ["plots, state", "and results"], role="js")
    chain(d, ["cap", "svc", "wrk", "dsp", "view"])
    return d


def helpers():
    d = Diagram(cols=5, rows=1, verdict="Chosen: WebAssembly only for small rendering help and data decoding in the page",
                verdict_kind="good", **GRID)
    d.block("eng", 0, 0, "Engine", ["capture,", "processing,", "accumulation"], role="native")
    d.block("svc", 1, 0, "Service", ["results, rows,", "snapshots, raw", "snippets"], role="python")
    d.block("pg", 2, 0, "Page", ["receives", "binary frames"], role="js")
    d.block("hlp", 3, 0, "Helpers", ["zoom reduction,", "re-analysis,", "file reading"], role="wasm")
    d.block("view", 4, 0, "Display", ["plots and", "images"], role="js")
    chain(d, ["eng", "svc", "pg", "hlp", "view"])
    return d


def plugins():
    d = Diagram(cols=5, rows=2, verdict="Set aside: no WebAssembly in the main processing, although plug-ins could be "
                                         "swapped without stopping the capture", verdict_kind="open", **GRID)
    d.block("cap", 0, 0, "Capture thread", ["positions and", "gap flags"], role="native")
    d.block("ring", 1, 0, "Raw ring buffer", ["seconds of", "audio"], role="native")
    d.block("host", 2, 0, "Plug-in host", ["embedded", "runtime; passes", "blocks, keeps", "state"],
            role="native")
    d.block("res", 3, 0, "Results", ["accumulation", "and API"], role="native")
    d.block("cli", 4, 0, "Interfaces", ["window or", "web page"], role="python")
    chain(d, ["cap", "ring", "host", "res", "cli"])
    d.block("p1", 1, 1, "Plug-in", ["MCA shaping,", "compiled to", "WebAssembly"], role="wasm")
    d.block("p2", 2, 1, "Plug-in", ["lock-in or", "spectra"], role="wasm")
    d.block("p3", 3, 1, "New version", ["loaded while", "the capture", "runs"], role="wasm")
    d.link("host", "p1", sa="b", sb="t", fa=0.2, both=True)
    d.link("host", "p2", sa="b", sb="t", both=True)
    d.link("host", "p3", sa="b", sb="t", fa=0.8, kind="optional")
    return d


FIGURES = {
    "wasm_in_page_processing": in_page,
    "wasm_page_helpers": helpers,
    "wasm_engine_plugins": plugins,
}

if __name__ == "__main__":
    total = 0
    for name, build in FIGURES.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", (FIG / name).with_suffix(".png").name, "problems:", len(problems))
    print("total problems:", total)
