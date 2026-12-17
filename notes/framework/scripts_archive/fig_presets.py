"""Figures of the plan's section on presets, the settings saved to a file and loaded back (framework_plan.md, Section
86): one flow diagram for each way of loading and keeping them that the section weighs.
  framework_preset_replay: the gateway turns each tool's saved settings into the page messages that set them and
      handles them as a page's request, so that the engine checks each one (good).
  framework_preset_pages: each page loads its own tool by filling its forms and pressing its own buttons (limited: a
      tool whose page is not open is not loaded).
  framework_preset_store: the gateway writes the saved settings into its own store and sends them on with its engine
      setup (bad: the state claims settings the engine never took).
  framework_preset_browser: the page that loads the file writes every page's remembered controls into the browser's
      storage, which all pages of the gateway's address share (good; another browser keeps its own).
  framework_preset_gwpages: the gateway keeps the pages' part of the file and gives it to each page when it connects
      (limited: the gateway then holds the pages' layout and must decide when a page's own choice wins).
  framework_preset_export: presets exported to the user's own files and imported from them through the browser
      (good: no list in the program).
  framework_preset_folder: presets kept in the data folder beside the snapshots and listed by the gateway, with
      download and upload (good).
  framework_preset_links: what each tool's settings refer to in other tools, the reason a tool loaded alone may find
      its partner set otherwise.
  framework_preset_load: the design the user chose, a load: a preset from the data folder's list or the browser's
      computer, the load window's sections and the generator's start box, the loader's order and checks, the tools'
      handlers, and every skipped item reported in both consoles and a window.
  framework_preset_save: the design the user chose, a save: the gear's Save or a snapshot, the measurement parameters
      taken from the gateway's state (the FRA's, the Sweeps' and the Meters' layout now among them) into a file in the
      data folder, with a download link.
Diagrams with flow_style.py (the layout check must pass); no numbers in the diagrams.
Run:  python fig_presets.py [figure name ...]   (all of them without a name)
"""
from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "file": ("File", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "page": ("Page in a browser", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "store": ("Browser storage", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "gw": ("Gateway", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "eng": ("Engine", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Settings or messages",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Command and reply",) + flow_style.LINES["control"][1:]
flow_style.LINES["feedback"] = ("Report of the load",) + flow_style.LINES["feedback"][1:]
flow_style.LINES["optional"] = ("Reference to another tool",) + flow_style.LINES["optional"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, legend_ncol=3, top_extra=0.06)


def replay():
    d = Diagram(cols=5, rows=2, verdict="Good: one loader for every tool; the engine checks each setting as a "
                "page's would be", verdict_kind="good", **GRID)
    d.block("file", 0, 0, "Preset file", ["each tool's", "settings, the", "pages' part"], role="file")
    d.block("page", 1, 0, "Page", ["Load: the tools", "ticked; shows", "the report"], role="page")
    d.block("load", 2, 0, "Loader", ["each tool's", "records turned", "into messages"], role="gw")
    d.block("parts", 3, 0, "Tools' handlers", ["as a page's", "request; keep what", "the engine took"],
            role="gw")
    d.block("eng", 4, 0, "Engine", ["checks each", "setting; refuses", "with a reason"], role="eng")
    d.block("ls", 1, 1, "Browser storage", ["the pages'", "remembered", "controls"], role="store")
    d.link("file", "page", sa="r", sb="l")
    d.link("page", "load", sa="r", sb="l", fa=0.65, fb=0.65)
    d.link("load", "parts", sa="r", sb="l")
    d.link("parts", "eng", sa="r", sb="l", kind="control", both=True)
    d.link("load", "page", sa="l", sb="r", fa=0.35, fb=0.35, kind="feedback")
    d.link("page", "ls", sa="b", sb="t")
    return d


def pages():
    d = Diagram(cols=5, rows=2, verdict="Limited: a tool whose page is not open is not loaded",
                verdict_kind="limited", **GRID)
    d.block("file", 0, 0, "Preset file", ["each tool's", "settings"], role="file")
    d.block("lp", 1, 0, "Lock-in page", ["fills its forms,", "presses its", "own Set"], role="page")
    d.block("gp", 1, 1, "Generator page", ["not open:", "its tool is", "not loaded"], role="limit")
    d.block("gw", 2, 0, "Gateway", ["the page's", "messages, as", "a user's"], role="gw", rowspan=2)
    d.block("eng", 3, 0, "Engine", ["checks each", "setting"], role="eng", rowspan=2)
    d.block("same", 4, 0, "Every page", ["its own code", "to load its", "own tool"], role="limit")
    d.link("file", "lp", sa="r", sb="l")
    d.link("file", "gp", sa="b", sb="l")
    d.link("lp", "gw", sa="r", sb="l", fb=0.75)
    d.link("gw", "eng", sa="r", sb="l", kind="control", both=True)
    return d


def store():
    d = Diagram(cols=5, rows=2, verdict="Bad: the state would claim settings the engine never took",
                verdict_kind="bad", **GRID)
    d.block("file", 0, 0, "Preset file", ["each tool's", "settings"], role="file")
    d.block("page", 1, 0, "Page", ["sends the", "whole file"], role="page")
    d.block("st", 2, 0, "Gateway's store", ["written as", "it is, no", "engine check"], role="limit")
    d.block("setup", 3, 0, "Engine setup", ["re-sends what", "four tools", "keep"], role="limit")
    d.block("eng", 4, 0, "Engine", ["takes some;", "a refusal goes", "unseen"], role="eng")
    d.block("rows", 2, 1, "Generator rows", ["made only by", "page messages"], role="limit")
    d.link("file", "page", sa="r", sb="l")
    d.link("page", "st", sa="r", sb="l")
    d.link("st", "setup", sa="r", sb="l")
    d.link("setup", "eng", sa="r", sb="l", kind="control", both=True)
    d.link("st", "rows", sa="b", sb="t")
    return d


def browser():
    d = Diagram(cols=5, rows=2, verdict="Good: one write serves every page of this browser; another browser keeps "
                "its own", verdict_kind="good", **GRID)
    d.block("file", 0, 0, "Preset file", ["the pages'", "part"], role="file")
    d.block("page", 1, 0, "Page that loads", ["writes every", "page's keys"], role="page")
    d.block("ls", 2, 0, "Browser storage", ["shared by the", "pages of one", "address"], role="store")
    d.block("open", 3, 0, "Pages open", ["told by the", "storage event;", "take the values"], role="page")
    d.block("later", 3, 1, "Pages opened", ["later read", "their keys"], role="page")
    d.block("other", 4, 0, "Another browser", ["its own", "storage, not", "changed"], role="limit")
    d.link("file", "page", sa="r", sb="l")
    d.link("page", "ls", sa="r", sb="l")
    d.link("ls", "open", sa="r", sb="l")
    d.link("ls", "later", sa="b", sb="l")
    return d


def gwpages():
    d = Diagram(cols=5, rows=2, verdict="Limited: the gateway holds the pages' layout and must know when a page's "
                "own choice wins", verdict_kind="limited", **GRID)
    d.block("file", 0, 0, "Preset file", ["the pages'", "part"], role="file")
    d.block("page", 1, 0, "Page that loads", ["sends the", "pages' part"], role="page")
    d.block("gw", 2, 0, "Gateway", ["keeps the", "pages' part", "per page"], role="limit")
    d.block("each", 3, 0, "Each page", ["gets its part", "when it", "connects"], role="page")
    d.block("ls", 4, 0, "Browser storage", ["each browser's,", "overwritten at", "each connect"], role="store")
    d.block("anyb", 3, 1, "Any browser", ["the same", "layout"], role="page")
    d.link("file", "page", sa="r", sb="l")
    d.link("page", "gw", sa="r", sb="l")
    d.link("gw", "each", sa="r", sb="l")
    d.link("each", "ls", sa="r", sb="l")
    d.link("gw", "anyb", sa="b", sb="l")
    return d


def export():
    d = Diagram(cols=4, rows=1, verdict="Good: the files lie where the user keeps them; no list in the program", verdict_kind="good", **GRID)
    d.block("disk", 0, 0, "User's folder", ["files saved", "and chosen", "by the user"], role="file")
    d.block("page", 1, 0, "Page", ["Export saves", "a download;", "Import reads one"], role="page")
    d.block("gw", 2, 0, "Gateway", ["makes the", "file; loads", "the settings"], role="gw")
    d.block("eng", 3, 0, "Engine", ["checks each", "setting"], role="eng")
    d.link("page", "disk", sa="l", sb="r", both=True)
    d.link("gw", "page", sa="l", sb="r", both=True)
    d.link("gw", "eng", sa="r", sb="l", kind="control", both=True)
    return d


def folder():
    d = Diagram(cols=5, rows=1, verdict="Good: presets listed beside the snapshots; download and upload as well",
                verdict_kind="good", **{**GRID, "bottom_extra": 0.22})
    d.block("disk", 0, 0, "User's folder", ["a preset", "downloaded or", "uploaded"], role="file")
    d.block("page", 1, 0, "Page", ["the list of", "presets: Load,", "Save, Delete"], role="page")
    d.block("gw", 2, 0, "Gateway", ["lists, reads", "and writes", "the files"], role="gw")
    d.block("data", 3, 0, "Data folder", ["presets beside", "the snapshots,", "on this computer"], role="file")
    d.block("eng", 4, 0, "Engine", ["checks each", "setting"], role="eng")
    d.link("page", "disk", sa="l", sb="r", both=True)
    d.link("gw", "page", sa="l", sb="r", both=True)
    d.link("gw", "data", sa="r", sb="l", both=True)
    d.link("gw", "eng", sa="b", sb="b", kind="control", both=True,
           via=[(d.blocks["gw"].side("b")[0], d.blocks["gw"].y - 0.16), (d.blocks["eng"].side("b")[0], d.blocks["eng"].y - 0.16)])
    return d


def links():
    # No verdict: this figure is not a design but the references that make "one tool alone" a question.
    flow_style.ROLES["tool"] = ("Tool (its page)", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-")
    flow_style.ROLES["base"] = ("Shared by every tool", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-")
    g = dict(GRID, legend_rows=1, legend_ncol=3)
    d = Diagram(cols=4, rows=3, **g)
    d.block("xy", 0, 0, "X-Y, 3D waterfall", ["the main page's", "traces and its", "spectrogram"], role="tool")
    d.block("met", 1, 0, "Meters", ["the fit's tone;", "the main page's", "readings"], role="tool")
    d.block("swp", 2, 0, "Sweeps", ["tone 1 or a free", "source; band;", "factors; filter"], role="tool")
    d.block("imp", 3, 0, "Impedance", ["tone 1; lock-in", "demodulators", "7 and 8; FRA"], role="tool")
    d.block("main", 0, 1, "Main page", ["trigger on a", "tone; band of", "measurements"], role="tool")
    d.block("gen", 1, 1, "Generator", ["a tone on a", "spectrum bin;", "control rows"], role="tool")
    d.block("li", 2, 1, "Lock-in", ["a Generator", "tone or a PLL", "as reference"], role="tool")
    d.block("fra", 3, 1, "FRA", ["its outputs and", "stimulus filter;", "the correction"], role="tool")
    d.block("flt", 0, 2, "Input filter", ["sections shared", "with the", "equaliser"], role="tool")
    d.block("cal", 1, 2, "Calibration", ["units on every", "page; a curve", "from the FRA"], role="tool")
    d.block("dev", 2, 2, "Audio interface", ["the channels", "and the rate", "of every tool"], role="base")
    d.block("dir", 3, 2, "Data folder", ["files, logs", "and sets that", "tools name"], role="base")
    ref = dict(kind="optional")
    d.link("xy", "main", sa="b", sb="t", **ref)
    d.link("met", "gen", sa="b", sb="t", fa=0.35, fb=0.35, **ref)
    mb, nb = d.blocks["met"], d.blocks["main"]
    ygap, xgap = mb.y - d.gy / 2, nb.x + nb.w + d.gx / 2
    d.link("met", "main", sa="b", sb="r", fa=0.12, fb=0.82,
           via=[(mb.side("b", 0.12)[0], ygap), (xgap, ygap), (xgap, nb.side("r", 0.82)[1])], **ref)
    d.link("main", "gen", sa="r", sb="l", fa=0.4, fb=0.4, both=True, **ref)
    d.link("swp", "gen", sa="b", sb="t", fa=0.35, fb=0.75, **ref)
    d.link("imp", "li", sa="b", sb="t", fa=0.25, fb=0.75, **ref)
    d.link("imp", "fra", sa="b", sb="t", fa=0.7, fb=0.7, **ref)
    d.link("li", "gen", sa="l", sb="r", fa=0.4, fb=0.4, both=True, **ref)
    gb, fb_, cb = d.blocks["gen"], d.blocks["fra"], d.blocks["cal"]
    y1 = gb.y - d.gy / 3
    y2 = gb.y - 2 * d.gy / 3
    d.link("fra", "gen", sa="b", sb="b", fa=0.3, fb=0.5, via=[(fb_.side("b", 0.3)[0], y1), (gb.side("b", 0.5)[0], y1)],
           **ref)
    d.link("cal", "fra", sa="t", sb="b", fa=0.75, fb=0.75, both=True,
           via=[(cb.side("t", 0.75)[0], y2), (fb_.side("b", 0.75)[0], y2)], **ref)
    d.link("cal", "flt", sa="l", sb="r", both=True, **ref)
    return d


def load_flow():
    flow_style.ROLES["report"] = ("Report", COLORS["warm_accent"], _tint(COLORS["highlight"], 0.55), "-")
    d = Diagram(cols=5, rows=2, verdict="Chosen: the gateway loads the ticked sections in a fixed order and skips "
                "what fails, with a report", verdict_kind="good", **GRID)
    d.block("file", 0, 0, "Preset file", ["from the data", "folder's list or", "the browser's PC"], role="file")
    d.block("win", 1, 0, "Load window", ["sections ticked;", "start the outputs", "as saved"], role="page")
    d.block("load", 2, 0, "Loader", ["folder, interface", "by name, then the", "rest in order"], role="gw")
    d.block("parts", 3, 0, "Tools' handlers", ["as the page's", "request; keep what", "the engine took"], role="gw")
    d.block("eng", 4, 0, "Engine", ["checks each", "setting; refuses", "with a reason"], role="eng")
    d.block("chk", 2, 1, "Checks", ["names, channels,", "rates against", "the device in use"], role="gw")
    d.block("rep", 1, 1, "Report", ["both consoles", "and a window", "to dismiss"], role="report")
    d.link("file", "win", sa="r", sb="l")
    d.link("win", "load", sa="r", sb="l")
    d.link("load", "parts", sa="r", sb="l")
    d.link("parts", "eng", sa="r", sb="l", kind="control", both=True)
    d.link("load", "chk", sa="b", sb="t", both=True)
    d.link("chk", "rep", sa="l", sb="r", kind="feedback")
    return d


def save_flow():
    d = Diagram(cols=5, rows=2, verdict="Chosen: measurement parameters and the interface, no paths or layout, "
                "saved in the data folder", verdict_kind="good", **GRID)
    d.block("gear", 0, 0, "Gear: Save", ["a name; or", "the current", "settings' link"], role="page")
    d.block("snap", 0, 1, "Snapshot", ["each one saves", "a preset in", "its folder"], role="page")
    d.block("state", 1, 0, "Gateway's state", ["every tool's", "settings, the", "FRA's and Sweeps'"], role="gw",
            rowspan=2)
    d.block("build", 2, 0, "Preset builder", ["measurement", "parameters; no", "paths or layout"], role="gw",
            rowspan=2)
    d.block("pre", 3, 0, "presets folder", ["the gear's", "saves, listed", "for Load"], role="file")
    d.block("snapf", 3, 1, "snapshots folder", ["a preset beside", "each snapshot,", "listed for Load"], role="file")
    d.block("dl", 4, 0, "User's folder", ["a download", "through the", "browser"], role="file")
    d.link("gear", "state", sa="r", sb="l", fb=0.75)
    d.link("snap", "state", sa="r", sb="l", fb=0.25)
    d.link("state", "build", sa="r", sb="l")
    d.link("build", "pre", sa="r", sb="l", fa=0.75)
    d.link("build", "snapf", sa="r", sb="l", fa=0.25)
    d.link("pre", "dl", sa="r", sb="l")
    return d


# Where each tool keeps its settings (the plan's Table 194): 2 = all or most of them, 1 = some.
HOMES = ["State\n(a snapshot\nkeeps it)", "Gateway,\nnot in\nthe state", "Page, in\nthe browser",
         "Engine or\nthe system", "Files in\nthe data\nfolder", "Kept\nnowhere"]
TOOLS = [
    ("Audio interface", [1, 0, 0, 2, 0, 0]),
    ("Input controls", [1, 0, 0, 2, 0, 0]),
    ("Input filter", [2, 0, 1, 0, 0, 0]),
    ("Calibration", [1, 0, 1, 0, 2, 0]),
    ("Generator", [2, 0, 1, 1, 1, 0]),
    ("Main page", [2, 1, 1, 0, 0, 0]),
    ("X-Y, 3D waterfall", [0, 0, 2, 0, 0, 0]),
    ("Lock-in", [2, 0, 1, 0, 0, 0]),
    ("Meters", [1, 0, 2, 0, 0, 0]),
    ("FRA", [1, 0, 1, 0, 0, 2]),
    ("Sweeps", [0, 1, 2, 0, 0, 1]),
    ("Impedance", [2, 1, 1, 0, 1, 0]),
    ("Files and Record", [2, 0, 0, 0, 0, 0]),
]


def homes():
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    flow_style.configure()
    plt.rcParams.update({"axes.linewidth": 0.8, "xtick.direction": "in", "ytick.direction": "in",
                         "savefig.bbox": "tight"})
    fig = plt.figure(figsize=(6.6, 3.9), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[4.6, 1.5])
    notes.axis("off")
    n = len(TOOLS)
    for i, (_, marks) in enumerate(TOOLS):
        y = n - 1 - i
        for j, v in enumerate(marks):
            if v == 2:
                ax.plot(j, y, "o", markersize=7, color=COLORS["primary"], markeredgecolor=COLORS["primary"])
            elif v == 1:
                ax.plot(j, y, "o", markersize=7, markerfacecolor="white", markeredgecolor=COLORS["primary"],
                        markeredgewidth=1.2)
    ax.set_xlim(-0.5, len(HOMES) - 0.5)
    ax.set_ylim(-0.6, n - 0.4)
    ax.set_yticks(range(n))
    ax.set_yticklabels([t for t, _ in reversed(TOOLS)])
    ax.set_xticks(range(len(HOMES)))
    ax.set_xticklabels(HOMES)
    ax.xaxis.tick_top()
    ax.tick_params(axis="both", length=0)
    for j in range(1, len(HOMES)):
        ax.axvline(j - 0.5, color=COLORS["annotation"], linewidth=0.5, alpha=0.4, zorder=0)
    for k in range(1, n):
        ax.axhline(k - 0.5, color=COLORS["annotation"], linewidth=0.5, alpha=0.25, zorder=0)
    handles = [Line2D([0], [0], marker="o", linestyle="none", markersize=7, color=COLORS["primary"],
                      label="All or most of\nthe tool's settings"),
               Line2D([0], [0], marker="o", linestyle="none", markersize=7, markerfacecolor="white",
                      markeredgecolor=COLORS["primary"], markeredgewidth=1.2, label="Some of them")]
    notes.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0, borderpad=0.0,
                 labelspacing=1.0, frameon=False)
    out = FIG / "framework_preset_homes"
    fig.savefig(out.with_suffix(".png"), dpi=600)
    fig.savefig(out.with_suffix(".pdf"))
    plt.close(fig)
    return []


class _Chart:
    def __init__(self, fn):
        self.fn = fn

    def save(self, _stem):
        return self.fn()


DIAGRAMS = {"framework_preset_homes": lambda: _Chart(homes), "framework_preset_links": links,
            "framework_preset_load": load_flow, "framework_preset_save": save_flow,
            "framework_preset_replay": replay, "framework_preset_pages": pages, "framework_preset_store": store,
            "framework_preset_browser": browser, "framework_preset_gwpages": gwpages,
            "framework_preset_export": export, "framework_preset_folder": folder}

if __name__ == "__main__":
    import sys
    names = sys.argv[1:] or list(DIAGRAMS)
    total = 0
    for name, build in ((n, DIAGRAMS[n]) for n in names):
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
        for p in problems:
            print("  ", p)
    raise SystemExit(1 if total else 0)
