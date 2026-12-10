"""Figures and numbers of the section on more kinds of filter on the input (framework_plan.md).
  framework_infilt_blocks: the Filters page made one block list, with the generator's editor shared (suggested).
  framework_infilt_sides: the Filters page's high-pass and low-pass kept, the other kinds in a block list below them
      (alternative).
  framework_infilt_polezero: the poles and zeros of one input filter (a fourth-order Butterworth high-pass at 20 Hz,
      an eighth-order Butterworth low-pass at 20 kHz and a notch at 50 Hz with Q 30, at 48 kHz) in the z-plane, where
      the audio band's roots crowd at z = 1, and mapped by s = fs ln z into the s-plane in hertz within 70 Hz, where
      they separate.
The numbers of the section's equations are printed: the capture thread's cost of the filter for a few cases, the
settling time of a notch and a peaking section against the engine's own rule, the response of a notch near its
centre, and the delay and resolution of a FIR from a response.
Diagrams with flow_style.py (the layout check must pass); the pole-zero plot in the style of the plotting guide (Arial
8 pt, legend outside the axes, 600 dpi PNG and PDF with editable text).
Run:  python fig_input_filter_kinds.py
"""
import math
from pathlib import Path

import numpy as np
from scipy import signal

import matplotlib.pyplot as plt

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "hw": ("Audio interface", COLORS["neutral"], "#FFFFFF", "-"),
    "native": ("As built", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "new": ("New or changed", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
    "ui": ("Shared with the generator's filter", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "cost": ("Consequence", COLORS["grey_accent"], "#FFFFFF", ":"),
})
flow_style.LINES["data"] = ("Samples",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Filter or settings",) + flow_style.LINES["control"][1:]
GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.30, gap_y=0.46, legend_rows=2, legend_ncol=3)


def chain(d, keys, **kw):
    for a, b in zip(keys[:-1], keys[1:]):
        d.link(a, b, **kw)


def gap_route(d, a, b, **kw):
    """From a's bottom, near its right edge, along the gap between the rows, down into b's top."""
    ba, bb = d.blocks[a], d.blocks[b]
    x0 = ba.x + 0.85 * ba.w
    y_gap = ba.y - d.gy / 2
    xb = bb.x + bb.w / 2
    d.link(a, b, sa="b", fa=0.85, sb="t", via=[(x0, y_gap), (xb, y_gap)], **kw)


def engine_row(d):
    """The input's path, the same in both designs: converter, capture thread with the filter, the rings, readers."""
    d.block("adc", 2, 1, "Converter", ["ADC, input", "jack"], role="hw")
    d.block("cap", 3, 1, "Capture thread", ["up to 48", "sections and", "loaded taps"], role="new")
    d.block("ring", 4, 1, "Filtered ring", ["scope, spectrum,", "meters; the FRA", "on request"], role="native")
    d.block("fra", 5, 1, "FRA correction", ["divides by H", "where it is not", "too small"], role="new")
    chain(d, ["adc", "cap", "ring"])
    d.link("ring", "fra", kind="data")


def blocks_design():
    d = Diagram(cols=6, rows=2, verdict="Suggested: one block list on the Filters page, the editor and the design "
                                         "shared with the generator's filter", verdict_kind="open", **GRID)
    d.block("page", 0, 0, "Filters page", ["a block list;", "plots, time", "responses kept"], role="new")
    d.block("ed", 1, 0, "Block editor", ["taken out of", "the generator's", "dialog"], role="ui")
    d.block("gw", 2, 0, "Gateway design", ["the generator's", "blocks, with the", "input's limits"], role="ui")
    d.block("cmd", 3, 0, "Codes 90, 91", ["and a code", "for the taps"], role="new")
    d.block("cal", 4, 0, "Calibration", ["equaliser after", "the blocks"], role="native")
    chain(d, ["page", "ed", "gw", "cmd"], kind="control")
    d.link("cal", "cmd", sa="l", sb="r", kind="control")
    engine_row(d)
    d.link("cmd", "cap", sa="b", sb="t", kind="control")
    d.block("old", 0, 1, "Checks", ["the Filters", "page's checks", "rewritten"], role="cost")
    d.block("one", 1, 1, "One model", ["input and", "output filters", "alike"], role="cost")
    d.link("page", "old", sa="b", sb="t", kind="optional")
    d.link("ed", "one", sa="b", sb="t", kind="optional")
    return d


def sides_design():
    d = Diagram(cols=6, rows=2, verdict="Alternative: the high-pass and low-pass kept as they are, the other kinds "
                                         "in a block list below them", verdict_kind="open", **GRID)
    d.block("page", 0, 0, "Filters page", ["high-pass and", "low-pass sides", "as built"], role="native")
    d.block("ed", 1, 0, "More blocks", ["the generator's", "editor's list", "below the sides"], role="ui")
    d.block("gw", 2, 0, "Gateway design", ["the sides, then", "the blocks"], role="new")
    d.block("cmd", 3, 0, "Codes 90, 91", ["and a code", "for the taps"], role="new")
    d.block("cal", 4, 0, "Calibration", ["equaliser after", "the blocks"], role="native")
    chain(d, ["page", "ed", "gw", "cmd"], kind="control")
    d.link("cal", "cmd", sa="l", sb="r", kind="control")
    engine_row(d)
    d.link("cmd", "cap", sa="b", sb="t", kind="control")
    d.block("kept", 0, 1, "Checks", ["the sides' checks", "and presets", "stay"], role="cost")
    d.block("small", 1, 1, "Two models", ["sides and blocks", "on one page; a", "smaller step"], role="cost")
    d.link("page", "kept", sa="b", sb="t", kind="optional")
    d.link("ed", "small", sa="b", sb="t", kind="optional")
    return d


DIAGRAMS = {"framework_infilt_blocks": blocks_design, "framework_infilt_sides": sides_design}


def cookbook(kind, f0, q, fs, gain_db=0.0):
    """The Audio EQ Cookbook's notch and peaking sections (as genfilter.cookbook), rows b0 b1 b2 1 a1 a2."""
    w0 = 2 * math.pi * f0 / fs
    alpha = math.sin(w0) / (2 * q)
    c = math.cos(w0)
    if kind == "notch":
        b = [1.0, -2 * c, 1.0]
        a = [1 + alpha, -2 * c, 1 - alpha]
    else:
        A = 10 ** (gain_db / 40)
        b = [1 + alpha * A, -2 * c, 1 - alpha * A]
        a = [1 + alpha / A, -2 * c, 1 - alpha / A]
    return np.array([b[0] / a[0], b[1] / a[0], b[2] / a[0], 1.0, a[1] / a[0], a[2] / a[0]])


def numbers():
    print("Capture-thread cost P = C (5 S + L) fs (multiply-adds per second):")
    for c_, s_, l_, fs_, what in ((2, 16, 255, 48000.0, "as built, largest, 2 channels at 48 kHz"),
                                  (8, 16, 255, 192000.0, "as built, largest, 8 channels at 192 kHz"),
                                  (2, 48, 255, 48000.0, "48 sections and 255 taps, 2 channels at 48 kHz"),
                                  (2, 48, 1023, 48000.0, "48 sections and 1023 taps, 2 channels at 48 kHz"),
                                  (2, 48, 1023, 192000.0, "48 sections and 1023 taps, 2 channels at 192 kHz"),
                                  (8, 48, 1023, 192000.0, "48 sections and 1023 taps, 8 channels at 192 kHz"),
                                  (8, 48, 255, 192000.0, "48 sections and 255 taps, 8 channels at 192 kHz")):
        print(f"  {what}: {c_} x ({5 * s_} + {l_}) x {fs_:.0f} = {c_ * (5 * s_ + l_) * fs_:.4g} /s")
    fs = 48000.0
    print("Settling by 80 dB of one section, the engine's rule n = 4 ln 10 / (-ln |p|) against 2.93 Q / f0:")
    for kind, f0, q, g in (("notch", 50.0, 30.0, 0.0), ("notch", 50.0, 100.0, 0.0), ("notch", 1000.0, 30.0, 0.0),
                           ("peaking", 100.0, 4.0, 6.0)):
        row = cookbook(kind, f0, q, fs, g)
        p = float(np.max(np.abs(np.roots([1.0, row[4], row[5]]))))
        n = 4 * math.log(10) / -math.log(p)
        print(f"  {kind} {f0:g} Hz, Q {q:g}{f', {g:+g} dB' if kind == 'peaking' else ''}: |p| = {p:.9f}, "
              f"n = {n:.0f} frames = {n / fs:.3f} s; 4 ln10 Q / (pi f0) = {4 * math.log(10) * q / (math.pi * f0):.3f} s")
    row = cookbook("notch", 50.0, 30.0, fs)
    for f in (50.0, 50.5, 49.5, 51.0, 55.0):
        _, h = signal.freqz(row[:3], row[3:], worN=[f], fs=fs)
        print(f"  notch 50 Hz, Q 30: |H({f:g} Hz)| = {abs(h[0]):.4g} = {20 * math.log10(max(abs(h[0]), 1e-300)):.2f} dB"
              f", noise after division times {1 / max(abs(h[0]), 1e-300):.4g}")
    print("Bandwidth of a cookbook notch, f0 / Q:", 50.0 / 30.0, "Hz at 50 Hz, Q 30")
    for taps, fs_ in ((255, 48000.0), (1023, 48000.0), (255, 192000.0), (1023, 192000.0)):
        print(f"FIR L = {taps} at {fs_:.0f} Hz: delay (L - 1) / (2 fs) = {1e3 * (taps - 1) / (2 * fs_):.3f} ms, "
              f"resolution 2 fs / L = {2 * fs_ / taps:.1f} Hz")
    print("Filter slot columns with 48 sections: 9 + 5 x 48 =", 9 + 5 * 48)


# ---- the pole-zero map ----------------------------------------------------------------------------------------------
PZ_FS = 48000.0


def pz_design():
    """Sections (rows b0 b1 b2 1 a1 a2) of the example: high-pass 20 Hz order 4, low-pass 20 kHz order 8 (Butterworth,
    as input_filter.design_side makes them), notch 50 Hz, Q 30 (as genfilter.cookbook)."""
    hp = signal.butter(4, 20.0, "highpass", fs=PZ_FS, output="sos")
    lp = signal.butter(8, 20000.0, "lowpass", fs=PZ_FS, output="sos")
    return np.vstack([hp, lp, cookbook("notch", 50.0, 30.0, PZ_FS)[None, :]])


def section_roots(sos):
    """Zeros and poles of every section, from its own numerator and denominator."""
    zeros, poles = [], []
    for row in sos:
        b = np.trim_zeros(row[:3], "b")
        a = np.trim_zeros(row[3:], "b")
        zeros.extend(np.roots(b) if len(b) > 1 else [])
        poles.extend(np.roots(a) if len(a) > 1 else [])
    return np.array(zeros, dtype=complex), np.array(poles, dtype=complex)


def to_s_hz(z, fs):
    """The s-plane point of a z-plane root, s = fs ln z, divided by 2 pi: hertz of decay rate and of frequency."""
    return fs * np.log(z.astype(complex)) / (2 * np.pi)


def polezero_figure():
    flow_style.configure()
    zeros, poles = section_roots(pz_design())
    fig = plt.figure(figsize=(3.0 + 3.0 + 1.9, 3.0), constrained_layout=True)
    ax_z, ax_s, notes = fig.subplots(1, 3, width_ratios=[3.0, 3.0, 1.9])
    notes.axis("off")
    zc, pc = COLORS["teal_accent"], COLORS["purple_accent"]
    t = np.linspace(0, 2 * np.pi, 721)
    ax_z.plot(np.cos(t), np.sin(t), color=COLORS["annotation"], linewidth=0.8, label="Unit circle (left),\nfrequency axis (right)")
    ax_z.plot(zeros.real, zeros.imag, "o", markersize=5, markerfacecolor="none", markeredgecolor=zc,
              markeredgewidth=1.0, linestyle="none", label="Zeros")
    ax_z.plot(poles.real, poles.imag, "x", markersize=5, color=pc, markeredgewidth=1.0, linestyle="none",
              label="Poles")
    ax_z.set_xlim(-1.15, 1.15)
    ax_z.set_ylim(-1.15, 1.15)
    ax_z.set_aspect("equal")
    ax_z.set_xlabel(r"Real part of $z$")
    ax_z.set_ylabel(r"Imaginary part of $z$")
    ax_z.set_title("z-plane", loc="left")
    zs, ps = to_s_hz(zeros, PZ_FS), to_s_hz(poles, PZ_FS)
    R = 70.0
    ax_s.axvline(0.0, color=COLORS["annotation"], linewidth=0.8)
    ax_s.plot(zs.real, zs.imag, "o", markersize=5, markerfacecolor="none", markeredgecolor=zc, markeredgewidth=1.0,
              linestyle="none")
    ax_s.plot(ps.real, ps.imag, "x", markersize=5, color=pc, markeredgewidth=1.0, linestyle="none")
    ax_s.set_xlim(-R, 0.5 * R)
    ax_s.set_ylim(-R, R)
    ax_s.set_aspect("equal")
    ax_s.set_xlabel(r"Real part of $s$, $\sigma / 2\pi$ (Hz)")
    ax_s.set_ylabel(r"Imaginary part of $s$, $\omega / 2\pi$ (Hz)")
    ax_s.set_title(r"s-plane, $s = f_s \ln z$", loc="left")
    n_origin = int(np.sum(np.abs(zs) < 1.0))
    ax_s.annotate(f"{n_origin} zeros", xy=(0.0, 0.0), xytext=(8.0, -14.0), textcoords="offset points",
                  color=COLORS["text"], arrowprops=dict(arrowstyle="-", color=COLORS["annotation"], lw=0.6))
    inside = int(np.sum(np.abs(ps) <= R) + np.sum(np.abs(zs) <= R))
    lines = [r"$f_s = 48$ kHz",
             "High-pass 20 Hz, order 4",
             "Low-pass 20 kHz, order 8",
             r"Notch 50 Hz, $Q = 30$",
             "",
             f"Right: {inside} of {len(ps) + len(zs)} roots",
             r"within 70 Hz; the low-pass's",
             r"lie near $f_s/2$, beyond it"]
    leg = notes.legend(*ax_z.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                       borderaxespad=0.0, borderpad=0.0)
    notes.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                   ha="left", va="top", linespacing=1.5)
    stem = FIG / "framework_infilt_polezero"
    fig.savefig(stem.with_suffix(".png"), dpi=600)
    fig.savefig(stem.with_suffix(".pdf"))
    plt.close(fig)
    print("Pole-zero example at 48 kHz:")
    for p_ in sorted(poles, key=lambda c: abs(c - 1)):
        if p_.imag >= 0:
            sh = to_s_hz(np.array([p_]), PZ_FS)[0]
            print(f"  pole |z| = {abs(p_):.9f}, 1 - |z| = {1 - abs(p_):.3e}, angle {np.angle(p_):.3e} rad, "
                  f"s/2pi = {sh.real:.3f} {sh.imag:+.3f}j Hz")
    for z_ in zeros:
        if z_.imag >= 0:
            sh = to_s_hz(np.array([z_]), PZ_FS)[0]
            print(f"  zero |z| = {abs(z_):.9f}, s/2pi = {sh.real:.3g} {sh.imag:+.6g}j Hz")


if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
    numbers()
    polezero_figure()
    print("saved framework_infilt_polezero")
    print("total problems:", total)
