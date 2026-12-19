"""Rewraps one line of plan Section 95.9 that ran past 120 characters, in the plan and in section95_9.md.
Argument: the repository root."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
old = ("$X[k] = \\tfrac{A}{2}\\, e^{\\mathrm{i}\\varphi}\\, W(k - \\nu)$, where "
       "$W(\\kappa) = \\sum_m w[m]\\, e^{-\\mathrm{i} 2\\pi \\kappa m / n}$\nis the window's transform and $W(0) = S_1$.")
new = ("$X[k] = \\tfrac{A}{2}\\, e^{\\mathrm{i}\\varphi}\\, W(k - \\nu)$, where\n"
       "$W(\\kappa) = \\sum_m w[m]\\, e^{-\\mathrm{i} 2\\pi \\kappa m / n}$ is the window's transform and $W(0) = S_1$.")
for p in (root / "notes/framework/framework_plan.md",
          root / "notes/framework/scripts_archive/cal_read_window/section95_9.md"):
    t = p.read_text(encoding="utf-8")
    assert t.count(old) == 1, p
    p.write_text(t.replace(old, new), encoding="utf-8")
print("rewrapped")
