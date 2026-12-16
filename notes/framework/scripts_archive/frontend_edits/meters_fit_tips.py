"""The Meters page's information texts for the harmonic fit's readings as meters and trend traces (frontend/web/
meters.html; framework_plan.md, Sections 82.6 and 82.8; the user's request): the Harmonics text (#mt-harm-help) written
again to describe the fit with care, its model, the readings it gives, why its levels are exact and the fundamental
does not leak, the two windows with their noise and their leakage of lines that are not harmonics, that it is a
measurement of its own and not the main page's spectrum that THD, THD+N and SNR come from, and when the engine computes
it; the class info-math added for its math. The general text (#mt-help) gains a sentence after its last one, on the
readings marked (fit). Math converted with latex2mathml, as the page's other math. Refuses unless each anchor occurs
once and the new text is not there yet. Run once from this folder: python meters_fit_tips.py
"""
import re
from pathlib import Path

from latex2mathml.converter import convert

PAGE = Path(__file__).resolve().parents[4] / "frontend" / "web" / "meters.html"
HARM = re.compile(r'<span id="mt-harm-help" class="info-pop" popover="manual">(.*?)</span>', re.S)
LAST = "Peak frequency, frequency, THD, THD+N and SNR are the main page's measurements, with its spectrum settings."

HARM_TEXT = (
    r"The harmonic fit is a measurement of its own, not the main page's spectrum from which the readings THD, THD+N "
    r"and SNR come. Over each update interval the engine fits, for every input channel, a constant and the cosine and "
    r"sine of every harmonic of the reference tone, all at once, to the samples $x[n]$ by least squares, "
    r"$$x[n] \approx d + \sum_{k=1}^{K}\bigl(C_k\cos(k\varphi[n]) + S_k\sin(k\varphi[n])\bigr),$$ "
    r"$\varphi[n]$ being the tone's own phase, read from the generator, so that the frequency is known exactly and "
    r"nothing is looked for in a spectrum; $K$ takes every harmonic below $0.49 f_s$, up to 10. Harmonic $k$'s "
    r"amplitude is $a_k = \sqrt{C_k^2 + S_k^2}$, THD is $\sqrt{a_2^2 + \dots + a_K^2}/a_1$ (harmonics 2 to 10), a "
    r"harmonic in dBc is $20\log_{10}(a_k/a_1)$, and the fundamental's level $a_1$ reads in dB re a full-scale sine (or "
    r"the units chosen), with its phase against the tone. Fitted together, the harmonics take nothing of the fundamental "
    r"whatever the interval, and their levels are exact, with no loss between the bins of an FFT. Whole periods: weight "
    r"1 over the largest whole number of the tone's periods in the interval, the least noise, a bandwidth of 1 bin of "
    r"the frames used. Hann: the whole interval under a Hann window, 1.5 bins, and far less of a line that is not a "
    r"harmonic of the tone (the mains, intermodulation, a second tone) leaking into a harmonic's reading: about −25 dB "
    r"of it 5.5 bins away with whole periods, −54 dB with Hann. Such lines, the noise and the rest of the spectrum are "
    r"no part of this THD, whereas the spectrum's THD and THD+N count what falls in their bins and band. An interval in "
    r"which the tone is off, or changes its frequency or level, gives no reading. The readings marked (fit) in the lists "
    r"of meters and trend traces are these. The engine computes the fit only while the tone plays, and only while this "
    r"box is ticked or a meter or trace takes one of them, with this tone and window, and a Meters page is open or the "
    r"trend's log is being saved; it is off by default, and costs nothing while the tone is off. The box shows the table."
)
FIT_SENTENCE = (
    " The readings marked (fit), THD, harmonics 2 to 5, the fundamental and its phase, are the engine's harmonic fit "
    "instead (Harmonics): a different measurement over each update interval, against the generator tone's own phase, "
    "which counts the tone's harmonics alone and exactly, where the spectrum's THD counts the power in each harmonic's "
    "bins, with the main page's window and averaging."
)


def with_mathml(text):
    """$$...$$ as display math, then $...$ as inline math, both by latex2mathml."""
    text = re.sub(r"\$\$([^$]+)\$\$", lambda m: convert(m.group(1), display="block"), text)
    return re.sub(r"\$([^$]+)\$", lambda m: convert(m.group(1)), text)


def main():
    raw = PAGE.read_bytes().decode("utf-8")
    if len(HARM.findall(raw)) != 1 or raw.count(LAST) != 1:
        raise SystemExit("an anchor is missing or not alone: nothing changed")
    if "is a measurement of its own" in raw:
        raise SystemExit("the new texts are there already: nothing changed")
    new = HARM.sub(lambda m: '<span id="mt-harm-help" class="info-pop info-math" popover="manual">' +
                   with_mathml(HARM_TEXT) + "</span>", raw, count=1)
    new = new.replace(LAST, LAST + FIT_SENTENCE, 1)
    PAGE.write_bytes(new.encode("utf-8"))
    print(f"{PAGE.name}: the Harmonics text written again and the general text extended "
          f"({len(new) - len(raw):+d} characters)")


if __name__ == "__main__":
    main()
