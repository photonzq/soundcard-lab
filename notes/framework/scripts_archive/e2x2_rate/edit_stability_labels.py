"""lockin_gain_stability.py for a second record (framework_plan.md, Section 67): the figures' input labels and the
setup note come from lab1, lab2 and setup (the first record's when no setup note is given), and the phase over the
whole record becomes a fourth figure, framework_lockin_stab_phase, with the size of a two-packet slip in its notes.
Each anchor must occur exactly once; the file's line endings are kept. Argument: the repository root.

    python edit_stability_labels.py <repository root>"""
import sys
from pathlib import Path

PATH = Path(sys.argv[1]).resolve() / "notes" / "framework" / "scripts_archive" / "lockin_gain_stability.py"

PHASE_FIGURE = '''    export(fig, "framework_lockin_stab_adev")

    # ---- the phase over the whole record -----------------------------------------------------------------------------
    fig = plt.figure(figsize=(4.2 + 2.0, 3.24), constrained_layout=True)
    ax, nax = fig.subplots(1, 2, width_ratios=[4.2, 2.0])
    nax.axis("off")
    q1, = ax.plot(tr, TH[1] * 1e6, color=C1, lw=LW, label=lab1)
    q2, = ax.plot(tr, TH[2] * 1e6, color=C2, lw=LW, label=lab2)
    q3, = ax.plot(tr, (TH[1] - TH[2]) * 1e6, color=CR, lw=LW, label="Difference, input 1 - input 2")
    ax.set_xlim(0, span_s)
    ax.set_xlabel(r"Time from the start of the record, $t$ (s)")
    ax.set_ylabel(r"Phase of the demodulator, $\\theta$ ($\\mu$rad)")
    nsteps = sum(len(v) for v in phase_steps.values())
    shown = max(np.ptp(TH[1]), np.ptp(TH[2]), np.ptp(TH[1] - TH[2]))
    add_notes(nax, [q1, q2, q3], [q1.get_label(), q2.get_label(), q3.get_label()], setup + [
        "Lasting phase steps: " + ("none" if nsteps == 0 else str(nsteps)),
        f"A slip of two USB packets ({n_slip:.0f} frames)",
        f"would step the phase by {math.degrees(slip):+.0f}" + r"$^\\circ$,",
        fmt_scientific(abs(slip) / shown) + " times the span shown"])
    export(fig, "framework_lockin_stab_phase")
'''

FMT = '''def fmt_scientific(val, precision=1):
    """A number as $a \\\\times 10^{b}$ (the plotting note's notation)."""
    exponent = int(np.floor(np.log10(abs(val)))) if val != 0 else 0
    coeff = val / (10 ** exponent)
    return rf"${coeff:.{precision}f} \\times 10^{{{exponent}}}$"


SUFFIX = ""
'''

PAIRS = [
    ('    l1, = ax.plot(tr, Y[1] * 1e6, color=C1, lw=LW, label="Input 1 (left channel)")\n'
     '    l2, = ax.plot(tr, Y[2] * 1e6, color=C2, lw=LW, label="Input 2 (right channel)")\n',
     '    l1, = ax.plot(tr, Y[1] * 1e6, color=C1, lw=LW, label=lab1)\n'
     '    l2, = ax.plot(tr, Y[2] * 1e6, color=C2, lw=LW, label=lab2)\n'),
    ('        "Topping E2x2: headphone output", "to the instrument inputs, 1 kHz",\n', '        *setup,\n'),
    ('    pa, = axs[2].plot(tw, p1w * 1e6, color=C1, lw=LW, label="Input 1 (left channel)")\n'
     '    pb, = axs[2].plot(tw, p2w * 1e6, color=C2, lw=LW, label="Input 2 (right channel)")\n',
     '    pa, = axs[2].plot(tw, p1w * 1e6, color=C1, lw=LW, label=lab1)\n'
     '    pb, = axs[2].plot(tw, p2w * 1e6, color=C2, lw=LW, label=lab2)\n'),
    ('              ["Input 1 (left channel)", "Input 2 (right channel)", "Ratio (level), difference (phase)",',
     '              [lab1, lab2, "Ratio (level), difference (phase)",'),
    ('    export(fig, "framework_lockin_stab_adev")\n', PHASE_FIGURE),
    ('SUFFIX = ""\n', FMT),
]


def main():
    raw = PATH.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    for old, new in PAIRS:
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"anchor found {n} times: {old[:60]!r}")
        t = t.replace(old, new)
    PATH.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(f"{PATH.name}: {len(PAIRS)} edits")


if __name__ == "__main__":
    main()
