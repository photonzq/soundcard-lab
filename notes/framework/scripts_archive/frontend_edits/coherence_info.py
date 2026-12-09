"""The coherence's definition, with its equations in MathML (the browser's own rendering), in information bubbles:
the FRA page's Coherence panel and the impedance page's "At the cursor" table, whose gamma^2 is the same quantity
(engine/src/fra.cpp, fra_stepped_pair). style.css gets the bubble's block equations; interfaces.md was edited directly.
Run once on the state before the change; it stops at the first anchor that is not found exactly once.

    python coherence_info.py <repository root>
"""
import sys
from pathlib import Path

WEB = Path(sys.argv[1]) / "frontend" / "web"


def patch(name, pairs):
    p = WEB / name
    s = p.read_text(encoding="utf-8").replace("\r\n", "\n")
    for a, b in pairs:
        assert s.count(a) == 1, (name, a[:70], s.count(a))
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8", newline="\n")


def msub(base, sub):
    return f"<msub><mi>{base}</mi><mi>{sub}</mi></msub>"


SUM = ('<munderover><mo>&#x2211;</mo><mrow><mi>m</mi><mo>=</mo><mn>1</mn></mrow><mi>M</mi></munderover>')
X_M, Y_M = msub("X", "m"), msub("Y", "m")
GXX, GYY, GXY = (f"<msub><mi>G</mi><mi>{s}</mi></msub>" for s in ("xx", "yy", "xy"))
GXY_CONJ = "<msubsup><mi>G</mi><mi>xy</mi><mo>*</mo></msubsup>"
ABS2 = lambda e: f"<msup><mrow><mo>|</mo>{e}<mo>|</mo></mrow><mn>2</mn></msup>"  # noqa: E731
GAMMA2 = "<msup><mi>&#x3B3;</mi><mn>2</mn></msup>"
H1, H2 = (f"<msub><mi>H</mi><mn>{k}</mn></msub>" for k in (1, 2))

EQUATIONS = (
    '<math display="block"><mrow>'
    f"{GXX}<mo>=</mo>{SUM}{ABS2(X_M)}<mo>,</mo><mspace width='1em'/>"
    f"{GYY}<mo>=</mo>{SUM}{ABS2(Y_M)}<mo>,</mo><mspace width='1em'/>"
    f"{GXY}<mo>=</mo>{SUM}<msubsup><mi>X</mi><mi>m</mi><mo>*</mo></msubsup>{Y_M}"
    "</mrow></math>"
    '<math display="block"><mrow>'
    f"{GAMMA2}<mo stretchy='false'>(</mo><mi>f</mi><mo stretchy='false'>)</mo><mo>=</mo>"
    f"<mfrac>{ABS2(GXY)}<mrow>{GXX}<mspace width='0.2em'/>{GYY}</mrow></mfrac>"
    f"<mo>=</mo><mfrac>{H1}{H2}</mfrac><mo>,</mo><mspace width='1em'/>"
    f"{H1}<mo>=</mo><mfrac>{GXY}{GXX}</mfrac><mo>,</mo><mspace width='1em'/>"
    f"{H2}<mo>=</mo><mfrac>{GYY}{GXY_CONJ}</mfrac>"
    "</mrow></math>"
)


def bubble(pid, who, after):
    """The bubble: a div that is a manual popover (in a plot heading, outside any heading element)."""
    return (f'<div id="{pid}" class="info-pop info-math" popover="manual">The magnitude-squared coherence '
            f"{GAMMA2.join(['<math>', '</math>'])} at each test frequency <math><mi>f</mi></math>, from the stepped "
            f"sine. The step's measuring window is cut into <math><mi>M</mi><mo>=</mo><mn>4</mn></math> equal "
            f"segments. In segment <math><mi>m</mi></math> the engine fits each input, with Hann weights, to "
            f"<math><mi>A</mi><mspace width='0.17em'/><mi>sin</mi><mo stretchy='false'>(</mo><mi>&#x3C6;</mi>"
            f"<mo stretchy='false'>(</mo><mi>n</mi><mo stretchy='false'>)</mo><mo>+</mo><mi>&#x3B8;</mi>"
            f"<mo stretchy='false'>)</mo></math>, with <math><mi>&#x3C6;</mi></math> the exact phase of the test "
            f"tone, and takes the complex amplitude <math><mi>A</mi><msup><mi>e</mi><mrow><mi>i</mi>"
            f"<mi>&#x3B8;</mi></mrow></msup></math>: <math>{X_M}</math> for {who}. From the sums over the "
            f"segments{EQUATIONS}"
            f"it lies between 0 and 1 (the Cauchy&#x2013;Schwarz inequality). It is 1 when "
            f"<math>{Y_M}<mo>=</mo><mi>H</mi>{X_M}</math> in every segment, a fixed linear response; noise on "
            f"either input, distortion or a drift within the step lowers it. With only four segments the estimate "
            f"is biased upwards: two unrelated signals give <math>{GAMMA2}<mo>&#x2248;</mo><mn>1</mn><mo>/</mo>"
            f"<mi>M</mi><mo>=</mo><mn>0.25</mn></math> on average, so only values well above 0.25 show a "
            f"relation.{after}</div>")


ICON = ('<button type="button" class="info" id="{0}-i" data-info="{0}" aria-label="Information">&#xE946;</button>')

patch("fra.html", [(
    '<div class="plot-head"><h2>Coherence</h2><span id="fra-coherence-cursor" class="small value"></span></div>',
    '<div class="plot-head"><h2>Coherence</h2>' + ICON.format("fra-coherence-help")
    + bubble("fra-coherence-help", "the reference input and <math>" + Y_M + "</math> for the response input",
             " It is shown with two inputs only, since it needs the reference input's own amplitudes.")
    + '<span id="fra-coherence-cursor" class="small value"></span></div>')])

patch("impedance.html", [(
    '<div class="plot-head"><h2>At the cursor</h2><span class="small">Points with a flag are drawn as open circles.</span></div>',
    '<div class="plot-head"><h2>At the cursor</h2>' + ICON.format("imp-coherence-help")
    + bubble("imp-coherence-help", "input U1, the driven end, as the reference, and <math>" + Y_M
             + "</math> for input U2, the node between R and the device",
             " A point whose coherence lies below 0.9 is flagged &#x201C;coherence&#x201D;.")
    + '<span class="small">Points with a flag are drawn as open circles.</span></div>')])

patch("style.css", [(
    '''.info-pop {''', '''/* A bubble with equations (MathML, the browser's own rendering): wider, with the block equations spaced. */
.info-pop.info-math { max-width: 460px; }
.info-math math[display="block"] { margin: 6px 0; font-size: 14px; }

.info-pop {''')])
print("done")
