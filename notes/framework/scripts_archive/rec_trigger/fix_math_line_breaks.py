"""Two inline formulas broken across a line, which Markdown previewers do not take as math: recording.md Section 7.4
(the output's first frame with Delta) and interfaces.md Section 15.6 (the crossing before the end). Argument: the
repository root."""
import sys
from pathlib import Path
root = Path(sys.argv[1])
def edit(rel, a, b):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    assert s.count(a) == 1, (rel, a[:60])
    p.write_text(s.replace(a, b), encoding="utf-8", newline="\n")
edit("notes/framework/recording.md",
     """  ($n_\\mathrm{in} = n_\\mathrm{out} + \\Delta$). (1) The output's files start at $\\lfloor t_1 - \\Delta \\rfloor -
  n_\\mathrm{pre}$, with $\\Delta$ measured: frame-exact.""",
     """  ($n_\\mathrm{in} = n_\\mathrm{out} + \\Delta$). (1) The output's files start at
  $\\lfloor t_1 - \\Delta \\rfloor - n_\\mathrm{pre}$, with $\\Delta$ measured: frame-exact.""")
edit("notes/framework/interfaces.md",
     """since a crossing between frames $i_\\mathrm{end} -
1$ and $i_\\mathrm{end}$ is found only once frame $i_\\mathrm{end}$ is scanned.""",
     """since a crossing between frames
$i_\\mathrm{end} - 1$ and $i_\\mathrm{end}$ is found only once frame $i_\\mathrm{end}$ is scanned.""")
print("ok")
