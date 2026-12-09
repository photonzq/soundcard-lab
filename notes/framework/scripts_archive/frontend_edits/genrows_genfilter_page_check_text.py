r"""frontend/checks/genfilter_page_check.js: the filter box's expected text follows the blocks the check left applied
(the low shelf removed and the notch bypassed earlier in it). Keeps line endings.
Usage: python genrows_genfilter_page_check_text.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend/checks/genfilter_page_check.js"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
old = """    "High-pass 20 Hz, peaking 1 kHz −4 dB, low-pass 10 kHz, low shelf 100 Hz +6 dB, high shelf 10 kHz −6 dB, " +
    "third-octave equaliser, FIR from 3 points" &&"""
new = """    "High-pass 20 Hz, peaking 1 kHz −4 dB, low-pass 10 kHz, high shelf 10 kHz −6 dB, third-octave equaliser, " +
    "FIR from 3 points" &&  // the low shelf was removed and the notch bypassed above"""
assert t.count(old) == 1
t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
