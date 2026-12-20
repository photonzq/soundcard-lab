"""One-off, run once from standard input while drawing Figure 348 (fig_duplex_thread.py), kept as run: narrower endpoint
boxes for a wider gap, and the labels "newest value, no hand-off", "waits for it" and "writes the next period" moved
off the boxes' borders. Already in fig_duplex_thread.py; running this again refuses, since its anchors are gone.

    python layout_fix_duplex.py"""
from pathlib import Path

p = Path(__file__).resolve().parent / "fig_duplex_thread.py"
s = p.read_text(encoding="utf-8")
reps = [
    ('box(ax, 0.1, 3.55, 2.7, 1.75, "Capture endpoint"', 'box(ax, 0.1, 3.55, 2.45, 1.75, "Capture endpoint"'),
    ('box(ax, 0.1, 0.45, 2.7, 1.75, "Render endpoint"', 'box(ax, 0.1, 0.45, 2.45, 1.75, "Render endpoint"'),
    ('ax.text(1.45, 2.88, "Phase between the two', 'ax.text(1.325, 2.88, "Phase between the two'),
    ('"the newest value,\\nno hand-off", lpos=(5.75, 2.42), ha="right")', '"newest value,\\nno hand-off", lpos=(5.97, 2.42), ha="left")'),
    ('arrow(ax, (2.8, 4.45), (4.45, 4.0), C["cool"], "waits for it,\\nreads it", lpos=(3.5, 4.52))',
     'arrow(ax, (2.55, 4.45), (4.45, 4.0), C["cool"], "waits for it,\\nreads it", lpos=(3.5, 4.52))'),
    ('arrow(ax, (4.45, 1.45), (2.8, 1.3), C["warm"], "writes the next\\nperiod", lpos=(3.45, 1.52))',
     'arrow(ax, (4.45, 1.45), (2.55, 1.3), C["warm"], "writes the next\\nperiod", lpos=(3.5, 1.52))'),
]
for a, b in reps:
    n = s.count(a)
    if n != 1:
        raise SystemExit(f"anchor found {n} times: {a[:60]!r}")
    s = s.replace(a, b)
p.write_text(s, encoding="utf-8")
print("patched")
