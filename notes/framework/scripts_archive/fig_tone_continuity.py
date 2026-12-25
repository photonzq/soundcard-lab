"""Figures of the plan's section on the tones' frequency steps (framework_plan.md, Section 154): two plots of what a
step does now and a flow diagram for each design the section weighs.
  framework_tonecont_knob: a 1 kHz tone stepped up by 1 Hz every 50 ms for one second, its envelope through the
      engine's cross-fades now and through phase-continuous steps (the 64-bit grids of engine/src/nco.h and the
      raised-cosine ramps of engine/src/generator.cpp, envelope, as tone_step_numbers.py mirrors them).
  framework_tonecont_dips: the share of steps whose cross-fade dips by D dB or more, Eq. (541) against steps at random
      output indices, for steps of 1 Hz and of 100 Hz.
  framework_tonecont_now, _free, _shown, _glide, _wait, _lockin: the cases A (as now), B, B2, C, D and the add-on E.
In the plan: Figure 446 _now, 447 _knob, 448 _dips, 449 _free, 450 _shown, 451 _glide, 452 _wait, 453 _lockin.
Diagrams with flow_style.py (the layout check must pass); no numbers in the diagrams. Plots in the plotting guide's
style: Arial, 8 pt, the restrained palette, 600 dpi PNG. Every PNG goes to notes/framework/figures/ (the plan embeds
it) and every PDF to the git-ignored research_records/tone_continuity/local/.
Run:  python fig_tone_continuity.py [figure name ...]   (all of them without a name)
"""
import math
import shutil
import sys
from pathlib import Path

import flow_style
import matplotlib.pyplot as plt
import numpy as np
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"
LOCAL = HERE.parent / "research_records" / "tone_continuity" / "local"

FS = 48000          # Hz
R = 480             # frames: the engine's ramp at 10 ms (engine/apps/engine_main.cpp, o->ramp_ms = 10)
TWO64 = 2 ** 64
MASK = TWO64 - 1

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "page": ("Page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "gw": ("Gateway", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "eng": ("Engine", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "out": ("Output and what follows the tone", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Settings or signal",) + flow_style.LINES["data"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=3, legend_ncol=3, top_extra=0.06)


# ---- the engine's model, as tone_step_numbers.py mirrors it ------------------------------------------------------------

def step_of(f):
    return int(round(f / FS * TWO64)) & MASK


def grid_phase(phi64, n, step):
    """The 64-bit phase at output frame n of a tone on the frame-0 grid (gen_commands.cpp, count_from_origin)."""
    return (phi64 + n * step) & MASK


def crossfade_envelope(n_k, f_old, f_new, phi64=0):
    """The envelope over the ramp of a step at n_k: the old tone ramps out, the new one (same phase at frame 0) in."""
    j = np.arange(R + 1)
    s_old, s_new = step_of(f_old), step_of(f_new)
    th_old = grid_phase(phi64, n_k, s_old) * 2.0 * np.pi / TWO64 + 2.0 * np.pi * (s_old / TWO64) * j
    th_new = grid_phase(phi64, n_k, s_new) * 2.0 * np.pi / TWO64 + 2.0 * np.pi * (s_new / TWO64) * j
    u = j / R
    w_out, w_in = 0.5 + 0.5 * np.cos(np.pi * u), 0.5 - 0.5 * np.cos(np.pi * u)
    return np.abs(w_out * np.exp(1j * th_old) + w_in * np.exp(1j * th_new))


# ---- plots --------------------------------------------------------------------------------------------------------------

def configure_plots():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0, "axes.labelsize": 8.0,
        "axes.titlesize": 8.0, "xtick.labelsize": 8.0, "ytick.labelsize": 8.0, "legend.fontsize": 8.0,
        "axes.linewidth": 0.8, "axes.spines.top": True, "axes.spines.right": True, "xtick.top": True,
        "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False,
        "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })


def figure_with_notes(panel=1.9, size=(4.2, 3.24)):
    w, h = size
    fig = plt.figure(figsize=(w + panel, h), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[w, panel])
    notes.axis("off")
    return fig, ax, notes


def add_notes(ax, notes, lines):
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                       borderaxespad=0.0, borderpad=0.0)
    notes.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                   ha="left", va="top", linespacing=1.5)


def save_plot(fig, name):
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{name}.png", dpi=600)
    fig.savefig(LOCAL / f"{name}.pdf")
    plt.close(fig)


def knob():
    """A 1 kHz tone stepped up by 1 Hz every 50 ms for one second, 600 s into the output session."""
    configure_plots()
    n0, period, steps = 600 * FS, FS // 20, 20
    t = np.arange(n0, n0 + steps * period + period) - n0
    env = np.ones(t.size)
    depths = []
    for k in range(steps):
        n_k = n0 + (k + 1) * period
        e = crossfade_envelope(n_k, 1000.0 + k, 1000.0 + k + 1)
        i = n_k - n0
        env[i:i + R + 1] = e
        depths.append(-20.0 * math.log10(max(e.min(), 1e-12)))
    floor = -40.0
    db = np.maximum(20.0 * np.log10(np.maximum(env, 1e-12)), floor)
    fig, ax, notes = figure_with_notes()
    ax.plot(t / FS, np.zeros(t.size), color=COLORS["primary"], linewidth=1.5, label="Phase-continuous steps")
    ax.plot(t / FS, db, color=COLORS["warm_accent"], linewidth=1.5, label="Cross-fade, as now")
    ax.set_xlim(0.0, t[-1] / FS)
    ax.set_ylim(floor - 1.0, 3.0)
    ax.set_xlabel("Time, $t$ (s)")
    ax.set_ylabel("Envelope of the output (dB of the level)")
    deep = sum(d >= 20.0 for d in depths)
    add_notes(ax, notes, [
        "1 kHz tone, up 1 Hz every 50 ms",
        "first step at 0.05 s",
        "ramp 10 ms (480 frames at 48 kHz)",
        "steps from 600 s into the session",
        f"dips: median {np.median(depths):.1f} dB, deepest {max(depths):.1f} dB",
        f"{deep} of {steps} steps 20 dB or deeper",
    ])
    save_plot(fig, "framework_tonecont_knob")
    print("knob: dips (dB) " + ", ".join(f"{d:.1f}" for d in depths))


def dips():
    configure_plots()
    rng = np.random.default_rng(20261225)
    D = np.linspace(0.0, 40.0, 401)
    formula = 1.0 - (2.0 / np.pi) * np.arccos(10.0 ** (-D / 20.0))
    fig, ax, notes = figure_with_notes()
    ax.plot(D, formula, color=COLORS["primary"], linewidth=1.5, label="Closed form, slow beat")
    marks = {1.0: ("o", COLORS["cool_accent"], "Steps of 1 Hz"), 100.0: ("s", COLORS["warm_accent"],
                                                                           "Steps of 100 Hz")}
    Dm = np.arange(0.0, 41.0, 2.5)
    for df, (mk, col, lab) in marks.items():
        mins = np.array([crossfade_envelope(int(rng.integers(10 ** 6, 10 ** 10)), 1000.0, 1000.0 + df).min()
                         for _ in range(4000)])
        d = -20.0 * np.log10(np.maximum(mins, 1e-12))
        share = np.array([np.mean(d >= x) for x in Dm])
        ax.plot(Dm, share, mk, markersize=3.5, markerfacecolor="none", markeredgecolor=col, linestyle="none",
                label=lab)
    ax.set_xlim(0.0, 40.0)
    ax.set_ylim(0.0, 1.02)
    ax.set_xlabel("Deepest dip within the ramp, $D$ (dB)")
    ax.set_ylabel("Share of steps dipping $D$ or deeper")
    add_notes(ax, notes, ["1 kHz tone, ramp 10 ms at 48 kHz", "4000 steps each, at random", "output indices",
                          "100 Hz: the phase difference", "turns a cycle within the ramp"])
    save_plot(fig, "framework_tonecont_dips")


# ---- flow diagrams ------------------------------------------------------------------------------------------------------

def save_diagram(d, name):
    LOCAL.mkdir(parents=True, exist_ok=True)
    d.save(LOCAL / name)
    shutil.move(str(LOCAL / f"{name}.png"), str(FIG / f"{name}.png"))


def now():
    d = Diagram(cols=5, rows=2, verdict="Case A, as now: each step lands on the tone's phase from frame 0 by a short "
                "blend, and the level dips by chance", verdict_kind="limited", **GRID)
    d.block("knob", 0, 0, "Knob step", ["one digit up or", "down; messages", "throttled"], role="page")
    d.block("msg", 1, 0, "Tone message", ["frequency, level", "and the phase", "as typed"], role="gw")
    d.block("new", 2, 0, "New tone", ["on the frame-0", "grid at the new", "frequency"], role="eng")
    d.block("fade", 3, 0, "Cross-fade", ["the old tone", "ramps out, the", "new one in"], role="eng")
    d.block("out", 4, 0, "Output", ["two frequencies", "during the ramp"], role="out")
    d.block("fol", 2, 1, "Followers", ["trigger, lock-in", "and meters take", "the new grid"], role="out")
    d.block("dip", 4, 1, "Level dips", ["at each step, by", "chance, up to the", "whole level"], role="limit")
    d.link("knob", "msg")
    d.link("msg", "new")
    d.link("new", "fade")
    d.link("fade", "out")
    d.link("new", "fol", sa="b", sb="t", kind="control")
    d.link("out", "dip", sa="b", sb="t")
    return d


def free():
    d = Diagram(cols=5, rows=2, verdict="Case B: the phase runs on through each step; the phase field no longer "
                "describes the tone until it is set again", verdict_kind="limited", **GRID)
    d.block("knob", 0, 0, "Knob step", ["the new frequency,", "marked continuous"], role="page")
    d.block("msg", 1, 0, "Tone message", ["the mark passed", "on; the phase", "kept as typed"], role="gw")
    d.block("ret", 2, 0, "Retune", ["at the block's", "first frame: the", "phase runs on"], role="eng")
    d.block("out", 3, 0, "Output", ["one tone, no", "blend, no dip"], role="out")
    d.block("fol", 4, 0, "Followers", ["take the new grid", "as published"], role="out")
    d.block("stale", 2, 1, "Phase field stale", ["until a phase is", "typed or Align", "is pressed"], role="limit")
    d.link("knob", "msg")
    d.link("msg", "ret")
    d.link("ret", "out")
    d.link("out", "fol", kind="control")
    d.link("ret", "stale", sa="b", sb="t")
    return d


def shown():
    d = Diagram(cols=5, rows=2, verdict="Case B2, recommended: the phase runs on through each step, and the phase "
                "field shows the tone's new phase from frame 0", verdict_kind="good", **GRID)
    d.block("knob", 0, 0, "Knob step", ["the new frequency,", "marked continuous"], role="page")
    d.block("msg", 1, 0, "Tone message", ["the mark passed", "on"], role="gw")
    d.block("ret", 2, 0, "Retune", ["at the block's", "first frame: the", "phase runs on"], role="eng")
    d.block("out", 3, 0, "Output", ["one tone, no", "blend, no dip"], role="out")
    d.block("fol", 4, 0, "Followers", ["take the new grid", "as published"], role="out")
    d.block("ref", 2, 1, "Reference", ["the tone's phase", "and step at the", "step's frame"], role="eng")
    d.block("calc", 1, 1, "Frame-0 phase", ["worked out from", "the reference,", "exactly"], role="gw")
    d.block("field", 0, 1, "Phase field", ["shows the tone's", "new phase from", "frame 0"], role="page")
    d.link("knob", "msg")
    d.link("msg", "ret")
    d.link("ret", "out")
    d.link("out", "fol", kind="control")
    d.link("ret", "ref", sa="b", sb="t", kind="control")
    d.link("ref", "calc", sa="l", sb="r", kind="control")
    d.link("calc", "field", sa="l", sb="r")
    return d


def glide():
    d = Diagram(cols=5, rows=2, verdict="Case C: the phase runs on through each step, then glides back to the set "
                "phase from frame 0 by a small frequency offset", verdict_kind="limited", **GRID)
    d.block("knob", 0, 0, "Knob step", ["the new frequency,", "marked continuous"], role="page")
    d.block("msg", 1, 0, "Tone message", ["the mark passed", "on; the phase", "kept as typed"], role="gw")
    d.block("ret", 2, 0, "Retune", ["the phase runs", "on; a small offset", "to the frequency"], role="eng")
    d.block("end", 3, 0, "Glide's end", ["the offset ends", "on the set phase", "from frame 0"], role="eng")
    d.block("out", 4, 0, "Output", ["one tone; the set", "phase again after", "the glide"], role="out")
    d.block("off", 2, 1, "Frequency offset", ["small, for the", "glide's time after", "each step"], role="limit")
    d.block("fol", 4, 1, "Followers", ["take two changes", "a step: start and", "end of the glide"], role="limit")
    d.link("knob", "msg")
    d.link("msg", "ret")
    d.link("ret", "end")
    d.link("end", "out")
    d.link("ret", "off", sa="b", sb="t")
    d.link("out", "fol", sa="b", sb="t", kind="control")
    return d


def wait():
    d = Diagram(cols=5, rows=2, verdict="Case D: the step waits for the moment the two grids agree; exact and "
                "seamless, but a fine step waits for minutes", verdict_kind="bad", **GRID)
    d.block("knob", 0, 0, "Knob step", ["the new frequency"], role="page")
    d.block("msg", 1, 0, "Tone message", ["frequency, level", "and the phase", "as typed"], role="gw")
    d.block("find", 2, 0, "Agreement", ["the next frame", "at which the old", "and new grids", "agree"], role="eng")
    d.block("sw", 3, 0, "Switch", ["there, without a", "blend: the set", "phase kept"], role="eng")
    d.block("out", 4, 0, "Output", ["one tone, no", "blend, no dip"], role="out")
    d.block("long", 2, 1, "Long waits", ["up to one beat", "period: seconds to", "minutes for the", "fine digits"],
            role="limit")
    d.link("knob", "msg")
    d.link("msg", "find")
    d.link("find", "sw")
    d.link("sw", "out")
    d.link("find", "long", sa="b", sb="t")
    return d


def lockin():
    d = Diagram(cols=5, rows=2, verdict="Add-on E: a lock-in referenced to the tone follows a phase-continuous step "
                "without starting its filters again", verdict_kind="open", **GRID)
    d.block("ret", 0, 0, "Retune", ["the phase runs", "on through the", "step"], role="eng")
    d.block("ref", 1, 0, "Reference", ["published: the", "grid before and", "after the step"], role="eng")
    d.block("li", 2, 0, "Lock-in", ["the old grid up to", "the step's input", "frame, then the", "new one"], role="eng")
    d.block("keep", 3, 0, "Filters kept", ["the outputs run", "on; a settling", "time is waited"], role="eng")
    d.block("pg", 4, 0, "Lock-in page", ["X and Y go on", "through the", "tuning"], role="page")
    d.block("nowli", 2, 1, "As now", ["every change of", "the tone starts", "the demodulator", "again"],
            role="limit")
    d.link("ret", "ref", kind="control")
    d.link("ref", "li", kind="control")
    d.link("li", "keep")
    d.link("keep", "pg")
    d.link("li", "nowli", sa="b", sb="t")
    return d


DIAGRAMS = {
    "framework_tonecont_now": now,
    "framework_tonecont_free": free,
    "framework_tonecont_shown": shown,
    "framework_tonecont_glide": glide,
    "framework_tonecont_wait": wait,
    "framework_tonecont_lockin": lockin,
}
PLOTS = {"framework_tonecont_knob": knob, "framework_tonecont_dips": dips}


def main():
    names = sys.argv[1:] or list(PLOTS) + list(DIAGRAMS)
    for name in names:
        if name in PLOTS:
            PLOTS[name]()
        else:
            save_diagram(DIAGRAMS[name](), name)
        print("made", name)


if __name__ == "__main__":
    main()
