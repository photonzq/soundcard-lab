"""One-off, run twice from standard input while drawing Figure 347 (fig_fast_path_timing.py), kept as run: the first
patch moved the time axis below the latency labels and rerouted the late thread's arrow; the second ended that arrow
on the side of callback k+2's box. Both are already in fig_fast_path_timing.py; running this again refuses, since its
anchors are gone.

    python layout_fix_timing.py"""
from pathlib import Path

p = Path(__file__).resolve().parent / "fig_fast_path_timing.py"

# first patch
s = p.read_text(encoding="utf-8")
reps = [
    ('    ax.plot([-0.30, N_HALVES - 0.25], [0.0, 0.0], color=C["axes"], linewidth=0.8)\n    for i in range(N_HALVES):\n        ax.plot([i, i], [0.0, 0.07], color=C["axes"], linewidth=0.8)\n        ax.text(i, -0.06, ',
     '    ax.plot([-0.30, N_HALVES - 0.25], [Y_AX, Y_AX], color=C["axes"], linewidth=0.8)\n    for i in range(N_HALVES):\n        ax.plot([i, i], [Y_AX, Y_AX + 0.07], color=C["axes"], linewidth=0.8)\n        ax.text(i, Y_AX - 0.06, '),
    ('Y_CB, Y_WK, Y_OUT, Y_IN = 2.50, 1.80, 1.10, 0.45  # lane centres\n',
     'Y_CB, Y_WK, Y_OUT, Y_IN = 2.50, 1.80, 1.10, 0.45  # lane centres\nY_AX = -0.16  # the time axis\n'),
    ('    span(ax, 0.0, 2.0, -0.55, ', '    span(ax, 0.0, 2.0, -0.72, '),
    ('    span(ax, 0.0, 3.0, -0.55, ', '    span(ax, 0.0, 3.0, -0.72, '),
    ('        ax.set_ylim(-0.95, 3.30)', '        ax.set_ylim(-1.12, 3.30)'),
    ('    arrow(ax, (0.95, Y_WK - 0.05), (2.0 + CB_W * 0.25, Y_CB - CB_H / 2), C["annotation"], ls=(0, (3, 2)),\n          rad=0.45)\n    ax.text(1.62, Y_WK - 0.03, ',
     '    arrow(ax, (0.95, Y_WK), (2.0 + CB_W / 2, Y_CB - CB_H / 2), C["annotation"], ls=(0, (3, 2)), rad=-0.12)\n    ax.text(1.50, Y_WK - 0.04, '),
]
for a, b in reps:
    n = s.count(a)
    if n != 1:
        raise SystemExit(f"anchor found {n} times: {a[:60]!r}")
    s = s.replace(a, b)
p.write_text(s, encoding="utf-8")
print("patched")

# second patch
s = p.read_text(encoding="utf-8")
a = '    arrow(ax, (0.95, Y_WK), (2.0 + CB_W / 2, Y_CB - CB_H / 2), C["annotation"], ls=(0, (3, 2)), rad=-0.12)\n'
b = '    arrow(ax, (0.95, Y_WK), (2.0, Y_CB - 0.08), C["annotation"], ls=(0, (3, 2)), rad=-0.15)\n'
assert s.count(a) == 1, s.count(a)
p.write_text(s.replace(a, b), encoding="utf-8")
print("patched")
