"""Figures and numbers of the filter on each generator source (framework_plan.md, the section on a filter on each
generator source).

  framework_genfilter_chosen: periodic sources filtered exactly when they are built, sweeps and continuous noise
      through a streaming filter in the render thread (chosen).
  framework_genfilter_exact_only: every source filtered exactly, the kinds without a period refused (set aside).
  framework_genfilter_streaming: every source through a streaming filter in the render thread (set aside).
  framework_genfilter_channel: one filter per output channel after the sources are added (set aside).
  framework_genfilter_transient: a tone started through a streaming high-pass, against the exact start; the
      difference falls at the rate of the slowest pole, as the transient equation of the section predicts.

The numbers of the section's equations are printed: the slowest pole and the frames of the transient, the streaming
cost, the graphic equaliser's Q, the FIR's delay and resolution.

Diagrams with flow_style.py (the layout check must pass); the plot in the style of the other figure scripts: Arial,
8 pt, legend outside the axes, 600 dpi PNG and PDF with editable text.
Run:  python fig_gen_filter.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import signal

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "hw": ("Audio interface", COLORS["neutral"], "#FFFFFF", "-"),
    "native": ("Engine as built", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "new": ("New in the engine", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
    "ui": ("Gateway and page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "cost": ("Consequence", COLORS["grey_accent"], "#FFFFFF", ":"),
})
flow_style.LINES["data"] = ("Samples",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Filter or settings",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.30, gap_y=0.46, legend_rows=2, legend_ncol=3)


def gap_route(d, a, b, **kw):
    """From a's bottom, near its right edge, along the gap between the rows, down into b's top."""
    ba, bb = d.blocks[a], d.blocks[b]
    x0 = ba.x + 0.85 * ba.w
    y_gap = ba.y - d.gy / 2
    xb = bb.x + bb.w / 2
    d.link(a, b, sa="b", fa=0.85, sb="t", via=[(x0, y_gap), (xb, y_gap)], **kw)


def chain(d, keys, **kw):
    for a, b in zip(keys[:-1], keys[1:]):
        d.link(a, b, **kw)


def chosen():
    d = Diagram(cols=6, rows=2, verdict="Chosen: periodic sources filtered exactly when built, sweeps and noise "
                                         "through a streaming filter", verdict_kind="good", **GRID)
    d.block("page", 0, 0, "Generator page", ["a filter box", "after each", "signal"], role="ui")
    d.block("gw", 1, 0, "Gateway", ["designs the", "sections and", "the taps"], role="ui")
    d.block("cmd", 2, 0, "Command thread", ["stages the filter;", "builds tables and", "harmonics with H"], role="new")
    d.block("ren", 3, 0, "Render thread", ["tones: |H| and", "arg H; others:", "sections, FIR"], role="new")
    d.block("lim", 4, 0, "Level limit", ["and the", "output ring"], role="native")
    d.block("dac", 5, 0, "Converter", ["DAC,", "output jack"], role="hw")
    d.link("page", "gw", kind="control")
    d.link("gw", "cmd", kind="control")
    d.link("cmd", "ren", kind="control")
    chain(d, ["ren", "lim", "dac"])
    d.block("per", 2, 1, "Periodic kinds", ["wave, table,", "stepped sine,", "DC: exact"], role="native")
    d.block("str", 3, 1, "Without a period", ["sweep, white", "and pink noise:", "streaming"], role="native")
    d.link("per", "cmd", sa="t", sb="b")
    d.link("str", "ren", sa="t", sb="b")
    d.block("ref", 4, 1, "Phase references", ["lock-in, FRA,", "trigger: the", "unfiltered tone"], role="native")
    gap_route(d, "ren", "ref", kind="control")
    return d


def exact_only():
    d = Diagram(cols=5, rows=2, verdict="Set aside: sweeps and continuous noise cannot be filtered at all",
                verdict_kind="limited", **GRID)
    d.block("page", 0, 0, "Generator page", ["filter boxes"], role="ui")
    d.block("gw", 1, 0, "Gateway", ["designs the", "filter"], role="ui")
    d.block("cmd", 2, 0, "Command thread", ["builds every", "source with", "the filter's H"], role="new")
    d.block("ren", 3, 0, "Render thread", ["plays the", "sources as now"], role="native")
    d.block("dac", 4, 0, "Converter", ["DAC"], role="hw")
    d.link("page", "gw", kind="control")
    d.link("gw", "cmd", kind="control")
    d.link("cmd", "ren", kind="control")
    d.link("ren", "dac")
    d.block("ref", 2, 1, "Without a period", ["sweep and", "continuous noise", "refused"], role="cost")
    d.link("ref", "cmd", sa="t", sb="b", kind="optional")
    return d


def streaming():
    d = Diagram(cols=5, rows=2, verdict="Set aside: every start and retune carries the filter's transient",
                verdict_kind="limited", **GRID)
    d.block("page", 0, 0, "Generator page", ["filter boxes"], role="ui")
    d.block("gw", 1, 0, "Gateway", ["designs the", "filter"], role="ui")
    d.block("ren", 2, 0, "Render thread", ["every source", "through sections", "and the FIR"], role="new")
    d.block("lim", 3, 0, "Level limit", ["and the", "output ring"], role="native")
    d.block("dac", 4, 0, "Converter", ["DAC"], role="hw")
    d.link("page", "gw", kind="control")
    d.link("gw", "ren", kind="control")
    chain(d, ["ren", "lim", "dac"])
    d.block("tr", 2, 1, "Start transient", ["rings for the", "slowest pole at", "each start, step"], role="cost")
    d.block("cpu", 3, 1, "Cost", ["every source's", "frames through", "sections, taps"], role="cost")
    d.link("ren", "tr", sa="b", sb="t", kind="optional")
    gap_route(d, "ren", "cpu", kind="optional")
    return d


def channel():
    d = Diagram(cols=5, rows=2, verdict="Set aside: one filter shapes every source of a channel alike",
                verdict_kind="limited", **GRID)
    d.block("src", 0, 0, "Sources", ["tones, waves,", "noise, sweeps"], role="native")
    d.block("sum", 1, 0, "Render thread", ["adds the", "sources per", "channel"], role="native")
    d.block("flt", 2, 0, "Channel filter", ["streaming, on", "the sum"], role="new")
    d.block("lim", 3, 0, "Level limit", ["and the", "output ring"], role="native")
    d.block("dac", 4, 0, "Converter", ["DAC"], role="hw")
    chain(d, ["src", "sum", "flt", "lim", "dac"])
    d.block("c1", 2, 1, "No choice", ["a test tone", "and a noise", "shaped alike"], role="cost")
    d.block("c2", 3, 1, "Transients", ["at every start", "and step, as", "when streaming"], role="cost")
    d.link("flt", "c1", sa="b", sb="t", kind="optional")
    gap_route(d, "flt", "c2", kind="optional")
    return d


DIAGRAMS = {"framework_genfilter_chosen": chosen, "framework_genfilter_exact_only": exact_only,
            "framework_genfilter_streaming": streaming, "framework_genfilter_channel": channel}


# ---- the numbers of the section's equations --------------------------------------------------------------------------
FS = 48000.0
HP_ORDER, HP_CORNER = 4, 20.0
TONE_HZ, TONE_A, RAMP_S = 50.0, 0.5, 0.010
FALL = 1e-6  # 120 dB


def slowest_pole(sos):
    p = np.concatenate([np.roots([1.0, s[4], s[5]]) for s in sos])
    return float(np.max(np.abs(p)))


def numbers():
    sos = signal.butter(HP_ORDER, HP_CORNER, "highpass", fs=FS, output="sos")
    r = slowest_pole(sos)
    n = np.log(FALL) / np.log(r)
    sigma = HP_CORNER * 2 * np.pi * np.sin(np.pi / (2 * HP_ORDER))
    print(f"Transient: slowest pole |z| = {r:.9f}, analogue decay rate 2 pi fc sin(pi/2N) = {sigma:.3f} 1/s, "
          f"exp(-sigma/fs) = {np.exp(-sigma / FS):.9f}")
    print(f"  frames to fall by 120 dB: n = ln(1e-6)/ln r = {n:.0f} frames = {n / FS:.3f} s")
    for s_, l_, fs_ in ((48, 1023, 192000.0), (48, 1023, 48000.0), (48, 4095, 192000.0), (8, 0, 48000.0)):
        print(f"Streaming cost: S = {s_}, L = {l_}, fs = {fs_:.0f}: P = (5S + L) fs = {(5 * s_ + l_) * fs_:.4g} /s")
    for name, rr in (("octave", 10 ** 0.3), ("third octave", 10 ** 0.1)):
        print(f"Graphic EQ {name}: r = {rr:.6f}, Q = sqrt(r)/(r - 1) = {np.sqrt(rr) / (rr - 1):.4f}")
    oct_c = 1000.0 * 10 ** (0.3 * np.arange(-5, 5))
    third_c = 1000.0 * 10 ** (0.1 * np.arange(-17, 14))
    print(f"  octave centres {oct_c[0]:.2f} to {oct_c[-1]:.1f} Hz ({len(oct_c)}); third-octave {third_c[0]:.2f} to "
          f"{third_c[-1]:.1f} Hz ({len(third_c)})")
    for taps, fs_ in ((255, 48000.0), (1023, 48000.0), (4095, 48000.0), (255, 192000.0)):
        print(f"FIR L = {taps} at {fs_:.0f} Hz: delay (L-1)/(2 fs) = {1e3 * (taps - 1) / (2 * fs_):.3f} ms, "
              f"resolution 2 fs / L = {2 * fs_ / taps:.1f} Hz")
    return sos, r, n


def transient_figure(sos, r, n_fall):
    flow_style.configure()
    t_end = 0.5
    n = np.arange(int(t_end * FS))
    ramp = int(RAMP_S * FS)
    env = np.ones_like(n, dtype=float)
    env[:ramp] = 0.5 - 0.5 * np.cos(np.pi * n[:ramp] / ramp)
    phase = 2 * np.pi * TONE_HZ * n / FS
    x = env * TONE_A * np.sin(phase)
    y_stream = signal.sosfilt(sos, x)
    w, h = signal.sosfreqz(sos, worN=[TONE_HZ], fs=FS)
    y_exact = env * TONE_A * np.abs(h[0]) * np.sin(phase + np.angle(h[0]))
    diff = np.abs(y_stream - y_exact)
    per = int(round(FS / TONE_HZ))
    m = len(diff) // per
    env_db = 20 * np.log10(np.maximum(diff[:m * per].reshape(m, per).max(axis=1), 1e-300))
    t_env = (np.arange(m) + 0.5) * per / FS
    i0 = int(round(0.05 * TONE_HZ))
    pred = env_db[i0] + 20 * np.log10(r) * (t_env - t_env[i0]) * FS
    print(f"Tone {TONE_HZ:.0f} Hz, |H| = {np.abs(h[0]):.6f}, arg H = {np.degrees(np.angle(h[0])):.2f} deg; "
          f"difference at 20 ms {env_db[1]:.1f} dB FS, at {t_env[-1]:.2f} s {env_db[-1]:.1f} dB FS")

    fig = plt.figure(figsize=(6.2, 2.6), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[4.0, 2.2])
    notes_ax.axis("off")
    ax.plot(t_env * 1e3, env_db, color=COLORS["primary"], linewidth=1.5,
            label="Streaming start minus the exact start,\npeak in each period of the tone")
    ax.plot(t_env * 1e3, pred, color=COLORS["warm_accent"], linewidth=1.5, linestyle=(0, (5, 2)),
            label="Decay of the slowest pole, Eq. (91)")
    ax.axvline(n_fall / FS * 1e3, color=COLORS["annotation"], linewidth=1.0, linestyle=(0, (1.5, 1.5)),
               label="Frames for a fall of 120 dB, Eq. (91)")
    ax.set_xlim(0, t_end * 1e3)
    ax.set_ylim(-240, 0)
    ax.set_xlabel(r"Time from the start of the tone, $t$ (ms)")
    ax.set_ylabel("Difference (dB re full scale)")
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    notes_ax.annotate("\n".join([
        f"Tone: {TONE_HZ:.0f} Hz, {TONE_A:g} of full scale,",
        f"raised-cosine ramp of {RAMP_S * 1e3:.0f} ms",
        f"Filter: Butterworth high-pass, order {HP_ORDER},",
        f"{HP_CORNER:.0f} Hz, at {FS / 1e3:.0f} kHz",
        "The exact start is this difference's zero",
    ]), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
        linespacing=1.5)
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"framework_genfilter_transient.{ext}", dpi=600)
    plt.close(fig)


if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
    sos_, r_, n_ = numbers()
    transient_figure(sos_, r_, n_)
    print("saved framework_genfilter_transient")
    print("total problems:", total)
