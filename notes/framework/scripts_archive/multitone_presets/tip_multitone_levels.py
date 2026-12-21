"""The Generator page's Kind tip (generator.html, d-kind-help) for the multitone's new level and its Signal list (plan
Section 123): the level is the peak of the tones' sum; each tone's amplitude a_i is a r_i / sum r_j with r_i from Tone
levels (dB); Signal fills the tones and their levels with a standard two- or three-tone signal. Each replacement must
find its text exactly once. Argument: the repository root.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
p = ROOT / "frontend" / "web" / "generator.html"
s = p.read_text(encoding="utf-8")

M = '<math xmlns="http://www.w3.org/1998/Math/MathML" display="inline"><mrow>'
AI = "<msub><mi>a</mi><mi>i</mi></msub>"
RI = "<msub><mi>r</mi><mi>i</mi></msub>"
SUM_R = ("<munder><mo>&#x02211;</mo><mi>j</mi></munder><msub><mi>r</mi><mi>j</mi></msub>")
EXTRA = (
    f" Each tone's amplitude is {M}{AI}<mo>&#x0003D;</mo><mi>a</mi>{RI}<mo>&#x0002F;</mo>{SUM_R}</mrow></math>, with "
    f"{M}{RI}<mo>&#x0003D;</mo><msup><mn>10</mn><mrow><msub><mi>l</mi><mi>i</mi></msub><mo>&#x0002F;</mo><mn>20</mn>"
    f"</mrow></msup></mrow></math> from its level {M}<msub><mi>l</mi><mi>i</mi></msub></mrow></math> in Tone levels "
    f"(dB), 0 where none is given, so that the tones' sum peaks at {M}<mi>a</mi></mrow></math>; Signal fills Tones "
    "and Tone levels with a standard "
    "two- or three-tone signal (SMPTE, DIN, CCIF, AES17 MD and DFD; Borberly, Cordell and Klingelnberg, as REW's "
    "generator offers them), and other values typed make it Custom."
)
pairs = [
    ("or Peak level of each tone (dBFS) for a multitone.", "or Peak level of the sum (dBFS) for a multitone."),
    ("Arbitrary waveform, and for each tone of a Multitone;", "Arbitrary waveform, and for the sum of a Multitone's tones;"),
    ("<munder><mo>&#x02211;</mo><mi>i</mi></munder><mi>a</mi><mi>cos</mi>",
     f"<munder><mo>&#x02211;</mo><mi>i</mi></munder>{AI}<mi>cos</mi>"),
]
for old, new in pairs:
    if s.count(old) != 1:
        sys.exit(f"{s.count(old)} matches for {old[:60]!r}")
    s = s.replace(old, new)
# the new sentence after the sentence that names Tones (Hz) and the Period: before "Phases sets"
anchor = " Phases sets "
if s.count(anchor) != 1:
    sys.exit(f"{s.count(anchor)} matches for the anchor")
s = s.replace(anchor, EXTRA + anchor)
p.write_text(s, encoding="utf-8", newline="\n")
print("tip updated")
