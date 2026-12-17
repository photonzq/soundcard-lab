"""One-off patch, run once from stdin and kept here: fig_prefill_by_rate.py drew the unit as mathtext's italic mu
("$\\mu$s"); this writes an upright micro sign in Arial instead, in the axis label and in the notes panel. Running it
again finds nothing to replace and writes the file unchanged.

    python patch_micro_sign.py"""
from pathlib import Path

p = Path(__file__).resolve().parent / "fig_prefill_by_rate.py"
t = p.read_text(encoding="utf-8")
print(t.count('r"Time ($\\mu$s)"'), t.count('"One packet per 125 $\\\\mu$s; the",'))
t = t.replace('r"Time ($\\mu$s)"', '"Time (µs)"').replace('"One packet per 125 $\\\\mu$s; the",',
                                                               '"One packet per 125 µs; the",')
p.write_text(t, encoding="utf-8")
