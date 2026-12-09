r"""frontend/checks/genfilter_page_check.js: the comment that genrows_genfilter_page_check_text.py put inside the
filter box's check, which hid the rest of its line, moved above the check. Keeps line endings.
Usage: python genrows_genfilter_page_check_text2.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend/checks/genfilter_page_check.js"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
old = """let bx = GF.box("tone1");
yes(`the filter box: the active blocks in short ('${bx.lines[0].text}')`, bx.lines[0].text ===
    "High-pass 20 Hz, peaking 1 kHz −4 dB, low-pass 10 kHz, high shelf 10 kHz −6 dB, third-octave equaliser, " +
    "FIR from 3 points" &&  // the low shelf was removed and the notch bypassed above bx.lines[0].cls === "" && bx.title === state.generator.filters.tone1.summary);
"""
new = """// (the low shelf was removed and the notch bypassed above)
let bx = GF.box("tone1");
yes(`the filter box: the active blocks in short ('${bx.lines[0].text}')`, bx.lines[0].text ===
    "High-pass 20 Hz, peaking 1 kHz −4 dB, low-pass 10 kHz, high shelf 10 kHz −6 dB, third-octave equaliser, " +
    "FIR from 3 points" && bx.lines[0].cls === "" && bx.title === state.generator.filters.tone1.summary);
"""
assert t.count(old) == 1
t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
