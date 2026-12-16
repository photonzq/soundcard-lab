"""The Lock-in page's Filter information text (frontend/web/lockin.html, #li-filter-help) written again, the user's
request: every symbol tied to the control that sets it (n the poles chosen in Filter, tau the Time constant, m Periods
averaged, h the Harmonic, f_r the reference's frequency, K Means before each output, D from the output rate), the
sample index written i so that n stays the number of poles, "LP" said in words, and the synchronous mean's leak at
harmonics added (framework_plan.md, Section 82.5, Table 186; case B's first case of Section 82.6, the user's choice).
The other facts of the old text are kept: the sections' update, the mean, its zeros at 2 h f_r, the K means over D
frames, the least output rate, the one-sided noise bandwidth with its display equation, the scatter of X and Y and the
settling. The math is converted with latex2mathml, the form the page's other math has. Refuses unless the text's span
occurs once and the new text is not there yet. Run once from this folder: python lockin_filter_tip.py
"""
import re
from pathlib import Path

from latex2mathml.converter import convert

PAGE = Path(__file__).resolve().parents[4] / "frontend" / "web" / "lockin.html"
SPAN = re.compile(r'(<span id="li-filter-help" class="info-pop info-math" popover="manual">)(.*?)(</span></label>)',
                  re.S)

TEXT = (
    r"The low-pass filter after the multiplication by the reference is chosen in Filter. With 1 to 4 poles it is $n$ "
    r"equal first-order sections, $n$ the number of poles, each $z \leftarrow z + \alpha(u - z)$ with "
    r"$\alpha = 1 - e^{-1/(f_s\tau)}$, $\tau$ the Time constant and $f_s$ the input's sample rate. The Synchronous mean "
    r"is $y[i] = \frac{1}{L}\sum_{j=0}^{L-1} u[i-j]$ over $L = \mathrm{round}(m f_s/(h f_r))$ frames, $m$ periods of "
    r"the demodulation frequency $h f_r$: $m$ is Periods averaged, $h$ the Harmonic and $f_r$ the reference's frequency "
    r"(the Fixed oscillator's Frequency, or the generator tone's or the PLL's). Its zeros fall on the multiples of "
    r"$h f_r/m$, among them $2 h f_r$. At a Harmonic $h \geq 2$ the fundamental lands at $(h \pm 1) f_r$ after the "
    r"multiplication and falls on those zeros only when Periods averaged is a multiple of $h$, a whole number of the "
    r"reference's periods; otherwise it leaks through, about half of it for $h = 2$ and $m = 1$. For harmonics use the "
    r"poles, or a mean over many whole periods of the reference. Each output is then $K$ means over the $D$ frames "
    r"before it, $K$ being Means before each output and $D$ the frames per output, $f_s$ divided by the output rate "
    r"(Output rate). The output rate is at least the rate at which the filter is 40 dB down at half of it: "
    r"$\sqrt{100^{2/n} - 1}/(\pi\tau)$ for the poles, $2/T$ for a mean over $T = L/f_s$. The noise bandwidth is "
    r"one-sided, $$B = \int_0^{f_s/2} |H(f)|^2\, df,$$ $\Gamma(n - \tfrac{1}{2})/(4\sqrt{\pi}\,\Gamma(n)\,\tau)$ for "
    r"the poles alone ($1/(4\tau)$ for one pole) and $1/(2T)$ for the mean, a little less with the means. White input "
    r"noise of one-sided density $G$ (FS²/Hz) scatters X and Y each by $\sqrt{G B}$. The settling time is that of the "
    r"whole chain to 99 % of a step: $4.6\tau$ for one pole and $10.0\tau$ for four, before the means."
)


def with_mathml(text):
    """$$...$$ as display math, then $...$ as inline math, both by latex2mathml."""
    text = re.sub(r"\$\$([^$]+)\$\$", lambda m: convert(m.group(1), display="block"), text)
    return re.sub(r"\$([^$]+)\$", lambda m: convert(m.group(1)), text)


def main():
    raw = PAGE.read_bytes().decode("utf-8")
    found = SPAN.findall(raw)
    if len(found) != 1:
        raise SystemExit(f"the Filter text's span found {len(found)} times, expected 1: nothing changed")
    if "Periods averaged is a multiple" in raw:
        raise SystemExit("the new text is there already: nothing changed")
    new = SPAN.sub(lambda m: m.group(1) + with_mathml(TEXT) + m.group(3), raw, count=1)
    PAGE.write_bytes(new.encode("utf-8"))
    print(f"{PAGE.name}: the Filter information text written again ({len(new) - len(raw):+d} characters)")


if __name__ == "__main__":
    main()
