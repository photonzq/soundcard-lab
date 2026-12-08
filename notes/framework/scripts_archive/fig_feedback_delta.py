"""Figures of the plan for feedback from the lock-in and for the output-to-input offset on the lock-in page
(framework_plan.md, Section 24).

  framework_feedback_loop_delay: the loop delay of Eq. (41), from the measured rows of Table 27, with the share the
      processing thread adds; and the same for two interfaces with short loops (conditions, not measured).
  framework_feedback_render: the fast demodulator in the capture thread and the controller in the render thread (chosen
      for feedback once the interface's loop is short).
  framework_feedback_capture: the fast demodulator in the capture thread, its results only displayed (limited).
  framework_feedback_gateway: the controller in the gateway, acting through commands (rejected for feedback).
  framework_feedback_duplex: demodulator and controller in one callback for input and output, as ASIO offers (open).
  framework_delta_correlation: the offset from the cross-correlation of the output ring and the input ring over a noise
      burst (chosen).
  framework_delta_fra: the offset from the peak of an FRA sweep's impulse response (limited).
  framework_delta_slope: the fraction of the offset from the phase slope of two generator-referenced demodulators
      (limited, a refinement).
  framework_delta_stamps: the offset from the time stamps alone (rejected).

Diagrams with flow_style.py (the layout check must pass); the plot in the style of the other figure scripts: Arial,
8 pt, legend and notes outside the axes, 600 dpi PNG and PDF with editable text.
Run:  python fig_feedback_delta.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "hw": ("Audio interface", COLORS["neutral"], "#FFFFFF", "-"),
    "native": ("Engine (C++)", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "ui": ("Gateway and page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "dut": ("Device under test, cable or room", COLORS["neutral"], "#FFFFFF", "--"),
})
flow_style.LINES["data"] = ("Samples or results",) + flow_style.LINES["data"][1:]
flow_style.LINES["info"] = ("Settings or actuator values",) + flow_style.LINES["control"][1:]
flow_style.LINES["optional"] = ("Optional",) + flow_style.LINES["optional"][1:]

GRID = dict(cell_w=1.02, cell_h=0.86, gap_x=0.30, gap_y=0.42, legend_rows=2, legend_ncol=3)


def chain(d, keys, **kw):
    for a, b in zip(keys[:-1], keys[1:]):
        d.link(a, b, **kw)


# ---- feedback ------------------------------------------------------------------------------------------------------

def feedback_render():
    d = Diagram(cols=5, rows=3, verdict="Chosen for feedback once the loop is short: demodulate where the samples "
                                         "arrive, control where the output is written",
                verdict_kind="good", **GRID)
    d.block("adc", 0, 0, "Inputs", ["ADC channels"], role="hw")
    d.block("cap", 1, 0, "Capture thread", ["ingest into the", "input ring"], role="native")
    d.block("fast", 2, 0, "Fast lock-in", ["one or two", "demodulators,", "every packet"], role="native")
    d.block("ctl", 3, 0, "Controller", ["in the render", "thread, at", "each fill"], role="native")
    d.block("gen", 4, 0, "Generator", ["tone amplitude,", "phase or", "frequency"], role="native")
    chain(d, ["adc", "cap", "fast"])
    d.link("fast", "ctl", label=None)
    d.link("ctl", "gen", kind="info")
    d.block("dac", 4, 1, "Outputs", ["DAC channels"], role="hw")
    d.block("dut", 2, 1, "Device", ["under test"], role="dut")
    d.link("gen", "dac", sa="b", sb="t")
    d.link("dac", "dut", sa="l", sb="r", kind="feedback")
    adc, dut = d.blocks["adc"], d.blocks["dut"]
    d.link("dut", "adc", sa="l", sb="b", kind="feedback", via=[(adc.x + adc.w / 2, dut.y + dut.h / 2)])
    d.block("proc", 1, 2, "Processing", ["thread: display", "bank, stream,", "snapshot"], role="native")
    d.block("page", 2, 2, "Page", ["readouts and", "controller", "settings"], role="ui")
    d.link("cap", "proc", sa="b", sb="t", fa=0.25, fb=0.25)
    d.link("proc", "page")
    d.link("page", "ctl", sa="r", sb="b", kind="info", via=[(d.blocks["ctl"].x + d.blocks["ctl"].w / 2,
                                                             d.blocks["page"].y + d.blocks["page"].h / 2)])
    return d


def feedback_capture():
    d = Diagram(cols=5, rows=1, verdict="Limited: saves the processing loop's poll, but nothing acts on the fast "
                                         "results", verdict_kind="limited", **GRID)
    d.block("adc", 0, 0, "Inputs", ["ADC channels"], role="hw")
    d.block("cap", 1, 0, "Capture thread", ["ingest, then", "the fast", "lock-in"], role="native")
    d.block("ring", 2, 0, "Results ring", ["one writer,", "one reader,", "no locks"], role="native")
    d.block("proc", 3, 0, "Processing", ["thread: stream", "and snapshot"], role="native")
    d.block("page", 4, 0, "Page", ["readouts and", "strip chart"], role="ui")
    chain(d, ["adc", "cap", "ring", "proc", "page"])
    return d


def feedback_gateway():
    d = Diagram(cols=4, rows=2, verdict="Rejected for feedback: polling, Python and commands join "
                                         "the loop; fine for slow drift", verdict_kind="bad", **GRID)
    d.block("adc", 0, 0, "Inputs", ["ADC channels"], role="hw")
    d.block("proc", 1, 0, "Processing", ["thread: bank", "and stream"], role="native")
    d.block("gw", 2, 0, "Gateway", ["reads the", "stream, runs the", "controller"], role="ui")
    d.block("cmd", 3, 0, "Command ring", ["read at the", "engine's next", "poll"], role="native")
    chain(d, ["adc", "proc", "gw"])
    d.link("gw", "cmd", kind="info")
    d.block("gen", 3, 1, "Generator", ["tone set by", "the command"], role="native")
    d.block("dac", 2, 1, "Outputs", ["DAC channels"], role="hw")
    d.block("dut", 1, 1, "Device", ["under test"], role="dut")
    d.link("cmd", "gen", sa="b", sb="t", kind="info")
    d.link("gen", "dac", sa="l", sb="r")
    d.link("dac", "dut", sa="l", sb="r", kind="feedback")
    adc, dut = d.blocks["adc"], d.blocks["dut"]
    d.link("dut", "adc", sa="l", sb="b", kind="feedback", via=[(adc.x + adc.w / 2, dut.y + dut.h / 2)])
    return d


def feedback_duplex():
    d = Diagram(cols=4, rows=2, verdict="Open: one callback for input and output, as "
                                         "ASIO offers; WASAPI has none", verdict_kind="open",
                **{**GRID, "top_extra": 0.30})
    d.block("adc", 0, 0, "Inputs", ["ADC channels"], role="hw")
    d.block("fast", 1, 0, "Fast lock-in", ["on the input", "buffer"], role="native")
    d.block("ctl", 2, 0, "Controller", ["writes the", "output buffer"], role="native")
    d.block("dac", 3, 0, "Outputs", ["DAC channels"], role="hw")
    chain(d, ["adc", "fast"])
    d.link("fast", "ctl")
    d.link("ctl", "dac")
    d.group(["fast", "ctl"], "One callback per buffer", pad=0.18)
    d.block("proc", 1, 1, "Processing", ["thread: stream", "and snapshot"], role="native")
    d.block("page", 2, 1, "Page", ["readouts and", "settings"], role="ui")
    d.link("fast", "proc", sa="b", sb="t", kind="optional")
    d.link("proc", "page")
    return d


# ---- the offset ----------------------------------------------------------------------------------------------------

def delta_correlation():
    d = Diagram(cols=5, rows=2, verdict="Chosen: a short noise burst; the offset is where the input ring repeats the "
                                         "output ring, found by correlation", verdict_kind="good", **GRID)
    d.block("page", 0, 0, "Page", ["Measure, with", "level and", "outputs"], role="ui")
    d.block("gw", 1, 0, "Gateway", ["starts a noise", "burst on the", "chosen outputs"], role="ui")
    d.block("gen", 2, 0, "Generator", ["noise source,", "every frame a", "function of index"], role="native")
    d.block("dac", 3, 0, "Outputs", ["DAC channels"], role="hw")
    d.block("dut", 4, 0, "Loopback", ["cable, or the", "room"], role="dut")
    chain(d, ["page", "gw"], kind="info")
    d.link("gw", "gen", kind="info")
    d.link("gen", "dac")
    d.link("dac", "dut")
    d.block("res", 0, 1, "Offset set", ["in the engine", "and the state,", "with sessions"], role="ui")
    d.block("corr", 1, 1, "Correlation", ["in a window", "round the coarse", "offset; parabola"], role="ui")
    d.block("outr", 2, 1, "Output ring", ["frames with", "output indices"], role="native")
    d.block("inr", 3, 1, "Input ring", ["frames with", "input indices"], role="native")
    d.block("adc", 4, 1, "Inputs", ["ADC channels"], role="hw")
    d.link("dut", "adc", sa="b", sb="t")
    d.link("adc", "inr", sa="l", sb="r")
    d.link("gen", "outr", sa="b", sb="t")
    d.link("outr", "corr", sa="l", sb="r")
    inr, corr = d.blocks["inr"], d.blocks["corr"]
    y_low = inr.y - 0.16
    d.link("inr", "corr", sa="b", sb="b", via=[(inr.x + inr.w / 2, y_low), (corr.x + corr.w / 2, y_low)])
    d.link("corr", "res", sa="l", sb="r")
    d.link("res", "page", sa="t", sb="b", kind="info")
    return d


def delta_fra():
    d = Diagram(cols=4, rows=1, verdict="Limited: needs a sweep through a loopback; uses one that was run anyway",
                verdict_kind="limited", **GRID)
    d.block("fra", 0, 0, "FRA sweep", ["through a", "loopback"], role="native")
    d.block("ir", 1, 0, "Response", ["impulse response", "of the sweep"], role="native")
    d.block("peak", 2, 0, "Peak", ["its position", "and fraction"], role="ui")
    d.block("res", 3, 0, "Offset set", ["for these", "sessions"], role="ui")
    chain(d, ["fra", "ir", "peak", "res"])
    return d


def delta_slope():
    d = Diagram(cols=4, rows=2, verdict="Limited: refines a known offset; through a device its own delay adds in",
                verdict_kind="limited", **GRID)
    d.block("t1", 0, 0, "Tone one", ["generator,", "first frequency"], role="native")
    d.block("d1", 1, 0, "Demodulator", ["on that tone"], role="native")
    d.block("t2", 0, 1, "Tone two", ["generator,", "second frequency"], role="native")
    d.block("d2", 1, 1, "Demodulator", ["on that tone"], role="native")
    d.block("diff", 2, 0, "Phase slope", ["difference of", "phases over", "frequencies"], role="ui")
    d.block("res", 3, 0, "Fraction", ["of a frame,", "added to the", "known offset"], role="ui")
    d.link("t1", "d1")
    d.link("t2", "d2")
    d.link("d1", "diff")
    diff, d2 = d.blocks["diff"], d.blocks["d2"]
    d.link("d2", "diff", sa="r", sb="b", via=[(diff.x + diff.w / 2, d2.y + d2.h / 2)])
    d.link("diff", "res")
    return d


def delta_stamps():
    d = Diagram(cols=4, rows=2, verdict="Rejected alone: the converters' and the path's delay are not in "
                                         "the time stamps", verdict_kind="bad", **GRID)
    d.block("outr", 0, 0, "Output ring", ["block records", "with time stamps"], role="native")
    d.block("inr", 0, 1, "Input ring", ["block records", "with time stamps"], role="native")
    d.block("coarse", 1, 0, "Same instant", ["output index and", "input index"], role="ui")
    d.block("res", 2, 0, "Coarse offset", ["centres the", "correlation's", "window"], role="ui")
    d.link("outr", "coarse")
    coarse, inr = d.blocks["coarse"], d.blocks["inr"]
    d.link("inr", "coarse", sa="r", sb="b", via=[(coarse.x + coarse.w / 2, inr.y + inr.h / 2)])
    d.link("coarse", "res")
    return d


# ---- the loop delay plot ---------------------------------------------------------------------------------------------

ROWS = [  # name, T_q, T_x (ms): Table 27
    ("Exclusive, event-driven,\nbuffer 10 ms", 103.5, 26.0),
    ("Shared, timer-driven,\nqueue 100 ms", 104.0, 57.8),
    ("Exclusive, timer-driven,\nqueue 20 ms", 59.1, 87.5),
]
CONDITIONS = [("Short loop, 10 ms\n(condition)", 10.0), ("Short loop, 5 ms\n(condition)", 5.0)]
T_C, T_P, T_F = 2.0, 2.0, 1.0


def loop_delay_figure():
    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"], "font.size": 8,
                         "axes.linewidth": 0.8, "xtick.direction": "in", "ytick.direction": "in", "xtick.top": True,
                         "ytick.right": True, "pdf.fonttype": 42, "ps.fonttype": 42, "legend.frameon": False,
                         "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True})
    fig = plt.figure(figsize=(7.2, 2.9), constrained_layout=True)
    a1, a2, notes = fig.subplots(1, 3, width_ratios=[3.0, 1.8, 1.7])
    seg = [("Queue to playing, $T_q$", COLORS["primary"]),
           ("Outside time stamps, $T_x$", COLORS["teal_accent"]),
           ("Capture poll, $T_c$", COLORS["grey_accent"]),
           ("Processing poll, $T_p$", COLORS["warm_accent"]),
           ("Filter delay, $T_f$", COLORS["brown_accent"])]
    h = 0.55
    for i, (name, tq, tx) in enumerate(ROWS):
        left = 0.0
        for (lab, col), w in zip(seg, (tq, tx, T_C, T_P, T_F)):
            a1.barh(i, w, left=left, height=h, color=col, edgecolor="white", linewidth=0.4,
                    label=lab if i == 0 else "_nolegend_")
            left += w
        a1.text(left + 2, i, f"{left:.1f} ms", va="center", ha="left")
    a1.set_yticks(range(len(ROWS)), [r[0] for r in ROWS])
    a1.invert_yaxis()
    a1.set_xlim(0, 240)
    a1.set_xlabel("Loop delay (ms)")
    a1.tick_params(axis="y", length=0)  # categories: no tick marks next to the totals
    a1.set_title("Measured on this laptop (Table 27)", loc="left")
    for i, (name, tqx) in enumerate(CONDITIONS):
        left = 0.0
        a2.barh(i, tqx, left=0, height=h, color=_tint(COLORS["primary"], 0.55), edgecolor=COLORS["primary"],
                linewidth=0.6, hatch="////", label="$T_q + T_x$ (condition)" if i == 0 else "_nolegend_")
        left = tqx
        for (lab, col), w in zip(seg[2:], (T_C, T_P, T_F)):
            a2.barh(i, w, left=left, height=h, color=col, edgecolor="white", linewidth=0.4, label="_nolegend_")
            left += w
        a2.text(left + 0.4, i, f"{left:.1f} ms", va="center", ha="left")
    a2.set_yticks(range(len(CONDITIONS)), [c[0] for c in CONDITIONS])
    a2.invert_yaxis()
    a2.set_xlim(0, 24)
    a2.set_xlabel("Loop delay (ms)")
    a2.tick_params(axis="y", length=0)
    a2.set_title("Short-loop interfaces", loc="left")
    notes.axis("off")
    handles, labels = a1.get_legend_handles_labels()
    h2, l2 = a2.get_legend_handles_labels()
    leg = notes.legend(handles + h2, labels + l2, loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0)
    notes.annotate("A bank in the capture thread\nremoves $T_p$ only. The poll\nintervals are the engine's\n"
                   "settings; $T_f$ is the example\nof two poles of 0.5 ms.", xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10),
                   textcoords="offset points", ha="left", va="top", linespacing=1.5)
    out = FIG / "framework_feedback_loop_delay"
    fig.savefig(out.with_suffix(".png"), dpi=600)
    fig.savefig(out.with_suffix(".pdf"))
    plt.close(fig)


DIAGRAMS = {
    "framework_feedback_render": feedback_render,
    "framework_feedback_capture": feedback_capture,
    "framework_feedback_gateway": feedback_gateway,
    "framework_feedback_duplex": feedback_duplex,
    "framework_delta_correlation": delta_correlation,
    "framework_delta_fra": delta_fra,
    "framework_delta_slope": delta_slope,
    "framework_delta_stamps": delta_stamps,
}

if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
    loop_delay_figure()
    print("saved framework_feedback_loop_delay")
    print("total problems:", total)
