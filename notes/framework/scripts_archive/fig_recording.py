"""Figures for ../recording.md: one flow diagram for each way of recording that the note considers, with its verdict,
and the stall budget of a recorder.

Writes ../figures/recording_<name>.png (600 dpi) and .pdf. The diagrams use flow_style.py, whose layout check must pass
for every figure; the stall budget follows the plotting guide (Arial 8 pt, the guide's palette, box on, ticks in).
Run:  python fig_recording.py
"""

from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "native": ("Engine (C++)", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "python": ("Python process", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "ui": ("Web page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "file": ("File on disk", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "weak": ("The part that limits the design", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Samples",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Commands",) + flow_style.LINES["control"][1:]
flow_style.LINES["info"] = ("Status, events or settings", COLORS["annotation"], (0, (4, 1.5, 1, 1.5)))
flow_style.LINES["optional"] = ("Optional",) + flow_style.LINES["optional"][1:]

GRID = dict(cell_w=1.02, cell_h=0.86, gap_x=0.40, gap_y=0.42, legend_rows=2, legend_ncol=3)
GRID3 = {**GRID, "legend_rows": 3}  # for legends of seven entries


def chain(d, keys, **kw):
    for a, b in zip(keys[:-1], keys[1:]):
        d.link(a, b, **kw)


def elbow_down_left(d, a, b, kind):
    """From the bottom of block a down to the middle height of block b, then left (or right) into b's side."""
    A, B = d.blocks[a], d.blocks[b]
    x = A.x + A.w / 2
    y = B.y + B.h / 2
    side = "r" if B.x + B.w <= x else "l"
    d.link(a, b, sa="b", sb=side, via=[(x, y)], kind=kind)


def engine_thread():
    d = Diagram(cols=5, rows=2, verdict="Works, and is the plan's design: needs a recorder thread, its commands and "
                                         "the file formats in the engine", verdict_kind="limited", **GRID)
    d.block("cap", 0, 0, "Capture thread", ["writes the ring", "and the block", "records"], role="native")
    d.block("ring", 1, 0, "Input ring", ["held from the", "start index"], role="native")
    d.block("rec", 2, 0, "Recorder thread", ["copies in", "large chunks"], role="native")
    d.block("wr", 3, 0, "Writer", ["queue in RAM,", "file writes"], role="native")
    d.block("files", 4, 0, "Files", ["samples, block", "log, sidecar"], role="file")
    chain(d, ["cap", "ring", "rec", "wr", "files"])
    d.block("page", 0, 1, "Page", ["Record panel"], role="ui")
    d.block("gw", 1, 1, "Gateway", ["sends commands,", "shows status"], role="python")
    d.block("cmd", 2, 1, "Command ring", ["record start,", "record stop"], role="native")
    d.link("page", "gw", kind="control")
    d.link("gw", "cmd", kind="control")
    d.link("cmd", "rec", sa="t", sb="b", kind="control")
    return d


def gateway_thread():
    d = Diagram(cols=5, rows=2, verdict="Least work, but a recording ends whenever the gateway stops or is "
                                         "restarted", verdict_kind="limited", **GRID3)
    d.block("cap", 0, 0, "Capture thread", ["or render thread;", "writes the ring"], role="native")
    d.block("ring", 1, 0, "Ring", ["input or output;", "never waits for", "a reader"], role="native")
    d.block("gwr", 2, 0, "Gateway reader", ["already copies", "every frame"], role="weak")
    d.block("wr", 3, 0, "Writer thread", ["queue in RAM,", "file writes"], role="python")
    d.block("files", 4, 0, "Files", ["samples, block", "log, sidecar"], role="file")
    chain(d, ["cap", "ring", "gwr", "wr", "files"])
    d.block("page", 2, 1, "Page", ["Record panel"], role="ui")
    d.link("page", "gwr", sa="t", sb="b", kind="control")
    return d


def recorder_process():
    d = Diagram(cols=4, rows=3, verdict="Suggested: a recorder process of its own; the ring and a queue in RAM "
                                         "absorb stalls", verdict_kind="good", **GRID3)
    d.block("cap", 0, 0, "Capture, render", ["threads write", "the rings"], role="native")
    d.block("rings", 1, 0, "Rings", ["input and output;", "length set at", "the engine's start"], role="native")
    d.block("ev", 2, 0, "State and events", ["offset, generator", "changes, breaks"], role="native")
    d.link("cap", "rings")
    d.block("copy", 1, 1, "Copy thread", ["in the recorder:", "each poll, never", "waits for disk"], role="python")
    d.block("wr", 2, 1, "Writer thread", ["in the recorder:", "queue in RAM", "for disk stalls"], role="python")
    d.block("files", 3, 1, "Files per stream", ["samples, block", "log, sidecar"], role="file")
    d.link("rings", "copy", sa="b", sb="t")
    d.link("ev", "wr", sa="b", sb="t", kind="info")
    d.link("copy", "wr")
    d.link("wr", "files")
    d.block("page", 0, 2, "Page", ["Record panel"], role="ui")
    d.block("gw", 1, 2, "Gateway", ["starts and stops", "the recorder,", "shows its status"], role="python")
    d.link("page", "gw", kind="control")
    d.link("gw", "copy", sa="t", sb="b", kind="control")
    elbow_down_left(d, "wr", "gw", kind="info")
    return d


def client_holds_ring():
    d = Diagram(cols=4, rows=2, verdict="A stalled client makes the capture refuse packets for every reader; one "
                                         "such reader per ring", verdict_kind="bad", **GRID)
    d.block("cap", 0, 0, "Capture thread", ["refuses packets", "while the ring", "is full"], role="native")
    d.block("ring", 1, 0, "Input ring", ["held for the", "client"], role="weak")
    d.block("cl", 2, 0, "Recorder client", ["the ring's", "lossless reader"], role="python")
    d.block("files", 3, 0, "Files", ["samples, block", "log, sidecar"], role="file")
    chain(d, ["cap", "ring", "cl", "files"])
    d.block("cmd", 1, 1, "Command ring", ["hold from an", "index"], role="native")
    elbow_down_left(d, "cl", "cmd", kind="control")
    C, K = d.blocks["cmd"], d.blocks["cap"]
    d.link("cmd", "cap", sa="l", sb="b", via=[(K.x + K.w / 2, C.y + C.h / 2)], kind="control")
    return d


def browser_page():
    d = Diagram(cols=5, rows=2, verdict="Not for waveforms: every sample crosses the WebSocket and lives in a "
                                         "browser tab; fine for saving the view", verdict_kind="bad", **GRID3)
    d.block("ring", 0, 0, "Ring", ["input or output"], role="native")
    d.block("gw", 1, 0, "Gateway", ["sends every", "sample"], role="python")
    d.block("page", 2, 0, "Page", ["holds every", "sample in a", "browser tab"], role="weak")
    d.block("save", 3, 0, "Save", ["download or", "file handle"], role="ui")
    d.block("files", 4, 0, "File", ["waveform"], role="file")
    chain(d, ["ring", "gw", "page", "save", "files"])
    d.block("view", 2, 1, "Page: save view", ["the trace or", "spectrum shown"], role="ui")
    d.block("vf", 3, 1, "File", ["table or image"], role="file")
    d.link("view", "vf", kind="optional")
    return d


def rebuild_output():
    d = Diagram(cols=4, rows=2, verdict="Exact only for what the generator alone made: a description and a "
                                         "cross-check", verdict_kind="limited", **GRID)
    d.block("gen", 0, 0, "Generator", ["settings and", "their changes"], role="native")
    d.block("ev", 1, 0, "Events", ["each change with", "its output index"], role="native")
    d.block("side", 2, 0, "Sidecar", ["the settings of", "the recording"], role="file")
    d.block("reb", 3, 0, "Rebuild", ["frames as", "functions of", "the index"], role="python")
    d.link("gen", "ev", kind="info")
    d.link("ev", "side", kind="info")
    d.link("side", "reb", kind="info")
    d.block("orec", 3, 1, "Output ring", ["recorded, with", "clipping, skips", "and client signals"], role="file")
    d.link("orec", "reb", sa="t", sb="b", kind="optional")
    return d


def stall_budget(path_stem):
    """How long the copying and the disk may stall before a recorder loses frames, for 48 kHz stereo (K = 9600)."""
    import matplotlib.pyplot as plt
    import numpy as np

    plt.rcParams.update({
        "figure.facecolor": "white", "axes.facecolor": "white", "axes.edgecolor": "#000000", "text.color": "#272727",
        "axes.labelcolor": "#272727", "xtick.color": "#000000", "ytick.color": "#000000", "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0, "axes.linewidth": 0.8,
        "xtick.direction": "in", "ytick.direction": "in", "xtick.top": True, "ytick.right": True,
        "legend.frameon": False, "axes.grid": False, "pdf.fonttype": 42, "ps.fonttype": 42,
    })
    fs, K = 48_000, 9600
    slack10 = (524_288 - K) / fs  # recording_numbers.py
    slack60 = (4_194_304 - K) / fs
    tq = 60.0
    cases = ["Recorder holding a\n10 s ring, no queue\n(the plan as written)",
             "Any recorder, 10 s ring,\n60 s queue in RAM",
             "Any recorder, 60 s ring,\n60 s queue in RAM"]
    copy_stall = [slack10, slack10, slack60]
    disk_stall = [slack10, slack10 + tq, slack60 + tq]
    y = np.arange(len(cases))[::-1]
    fig, ax = plt.subplots(figsize=(4.2, 2.6), constrained_layout=True)
    h = 0.36
    ax.barh(y + h / 2, copy_stall, height=h, color=COLORS["primary"], label="The copying does not run")
    ax.barh(y - h / 2, disk_stall, height=h, color=COLORS["warm_accent"], label="The disk does not accept writes")
    ax.set_yticks(y)
    ax.set_yticklabels(cases)
    ax.set_xlabel("Stall tolerated before frames are lost, $T$ (s)")
    ax.set_xlim(0, 160)
    ax.legend(loc="upper right")  # the short bars of the first case leave this corner empty
    fig.savefig(Path(path_stem).with_suffix(".png"), dpi=600)
    fig.savefig(Path(path_stem).with_suffix(".pdf"))
    plt.close(fig)


FIGURES = {
    "recording_engine_thread": engine_thread,
    "recording_gateway_thread": gateway_thread,
    "recording_recorder_process": recorder_process,
    "recording_client_holds_ring": client_holds_ring,
    "recording_browser_page": browser_page,
    "recording_rebuild_output": rebuild_output,
}

if __name__ == "__main__":
    for name, make in FIGURES.items():
        print(name)
        make().save(FIG / name)
    print("recording_stall_budget")
    stall_budget(FIG / "recording_stall_budget")
    print("all figures written")
