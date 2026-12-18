"""Figures for ../recording.md, Section 7 (recording on a trigger): the timeline of one event, with the progress bar's
value under it, and one flow diagram for each design of where the triggers are found, with its verdict.

Writes ../figures/recording_trigger_<name>.png (600 dpi) for the note, and the PDFs into
../research_records/recording_trigger/local/ (git-ignored: only the PNG the note embeds goes into the repository).
The diagrams use flow_style.py, whose layout check must pass for every figure; the timeline follows the plotting
guide (Arial 8 pt, the guide's palette, box on, ticks in). It is a sketch: its axes carry no numbers.
Run:  python fig_recording_trigger.py
"""

import shutil
from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"
LOCAL = HERE.parent / "research_records" / "recording_trigger" / "local"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "native": ("Engine (C++)", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "proc": ("Gateway or recorder process (C++)", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "ui": ("Web page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "file": ("File on disk", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "weak": ("The part that limits the design", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Samples",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Commands or arming",) + flow_style.LINES["control"][1:]
flow_style.LINES["info"] = ("Trigger times or status", COLORS["annotation"], (0, (4, 1.5, 1, 1.5)))
flow_style.LINES["optional"] = ("Optional",) + flow_style.LINES["optional"][1:]

GRID = dict(cell_w=1.10, cell_h=0.86, gap_x=0.46, gap_y=0.46, legend_rows=2, legend_ncol=3)


def engine_finds():
    """Design A, as built (recording.md, Section 7.10): a second detector in the engine publishes the bursts of
    triggers in results slot 11; the armed recorder follows them."""
    d = Diagram(cols=4, rows=3, verdict="Built: the engine finds each trigger's exact frame, apart from the scope; "
                                         "a command and a results slot", verdict_kind="good", **GRID)
    d.block("cap", 0, 0, "Capture thread", ["writes the ring"], role="native")
    d.block("ring", 1, 0, "Input ring", ["the newest", "seconds"], role="native")
    d.block("det", 2, 0, "Record trigger", ["the scope's code,", "a detector of", "its own"], role="native")
    d.block("trg", 3, 0, "Trigger slot", ["the newest bursts,", "the scanned end"], role="native")
    d.link("cap", "ring")
    d.link("ring", "det")
    d.link("det", "trg", kind="info")
    d.block("files", 0, 1, "Files per event", ["samples, block", "log, sidecar"], role="file")
    d.block("rec", 1, 1, "Recorder, armed", ["starts at the", "first trigger,", "ends after the last"],
            role="proc")
    d.link("ring", "rec", sa="b", sb="t")
    T, R = d.blocks["trg"], d.blocks["rec"]
    d.link("trg", "rec", sa="b", sb="r", kind="info", via=[(T.x + T.w / 2, R.y + R.h / 2)])
    d.link("rec", "files", sa="l", sb="r")
    d.block("page", 0, 2, "Record panel", ["arm, disarm,", "stop, the bar"], role="ui")
    d.block("gw", 1, 2, "Gateway", ["sets the trigger,", "starts the", "recorder"], role="proc")
    d.link("page", "gw", kind="control")
    d.link("gw", "rec", sa="t", sb="b", kind="control")
    G, D = d.blocks["gw"], d.blocks["det"]
    d.link("gw", "det", sa="r", sb="b", kind="control", via=[(D.x + D.w / 2, G.y + G.h / 2)])
    return d


def recorder_finds():
    """Design B: the recorder runs the scope's detector on the trigger channel itself."""
    d = Diagram(cols=4, rows=3, verdict="Possible without an engine change; the generator kind needs the tone's "
                                         "phase, which only the engine follows", verdict_kind="limited", **GRID)
    d.block("cap", 0, 0, "Capture thread", ["writes the ring"], role="native")
    d.block("ring", 1, 0, "Input ring", ["the newest", "seconds"], role="native")
    d.link("cap", "ring")
    d.block("scan", 1, 1, "Trigger scan", ["in the recorder:", "the scope's code", "on one channel"],
            role="proc")
    d.block("rec", 2, 1, "Copy and write", ["from the first", "trigger to after", "the last"], role="proc")
    d.block("files", 3, 1, "Files per event", ["samples, block", "log, sidecar"], role="file")
    d.link("ring", "scan", sa="b", sb="t", label="trigger channel", label_side="left")
    Rg, Rc = d.blocks["ring"], d.blocks["rec"]
    d.link("ring", "rec", sa="r", sb="t", via=[(Rc.x + 0.5 * Rc.w, Rg.y + Rg.h / 2)])
    d.link("scan", "rec", kind="info")
    d.link("rec", "files")
    d.block("page", 0, 2, "Record panel", ["arm, disarm,", "stop, the bar"], role="ui")
    d.block("gw", 1, 2, "Gateway", ["passes the", "scope's settings,", "starts it"], role="proc")
    d.link("page", "gw", kind="control")
    d.link("gw", "scan", sa="t", sb="b", kind="control")
    # the generator kind's tone phase and offset, which the engine follows and the scan would have to be given
    d.block("tone", 3, 2, "Tone's phase", ["and the offset,", "followed by", "the engine"], role="weak")
    Tn, Sc = d.blocks["tone"], d.blocks["scan"]
    gap = Sc.y - 0.23
    d.link("tone", "scan", sa="t", sb="b", fb=0.8, kind="optional",
           via=[(Tn.x + Tn.w / 2, gap), (Sc.x + 0.8 * Sc.w, gap)])
    return d


def gateway_starts():
    """Design C: the gateway watches the scope's traces and starts a recorder for each event."""
    d = Diagram(cols=4, rows=3, verdict="Not suitable: the scope takes one trigger at a time at its display rate, "
                                         "and a process start eats the time before the trigger", verdict_kind="bad",
                **GRID)
    d.block("cap", 0, 0, "Capture thread", ["writes the ring"], role="native")
    d.block("ring", 1, 0, "Input ring", ["the newest", "seconds"], role="native")
    d.block("scope", 2, 0, "Scope", ["one trigger at", "a time, in its", "own mode"], role="weak")
    d.block("trace", 3, 0, "Scope trace", ["its trigger's", "frame"], role="native")
    d.link("cap", "ring")
    d.link("ring", "scope")
    d.link("scope", "trace", kind="info")
    d.block("files", 0, 1, "Files per event", ["samples, block", "log, sidecar"], role="file")
    d.block("rec", 1, 1, "Recorder", ["a new process", "per event, told", "to extend"], role="proc")
    d.block("gw", 2, 1, "Gateway", ["watches traces,", "starts the", "recorders"], role="weak")
    Tr, G = d.blocks["trace"], d.blocks["gw"]
    d.link("trace", "gw", sa="b", sb="r", kind="info", via=[(Tr.x + Tr.w / 2, G.y + G.h / 2)])
    d.link("ring", "rec", sa="b", sb="t")
    d.link("gw", "rec", sa="l", sb="r", kind="control")
    d.link("rec", "files", sa="l", sb="r")
    d.block("page", 2, 2, "Record panel", ["arm, disarm,", "stop, the bar"], role="ui")
    d.link("page", "gw", sa="t", sb="b", kind="control")
    return d


def timeline(path_png, path_pdf):
    """One event: triggers, the time kept before the first, the post-trigger time restarted by each trigger, the span
    recorded, and the progress bar's value under it. A sketch: no numbers on the axes."""
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "figure.facecolor": "white", "axes.facecolor": "white", "axes.edgecolor": COLORS["axes"],
        "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"], "xtick.color": COLORS["axes"],
        "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0, "axes.linewidth": 0.8,
        "xtick.direction": "in", "ytick.direction": "in", "xtick.top": True, "ytick.right": True,
        "legend.frameon": False, "axes.grid": False, "mathtext.fontset": "cm", "text.usetex": False,
        "pdf.fonttype": 42, "ps.fonttype": 42,
    })
    t_pre, t_post = 2.0, 4.0
    trig = [4.0, 6.0, 7.2]  # t1, t2, t3: the second and third come before the post-trigger time runs out
    start, end = trig[0] - t_pre, trig[-1] + t_post
    fig, (ax, bx) = plt.subplots(2, 1, figsize=(6.5, 3.0), sharex=True, height_ratios=[1.35, 1.0],
                                 constrained_layout=True)
    # top: the stream, the span recorded, the triggers and the windows
    ax.axvspan(start, end, color=COLORS["highlight"], alpha=0.24, linewidth=0, zorder=0)
    ax.text((start + end) / 2, 2.62, "recorded: one event's files", ha="center", va="center")
    ax.plot([0, 19], [2.0, 2.0], color=COLORS["neutral"], linewidth=1.5)
    ax.text(0.15, 2.18, "stream, kept in the ring", ha="left", va="bottom")
    for k, t in enumerate(trig, start=1):
        ax.plot([t, t], [1.75, 2.25], color=COLORS["warm_accent"], linewidth=1.5)
        ax.text(t, 2.32, f"$t_{k}$", ha="center", va="bottom", color=COLORS["warm_accent"])
    # the time before the first trigger
    ax.annotate("", xy=(start, 1.35), xytext=(trig[0], 1.35),
                arrowprops=dict(arrowstyle="<->", color=COLORS["primary"], linewidth=1.0, shrinkA=0, shrinkB=0))
    ax.text((start + trig[0]) / 2, 1.42, r"$T_\mathrm{pre}$", ha="center", va="bottom", color=COLORS["primary"])
    # the post-trigger time from each trigger: cut short by the next trigger, the last one runs out
    for k, t in enumerate(trig):
        stop = min(t + t_post, trig[k + 1]) if k + 1 < len(trig) else t + t_post
        y = 1.0 - 0.32 * k
        full = k + 1 == len(trig)
        ax.annotate("", xy=(t, y), xytext=(t + t_post, y),
                    arrowprops=dict(arrowstyle="<->", color=COLORS["grey_accent"] if not full else COLORS["cool_accent"],
                                    linewidth=1.0, linestyle=(0, (4, 2)) if not full else "-", shrinkA=0, shrinkB=0))
        if not full:
            ax.plot([stop, stop], [y - 0.09, y + 0.09], color=COLORS["warm_accent"], linewidth=1.0)
        label = r"$T_\mathrm{post}$ from $t_{%d}$, cut short by $t_{%d}$" % (k + 1, k + 2) if not full else \
            r"$T_\mathrm{post}$ from $t_{%d}$ runs out: the event ends" % (k + 1)
        ax.text(t + t_post + 0.12, y, label, ha="left", va="center", color=COLORS["text"])
    ax.text(start, 2.0, "  ", ha="left")
    ax.set_ylim(0.1, 2.85)
    ax.set_yticks([])
    # bottom: the progress bar's value
    xs, ys = [0.0, trig[0]], [0.0, 0.0]
    for k, t in enumerate(trig):
        nxt = trig[k + 1] if k + 1 < len(trig) else t + t_post
        xs += [t, nxt]
        ys += [0.0, (nxt - t) / t_post]
        if k + 1 < len(trig):
            xs += [nxt]
            ys += [0.0]
    xs += [end, 19.0]
    ys += [0.0, 0.0]
    bx.plot(xs, ys, color=COLORS["primary"], linewidth=1.5)
    bx.set_ylim(-0.08, 1.12)
    bx.set_yticks([0, 1])
    bx.set_yticklabels(["0", "full"])
    bx.set_ylabel("Progress bar,\n$p$")
    bx.set_xlim(0, 19)
    bx.set_xticks([])
    bx.set_xlabel("Time (a sketch: armed before the first trigger, armed again after the event in repeated mode)")
    fig.savefig(path_png, dpi=600)
    fig.savefig(path_pdf)
    plt.close(fig)


FIGURES = {
    "recording_trigger_engine": engine_finds,
    "recording_trigger_recorder": recorder_finds,
    "recording_trigger_gateway": gateway_starts,
}

if __name__ == "__main__":
    LOCAL.mkdir(parents=True, exist_ok=True)
    for name, make in FIGURES.items():
        print(name)
        make().save(FIG / name)
        shutil.move(str((FIG / name).with_suffix(".pdf")), str((LOCAL / name).with_suffix(".pdf")))
    print("recording_trigger_timeline")
    timeline(FIG / "recording_trigger_timeline.png", LOCAL / "recording_trigger_timeline.pdf")
    print("all figures written")
