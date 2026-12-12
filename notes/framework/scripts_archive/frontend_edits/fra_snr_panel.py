"""Insert the FRA page's SNR panel (framework_plan.md, Section 45) after its Coherence panel, with the information bubble
in the Coherence bubble's style: plain text and MathML. Writes frontend/web/fra.html in place; a panel inserted
before is replaced.
Run:  python fra_snr_panel.py <path to frontend/web/fra.html>
"""
import sys
from pathlib import Path


def mi(s): return f"<mi>{s}</mi>"
def mn(s): return f"<mn>{s}</mn>"
def mo(s, plain=False): return f"<mo stretchy='false'>{s}</mo>" if plain else f"<mo>{s}</mo>"
def row(*xs): return "<mrow>" + "".join(xs) + "</mrow>"
def sub(a, b): return f"<msub>{a}{b}</msub>"
def sup(a, b): return f"<msup>{a}{b}</msup>"
def subsup(a, b, c): return f"<msubsup>{a}{b}{c}</msubsup>"
def frac(a, b): return f"<mfrac>{a}{b}</mfrac>"
def sqrt(a): return f"<msqrt>{a}</msqrt>"
def space(w="1em"): return f"<mspace width='{w}'/>"
def paren(*xs): return mo("(", True) + "".join(xs) + mo(")", True)
def absv(*xs): return row(mo("|"), *xs, mo("|"))
def inline(*xs): return "<math>" + "".join(xs) + "</math>"
def block(*xs): return '<math display="block"><mrow>' + "".join(xs) + "</mrow></math>"
def summ(lo_var, lo_val, hi): return f"<munderover><mo>&#x2211;</mo>{row(mi(lo_var), mo('='), lo_val)}{hi}</munderover>"


GAMMA, PHI, SIGMA, DELTA = "&#x3B3;", "&#x3C6;", "&#x3C3;", "&#x394;"
H, M, W, f = mi("H"), mi("M"), mi("W"), mi("f")
SNR = mi("SNR")
E = mi("E")
Hm = sub(H, mi("m"))
Hbar = "<mover><mi>H</mi><mo>&#x203E;</mo></mover>"
vhat = "<mover><mi>v</mi><mo>^</mo></mover>"
fs = sub(f, mi("s"))
Pp = sup(mi("P"), mo("&#x2032;"))

definition = block(SNR, paren(f), mo("="), frac(sup(absv(H, paren(f)), mn(2)),
                                                row(E, space("0.17em"), sup(absv(mi(DELTA), H, paren(f)), mn(2)))))
error_bars = block(sub(mi(SIGMA), mi("G")), mo("="), frac(mn(20), row(mi("ln"), space("0.17em"), mn(10))),
                   frac(mn(1), sqrt(row(mn(2), space("0.17em"), SNR))), space("0.2em"), mi("dB"), mo(","), space(),
                   sub(mi(SIGMA), mi(PHI)), mo("="), frac(sup(mn(180), mo("&#x2218;")), mi("&#x3C0;")),
                   frac(mn(1), sqrt(row(mn(2), space("0.17em"), SNR))))
segments = inline(M, mo("="), mi("min"), paren(mn(16), mo(","), space("0.17em"), mi("max"),
                  paren(mn(4), mo(","), space("0.17em"), mo("&#x230A;", True), mi("c"), mo("/"), mn(4),
                  mo("&#x230B;", True))))
stepped = block(Hbar, mo("="), frac(mn(1), M), summ("m", mn(1), M), Hm, mo(","), space(),
                vhat, mo("="), frac(row(summ("m", mn(1), M), sup(absv(Hm, mo("&#x2212;"), Hbar), mn(2))),
                                    row(M, paren(M, mo("&#x2212;"), mn(1)))), mo(","), space(),
                SNR, mo("="), frac(row(M, mo("&#x2212;"), mn(2)), row(M, mo("&#x2212;"), mn(1))),
                frac(sup(absv(Hbar), mn(2)), vhat), mo("&#x2212;"), mn(1))
alternating = block(sub(mi("d"), mi("y")), paren(mi("n")), mo("="),
                    frac(mn(1), sqrt(row(Pp, mi("P")))), summ("p", mn(1), Pp),
                    sup(row(paren("<mo form='prefix'>&#x2212;</mo>", mn(1))), mi("p")), sub(mi("y"), mi("p")), paren(mi("n")), mo(","),
                    space(), Pp, mo("="), mn(2), mo("&#x230A;", True), mi("P"), mo("/"), mn(2), mo("&#x230B;", True))
noise_division = block(mi(DELTA), sub(H, mi("k")), mo("="),
                       frac(row(paren(sub(mi("D"), row(mi("y"), mo(","), mi("k"))), mo("&#x2212;"), sub(H, mi("k")),
                                      sub(mi("D"), row(mi("x"), mo(","), mi("k")))),
                                subsup(mi("X"), mi("k"), mo("*"))),
                            row(sup(absv(sub(mi("X"), mi("k"))), mn(2)), mo("+"), sub(mi("&#x3B5;"), mi("k")))))
gated = block(SNR, paren(f), mo("="), frac(sup(absv(H, paren(f)), mn(2)),
                                           row(mo("&#x27E8;"), sup(absv(mi("N")), mn(2)), mo("&#x27E9;"))))

bubble = (
    "The signal-to-noise ratio of the measured response at each frequency: the power of the response over the expected "
    "power of the error that noise not locked to the stimulus leaves on it," + definition +
    "after everything the method does to lower the noise (the dwell, the periods averaged, the sweep&#x2019;s length, "
    "the gate). It rises with a longer measurement, unlike the device&#x2019;s own signal-to-noise ratio, which the "
    "main page measures from the spectrum. Half of the error lies along " + inline(H) + " and half across it, so for "
    + inline(SNR, mo("&#x226B;"), mn(1)) + " the standard deviations of the gain and of the phase are" + error_bars +
    "20 dB gives 0.61 dB and 4.1&#xB0;, 40 dB gives 0.061 dB and 0.41&#xB0;, 60 dB gives 0.0061 dB and 0.041&#xB0;."
    "<br><br><b>Stepped sine.</b> The step&#x2019;s measuring window of " + inline(W) + " frames is cut into "
    + segments + " equal segments, with " + inline(mi("c")) + " the cycles of the test frequency in the window, and "
    "each segment is fitted with Hann weights as the whole window is. Its response is " +
    inline(Hm, mo("="), sub(mi("Y"), mi("m")), mo("/"), sub(mi("X"), mi("m"))) + ", with " +
    inline(sub(mi("X"), mi("m"))) + " the reference input&#x2019;s amplitude, or with one input the "
    "stimulus&#x2019;s, so that with two inputs the noise on both counts. From the segments&#x2019; mean and scatter"
    + stepped + "an estimate without bias of the plotted point&#x2019;s SNR, since the mean of the segments has the "
    "whole window&#x2019;s noise bandwidth " + inline(mn("1.5"), fs, mo("/"), W) + ". It assumes the noise flat over "
    "a segment&#x2019;s wider bandwidth " + inline(mn("1.5"), fs, M, mo("/"), W) + ", so hum a few hertz from a low "
    "test frequency lowers it below the true value. It scatters by about +2.0/&#x2212;3.7 dB with " +
    inline(M, mo("="), mn(4)) + " and +1.0/&#x2212;1.3 dB with " + inline(M, mo("="), mn(16)) + ". A point with no "
    "response above the noise shows &#x2212;30 dB."
    "<br><br><b>Periodic noise and MLS.</b> The " + inline(mi("P")) + " periods averaged, taken with alternating "
    "signs, cancel the response in pairs and keep noise of the mean&#x2019;s variance:" + alternating +
    "and the same for the reference input, " + inline(sub(mi("d"), mi("x"))) + " (zero for a reference taken from "
    "the output). Divided as the response is," + noise_division + "their inverse transform is the noise impulse "
    "response. One period averaged has no SNR."
    "<br><br><b>Sweeps.</b> The run records a stretch of silence about as long as the impulse response (plus the "
    "path&#x2019;s latency) after the sweep and its tail, and divides the longer record as a whole. The frames right "
    "after the impulse response hold the noise of every frequency of the sweep and no response, and serve as the "
    "noise impulse. This lengthens a run by about 1.7 s at the default settings. A record that would pass "
    + inline(sup(mn(2), mn(20))) + " frames has no SNR."
    "<br><br><b>External trigger.</b> The frames just before the recorded ones, divided by the triggered "
    "reference&#x2019;s spectrum as the impulse is when there are two inputs."
    "<br><br><b>Gated response.</b> The noise impulse passes the same gate as the impulse, and its power " +
    inline(sup(absv(mi("N")), mn(2))) + " is averaged over &#xB1;1/12 octave around each frequency, at least the bin "
    "and its two neighbours:" + gated + "The gain&#x2019;s smoothing does not apply to the SNR."
)

panel = (
    '        <div id="fra-snr-panel" class="panel plot fra-snr-panel" hidden>\n'
    '            <div class="plot-head"><h2>SNR</h2><button type="button" class="info" id="fra-snr-help-i" '
    'data-info="fra-snr-help" aria-label="Information">&#xE946;</button><div id="fra-snr-help" '
    f'class="info-pop info-math" popover="manual">{bubble}</div><span id="fra-snr-cursor" '
    'class="cursor-readout small value"></span><span class="caption" data-panel="snr"><button type="button" '
    'id="fra-snr-min" data-act="min" title="Minimize" aria-label="Minimize">&#xE921;</button></span></div>\n'
    '            <canvas id="fra-snr" aria-label="Signal-to-noise ratio against frequency"></canvas>\n'
    '        </div>\n'
)

path = Path(sys.argv[1])
text = path.read_text(encoding="utf-8")
start = text.find('        <div id="fra-snr-panel"')
if start >= 0:  # replace the panel inserted before: it ends where the Distortion panel begins
    text = text[:start] + text[text.index('        <div id="fra-distortion-panel"', start):]
anchor = '        <div id="fra-distortion-panel" class="panel plot" hidden>\n'
if text.count(anchor) != 1:
    raise SystemExit("the Distortion panel's first line was not found once")
text = text.replace(anchor, panel + anchor)
path.write_text(text, encoding="utf-8", newline="")
print("inserted the SNR panel,", len(bubble), "characters of bubble")
