"""One-off layout fix of fig_asio_plan.py, run once from stdin and kept here: wider gaps between the boxes and shorter
arrow labels in Figures 344 to 346, after the first renders showed labels crossing the boxes' edges. Each replacement
must occur once; run again, it stops at the first one, which no longer occurs.

    python layout_fix_fig.py"""
from pathlib import Path

p = Path(__file__).resolve().parent / "fig_asio_plan.py"
t = p.read_text(encoding="utf-8")
rep = [
    ('box(ax, 7.9, 3.5, 2.6, 1.5, "ASIO driver"', 'box(ax, 8.5, 3.5, 2.6, 1.5, "ASIO driver"'),
    ('arrow(ax, (6.57, 4.55), (7.88, 4.55), C["primary"], "load, start,\\nstop, settings", (7.22, 4.6))',
     'arrow(ax, (6.57, 4.55), (8.48, 4.55), C["primary"], "load, start, stop,\\nsettings window", (7.52, 4.6))'),
    ('arrow(ax, (7.88, 3.75), (6.57, 3.75), C["purple"], "reset\\nrequest", (7.22, 3.2))',
     'arrow(ax, (8.48, 3.75), (6.57, 3.75), C["purple"], "reset\\nrequest", (7.52, 3.2))'),
    ('arrow(ax, (9.2, 3.48), (6.57, 1.75), C["purple"], "a callback\\nevery half", (8.35, 2.15), ha="left")',
     'arrow(ax, (9.8, 3.48), (6.57, 1.75), C["purple"], "a callback\\nevery half", (8.75, 2.15), ha="left")'),
    ('xs = [0.1, 3.0, 5.9, 8.8]\n    w, h, y = 2.2, 1.25, 1.55', 'xs = [0.1, 3.1, 6.1, 9.1]\n    w, h, y = 2.0, 1.25, 1.55'),
    ('fwd = ["load and\\ninitialise", "create\\nbuffers", "start"]', 'fwd = ["load", "create", "start"]'),
    ('arrow(ax, (6.85, 3.53), (6.85, 2.82), C["warm"], "if the driver\\noffers one", (7.0, 3.05), ha="left")',
     'arrow(ax, (6.85, 3.53), (6.85, 2.82), C["warm"], "one size", (6.95, 3.05), ha="left")'),
    ('arrow(ax, (8.02, 2.1), (8.02, 3.53), C["purple"], "reset request:\\nloaded again", (8.12, 2.6), ha="left", '
     'rad=-0.6)',
     'arrow(ax, (8.02, 2.1), (8.02, 3.53), C["purple"], "reset request:\\nloaded again", (8.6, 2.55), ha="left", '
     'rad=0.6)'),
]
for a, b in rep:
    n = t.count(a)
    print(n, a[:50])
    assert n == 1
    t = t.replace(a, b)
p.write_text(t, encoding="utf-8")
