"""The FRA page's texts for H_r (framework_plan.md, Section 175.7), as built: an item in the information bubble of the
stepped sine with two inputs, after H1's and H2's; H_r named in the 1k Norm bubble, which divides it by its own value
at 1 kHz as it does H1 and H2; and H_r in the page's (hidden) legend of the estimators, with its style in fra.css.
The formulas are MathML from latex2mathml 3.81.1, as the page's other formulas are. Each anchor must be found exactly
once; a second run stops at the first anchor already replaced.

The worked case in the item: noise on the reference with a signal-to-noise ratio S = 1 (0 dB) in a segment of the
four makes H1 read low by 1 / (1 + 1/S) = 0.5, 20 log10(0.5) = -6.0 dB (Herlufsen, Eq. (4.16), p. 31), and H_r by
1 - e^(-S_W) with S_W = 4 S = 4 over the whole window (four segments' frames, so a quarter of the fit's noise
variance), 1 - e^-4 = 0.9817, 20 log10(0.9817) = -0.16 dB (plan Eq. 574).

Run from the repository's root:
    python notes/framework/scripts_archive/hr_estimator/edit_fra_page_hr.py
"""
import math
from pathlib import Path

import latex2mathml.converter as l2m

HTML = Path("frontend/web/fra.html")
CSS = Path("frontend/web/fra.css")


def m(tex):
    return l2m.convert(tex)


h1_low = 20.0 * math.log10(1.0 / (1.0 + 1.0 / 1.0))
hr_low = 20.0 * math.log10(1.0 - math.exp(-4.0))
assert f"{h1_low:.1f}" == "-6.0" and f"{hr_low:.2f}" == "-0.16", (h1_low, hr_low)

ITEM_ANCHOR = "agree where the coherence is 1.</span>"
ITEM = (
    ITEM_ANCHOR
    + '<span class="info-item">• ' + m(r"H_\mathrm{r}")
    + " (dotted, hollow squares) is the ratio of the two inputs' fundamentals, each fitted over the whole window at "
    "once with its harmonics and an offset: " + m(r"H_\mathrm{r} = Y/X") + ". It scatters as " + m("H_1") + " and "
    + m("H_2") + " do. Noise on the reference makes " + m("H_1") + " read low by the factor " + m("1/(1 + 1/S)") + ", "
    + m("S") + " the reference's signal-to-noise ratio in a segment, and " + m(r"H_\mathrm{r}") + " by "
    + m(r"1 - e^{-S_\mathrm{W}}") + ", " + m(r"S_\mathrm{W}") + " that ratio over the whole window, about "
    + m("4S") + ": at " + m("S = 1") + " (0 dB) " + m("H_1") + " reads 6.0 dB low and " + m(r"H_\mathrm{r}")
    + " 0.16 dB low.</span>"
)
NORM_OLD = "Normalized, the gain of H1 (and of H2 with a reference input) is divided"
NORM_NEW = "Normalized, the gain of H1 (and of H2 and Hr with a reference input) is divided"
LEGEND_OLD = ">H2 estimator</span>"
LEGEND_NEW = (LEGEND_OLD + ' <span class="fra-hr" title="Hr = Y / X: the two inputs\' fundamentals, each fitted over the '
              'whole window with its harmonics and an offset">Hr estimator</span>')
CSS_OLD = ".fra-h2 { color: var(--ch2); font-weight: 600; margin-left: 8px; }"
CSS_NEW = CSS_OLD + "\n.fra-hr { color: var(--ch3); font-weight: 600; margin-left: 8px; }"


def replace_once(path, old, new):
    raw = path.read_bytes().decode("utf-8")
    if raw.count(old) != 1:
        raise SystemExit(f"{path}: anchor found {raw.count(old)} times: {old[:60]!r}")
    # a new line in `new` takes the file's own line ending (a Windows checkout has CRLF)
    if "\r\n" in raw:
        new = new.replace("\r\n", "\n").replace("\n", "\r\n")
    path.write_bytes(raw.replace(old, new).encode("utf-8"))


replace_once(HTML, ITEM_ANCHOR, ITEM)
replace_once(HTML, NORM_OLD, NORM_NEW)
replace_once(HTML, LEGEND_OLD, LEGEND_NEW)
replace_once(CSS, CSS_OLD, CSS_NEW)
print("edited fra.html (bubble item, 1k Norm, legend) and fra.css")
