"""A one-off edit of fig_ratio_designs.py, first run inline (kept as the record): the diagrams' common grid made a
function with as many legend rows as each legend needs (four for the diagrams with seven entries, which crowded the
blocks with three), and the arrows that leave or enter a block two rows tall, or a limit box two columns wide, given
the exact side fractions of the rows' or columns' centres, so that they run straight instead of jogging (seen on the
first drawings). Run once from this folder; it refuses a second run.
"""
from pathlib import Path

p = Path("fig_ratio_designs.py")
t = p.read_text(encoding="utf-8")
old_grid = 'GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=3, legend_ncol=2, top_extra=0.06)\n'
new_grid = ('CELL_W, CELL_H, GAP_X, GAP_Y = 1.08, 0.86, 0.34, 0.46\n'
            '# the side fractions of a block two rows tall at the two rows\' centres, so that arrows run straight\n'
            'TALL = 2 * CELL_H + GAP_Y\n'
            'UPPER, LOWER = (TALL - CELL_H / 2) / TALL, (CELL_H / 2) / TALL\n'
            '# the top side of a block two columns wide at the centre of its first and of its second column\n'
            'WIDE = 2 * CELL_W + GAP_X\n'
            'LEFT_COL, RIGHT_COL = (CELL_W / 2) / WIDE, (CELL_W + GAP_X + CELL_W / 2) / WIDE\n\n\n'
            'def grid(legend_rows):\n'
            '    """The diagrams\' common grid, with as many legend rows as the legend\'s two columns need."""\n'
            '    return dict(cell_w=CELL_W, cell_h=CELL_H, gap_x=GAP_X, gap_y=GAP_Y, legend_rows=legend_rows, legend_ncol=2,\n'
            '                top_extra=0.06)\n')
assert t.count(old_grid) == 1, "already edited"
t = t.replace(old_grid, new_grid)
rows = {"segments": 3, "whole": 3, "existing": 4, "gateway": 4, "third": 2, "setting": 2, "replace": 3}
for name, n in rows.items():
    i = t.index(f"def {name}():\n")
    j = t.index("**GRID)", i)
    t = t[:j] + f"**grid({n}))" + t[j + len("**GRID)"):]
for a, b in [("fa=0.75)", "fa=UPPER)"), ("fa=0.25)", "fa=LOWER)"), ("fb=0.75)", "fb=UPPER)"), ("fb=0.25)", "fb=LOWER)"),
             ("fa=0.75, kind", "fa=UPPER, kind"), ("fa=0.25, kind", "fa=LOWER, kind")]:
    t = t.replace(a, b)
# (these two found nothing: the links were written "fb=0.75, kind=" and "fb=0.25, kind=", which the replacements
# above do not match; the two lines were then set to RIGHT_COL and LEFT_COL by hand)
t = t.replace('d.link("gw", "lim", sa="b", sb="t", fb=UPPER, kind="control")',
              'd.link("gw", "lim", sa="b", sb="t", fb=RIGHT_COL, kind="control")')
t = t.replace('d.link("page", "lim", sa="b", sb="t", fb=LOWER, kind="control")',
              'd.link("page", "lim", sa="b", sb="t", fb=LEFT_COL, kind="control")')
p.write_text(t, encoding="utf-8")
print("GRID left:", t.count("GRID"), "| UPPER uses:", t.count("UPPER"), "| LOWER uses:", t.count("LOWER"))
