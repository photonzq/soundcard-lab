"""Two inline formulas of plan Section 64 crossed a line break: the group delay about the centre becomes a display
equation, and the roots' form [Re, Im] stays on one line. Applied to section64.md and to framework_plan.md. Run once
from the repository's root."""
from pathlib import Path

PAIRS = [
    ("""which the gateway evaluates about the centre, $\\tau = c + \\mathrm{Re}\\big(\\sum_n (n-c)\\, h[n]\\, e^{-i\\omega(n-c)} /
S\\big)$, so that the two sums do not grow with $n$. Where $\\lvert S \\rvert$ falls within $10^{-9}$ of
$\\sum_n \\lvert h[n] \\rvert$ (a zero of the FIR on the plot's grid),""",
     """which the gateway evaluates about the centre, so that the two sums do not grow with $n$:

$$
\\tau(\\omega) = c + \\mathrm{Re}\\, \\frac{\\sum_{n} (n-c)\\, h[n]\\, e^{-i\\omega (n-c)}}{S(\\omega)} .
$$

Where $\\lvert S \\rvert$ falls within $10^{-9}$ of $\\sum_n \\lvert h[n] \\rvert$ (a zero of the FIR on the plot's grid),"""),
    ("""`sos` as rows $b_0\\, b_1\\, b_2\\, a_0\\, a_1\\, a_2$ as SciPy and MATLAB write them, `zeros` and `poles` as $[\\mathrm{Re},
\\mathrm{Im}]$, or `fir`.""",
     """`sos` as rows $b_0\\, b_1\\, b_2\\, a_0\\, a_1\\, a_2$ as SciPy and MATLAB write them, `zeros` and `poles` as
$[\\mathrm{Re}, \\mathrm{Im}]$, or `fir`."""),
]
for rel in ["notes/framework/scripts_archive/fir_import/section64.md", "notes/framework/framework_plan.md"]:
    p = Path(rel)
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for a, b in PAIRS:
        assert s.count(a) == 1, (rel, a[:60])
        s = s.replace(a, b)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)
