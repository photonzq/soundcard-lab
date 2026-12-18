"""The Meters page's information text on the Note reading (frontend/web/meters.html, #mt-help), two statements made
exact after the build: the Peak frequency's harmonic limit for any window, 2h fs/N with h the window's lobe half
width (7 for HFT144D, 82 Hz at 48 kHz and 8192 points; framework_plan.md, Eq. 349), and what the Frequency
(crossings) needs, two periods of the tone in the main page's time span, below which it rests on one period or falls
back to another line (gateway/src/measure.cpp, meas_crossing_frequency and meas_peak_frequency). The text written by
build_meters_note_page.py is found by converting it again, as it was converted, and replaced. Run from the
repository's root.
"""
from pathlib import Path

from build_meters_note_page import HELP_TEXT, with_mathml

HTML = Path("frontend/web/meters.html")
OLD = (r"From the Peak frequency, a tone with strong harmonics can read wrong below $14 f_s/N_\mathrm{FFT}$, 82 Hz at "
       r"48 kHz and 8192 points, and a harmonic that is the largest line names its own note.")
NEW = (r"The Peak frequency of a tone with strong harmonics can read wrong below $2h\,f_s/N_\mathrm{FFT}$, $h$ being the "
       r"window's lobe half width in bins (7 for HFT144D: 82 Hz at 48 kHz and 8192 points), and a harmonic that is the "
       r"largest line names its own note. The Frequency (crossings) needs two periods of the tone in the main page's "
       r"time span (200 Hz at its default 10 ms); below that it can rest on one period or fall back to another line.")


def main():
    if HELP_TEXT.count(OLD) != 1:
        raise SystemExit("the sentence is not in the text built: nothing written")
    raw = HTML.read_bytes().decode("utf-8")
    old_html, new_html = with_mathml(HELP_TEXT), with_mathml(HELP_TEXT.replace(OLD, NEW))
    n = raw.count(old_html)
    if n != 1:
        raise SystemExit(f"the text built occurs {n} times in meters.html: nothing written")
    HTML.write_bytes(raw.replace(old_html, new_html).encode("utf-8"))
    print("edited", HTML)


if __name__ == "__main__":
    main()
