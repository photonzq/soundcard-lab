"""interfaces.md after the coherence's definition went into information bubbles: the FRA result's coherence row is
defined with its equations, and Section 9.3 says that a bubble may hold equations in MathML. Run once; it stops at
the first anchor that is not found exactly once.

    python edit_docs_coherence_info.py <repository root>
"""
import sys
from pathlib import Path

P = Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"
s = P.read_text(encoding="utf-8").replace("\r\n", "\n")


def sub(a, b):
    global s
    assert s.count(a) == 1, (a[:70], s.count(a))
    s = s.replace(a, b)


sub('''H2 phase and coherence. In two-channel mode the first gain and phase are H1. A missing value is NaN in the mapping
and `null` in the JSON.''', '''H2 phase and coherence. In two-channel mode the first gain and phase are H1. A missing value is NaN in the mapping
and `null` in the JSON.

The coherence is the magnitude-squared coherence of the stepped sine with two inputs (`fra_stepped_pair` in
`engine/src/fra.cpp`). At each test frequency $f$ the step's measuring window is cut into $M = 4$ equal segments; in
segment $m$ each input is fitted, with Hann weights, to $A \\sin(\\varphi(n) + \\theta)$ with $\\varphi$ the exact phase
of the test tone, giving the complex amplitudes $X_m = A_{x,m} e^{i\\theta_{x,m}}$ of the reference input and $Y_m$ of
the response input. From

$$
G_{xx} = \\sum_{m=1}^{M} |X_m|^2, \\qquad G_{yy} = \\sum_{m=1}^{M} |Y_m|^2, \\qquad G_{xy} = \\sum_{m=1}^{M} X_m^* Y_m
$$

the result holds

$$
\\gamma^2(f) = \\frac{|G_{xy}|^2}{G_{xx}\\,G_{yy}} = \\frac{H_1}{H_2}, \\qquad H_1 = \\frac{G_{xy}}{G_{xx}}, \\qquad
H_2 = \\frac{G_{yy}}{G_{xy}^*},
$$

between 0 and 1, and 1 when $Y_m = H X_m$ in every segment. With $M = 4$ the estimate is biased upwards: two unrelated
signals give $\\gamma^2 \\approx 1/M = 0.25$ on average. The impedance page's $\\gamma^2$ is the same quantity, with input
U1 as the reference and U2 as the response. Both pages give this definition, with the equations, in an information
bubble (the FRA page's Coherence panel, the impedance page's table at the cursor).''')
sub('''   `header.js`, which every page loads, gives the icons their behaviour. A page whose script writes a bubble's text
   hides the icon while there is none (`<bubble id>-i`).''', '''   `header.js`, which every page loads, gives the icons their behaviour. A page whose script writes a bubble's text
   hides the icon while there is none (`<bubble id>-i`). A bubble may hold equations in MathML, which the browser
   renders itself, with no library; such a bubble is a `<div>` beside the heading, with the classes `info-pop
   info-math` (460 px wide at most, the block equations spaced).''')
P.write_text(s, encoding="utf-8", newline="\n")
print("done")
