r"""The correlation page's Entries bubble (frontend/web/correlation.html) written out: the entries offered, Inv., and
PHAT, the phase transform, in detail (what it computes, why its peak is sharp, what its height means, when to use it,
why an autocorrelation has none), the user's request. The formulas as MathML, as the main page's bubbles have them
(info-math). Replaces the bubble's span whole; idempotent; the file keeps its line endings.

Usage: python edit_corr_phat_bubble.py <repository root>"""
import re
import sys
from pathlib import Path

M = '<math xmlns="http://www.w3.org/1998/Math/MathML" display="inline"><mrow>{}</mrow></math>'


def m(inner):
    return M.format(inner)


def MB(inner):  # noqa: N802
    return M.replace('"inline"', '"block"').format(inner)


sub = lambda base, s: f"<msub><mi>{base}</mi><mrow>{s}</mrow></msub>"  # noqa: E731
ab = "<mi>a</mi><mi>b</mi>"
G = sub("G", ab)
Xa_conj = '<msub><mover><mi>X</mi><mo accent="true">&#x00AF;</mo></mover><mi>a</mi></msub>'
Xb = sub("X", "<mi>b</mi>")
f = '<mo stretchy="false">(</mo><mi>f</mi><mo stretchy="false">)</mo>'
G_DEF = m(f'{G}{f}<mo>=</mo><mo>&#x27E8;</mo>{Xa_conj}{f}{Xb}{f}<mo>&#x27E9;</mo>')
PSI = MB('<mi>&#x03C8;</mi><mo stretchy="false">(</mo><mi>&#x03C4;</mi><mo stretchy="false">)</mo><mo>=</mo>'
        '<msup><mi>&#x2131;</mi><mrow><mo>&#x2212;</mo><mn>1</mn></mrow></msup><mo>{</mo>'
        f'<mfrac><mrow>{G}{f}</mrow><mrow><mo>|</mo>{G}{f}<mo>|</mo></mrow></mfrac><mo>}}</mo>')
TAU0 = m('<msub><mi>&#x03C4;</mi><mn>0</mn></msub>')
TURN = m('<mo>&#x2212;</mo><mn>2</mn><mi>&#x03C0;</mi><mi>f</mi><msub><mi>&#x03C4;</mi><mn>0</mn></msub>')
ONE = m('<msup><mrow><mo>|</mo><msub><mi>X</mi><mi>a</mi></msub><mo>|</mo></mrow><mn>2</mn></msup><mo>/</mo>'
        '<msup><mrow><mo>|</mo><msub><mi>X</mi><mi>a</mi></msub><mo>|</mo></mrow><mn>2</mn></msup><mo>=</mo><mn>1</mn>')
TINY = m('<msup><mn>10</mn><mrow><mo>&#x2212;</mo><mn>12</mn></mrow></msup>')

T = lambda s: f'<span class="info-text">{s}</span>'  # noqa: E731
H = lambda s: f'<span class="info-head">{s}</span>'  # noqa: E731
I = lambda s: f'<span class="info-item">• {s}</span>'  # noqa: E731, E741

BUBBLE = ('<span id="co-entries-about" class="info-pop info-math info-wide" popover="manual">' + "".join([
    T("An autocorrelation for each active input, a cross-correlation for each pair of them and, below, one for each "
      "active output with each active input (the active channels: Settings). Each is computed only while ticked; a "
      "ticked entry whose channel is made inactive keeps its tick and waits."),
    H("Inv."),
    I("Takes the pair's second signal with the opposite sign, for an input that inverts what the two share (one leg "
      "of a balanced output, an inverting stage): the peak, negative without it, is then positive at the same lag."),
    H("PHAT, the phase transform"),
    I(f"The plain cross-correlation is the inverse transform of the averaged cross-spectrum {G_DEF}, every frequency "
      "counting by its power: a signal whose power sits in a few bands (music, pink noise, a resonance) gives a broad "
      "peak, about the inverse of its bandwidth wide, and two paths closer than that merge into one."),
    I(f"PHAT divides the averaged cross-spectrum by its own magnitude, bin by bin, before the inverse transform, {PSI}"
      f"Only the phase is kept and every bin counts alike, so a delay {TAU0}, which turns the phase by {TURN}, gives "
      f"a narrow peak at {TAU0} whatever the signal's colour: one frame wide for a delay of whole frames, spread over "
      "the frames beside it for one in between. Its lag is the plain form's delay."),
    I("Its height is not a correlation coefficient. A pure delay reads 1 at its lag once the records are many. In a "
      "bin where noise the two do not share outweighs what they share, the averaged phase is still scattered and the "
      "bin adds a unit phasor of near-random direction, lowering the peak and raising the floor; more records settle "
      "such bins and the peak climbs toward 1. The height thus follows the record count as well as the signals, and "
      f"does not tell how much they share. It is not divided by the window's own correlation; bins below {TINY} of "
      "the largest are left out."),
    I("Use it to find a delay, or to separate close echoes, with a broadband stimulus or programme. Leave it off for a "
      "tone or a narrow band, where the bins outside the band hold only noise yet count as much as the band, and to "
      "read how much two signals share, which the plain form's height tells."),
    I(f"An autocorrelation has none: {ONE} in every bin, a spike at lag 0 alone."),
]) + "</span>")

root = Path(sys.argv[1])
p = root / "frontend" / "web" / "correlation.html"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
text = raw.replace("\r\n", "\n")
if BUBBLE in text:
    print("the bubble is written already")
    raise SystemExit(0)
pat = re.compile(r'<span id="co-entries-about" class="info-pop[^"]*" popover="manual">.*?</span></h2>', re.S)
hits = pat.findall(text)
if len(hits) != 1:
    raise SystemExit(f"the Entries bubble is there {len(hits)} times")
# the bubble's own spans end before the heading's end: replace up to the last </span> before </h2>
old = hits[0][: -len("</h2>")]
text = text.replace(old, BUBBLE, 1)
p.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
print("the Entries bubble written")
