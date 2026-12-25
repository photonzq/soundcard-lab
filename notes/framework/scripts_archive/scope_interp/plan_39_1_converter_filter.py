"""One-off edit of framework_plan.md, Section 39.1 (how high an interface reaches on its own): a paragraph after the one
on the Scarlett 2i2's measured roll-off at 192 kHz, written when the user asked whether the converter could be
"overclocked". From the CS5381 data sheet [S4]: the modulator at 6.144 MHz in every mode (p. 16), the decimation
filter per rate family (p. 7: flat to 0.47, 0.45 and 0.24 f_s), its roll-off at 192 kHz (p. 9), the rates it is
specified for (p. 10); that a faster clock is no way out in the interface; and that the roll-off, a digital filter,
could be corrected in the program at the price of noise and of folding from above 96 kHz. Inserted lines only; refuses
to run twice or when the paragraph before it is not found once.

Argument: the path of framework_plan.md.
"""
import sys

AFTER = ("by itself stop a station: it lowers the station and the antenna's noise alike, and it costs signal-to-noise "
         "ratio only")
PARAGRAPH = [
    "The CS5381's data sheet gives the reason: the chip changes its decimation filter with the rate. Its "
    'modulator samples',
    'the input at 6.144 MHz in every mode [S4, p. 16], and the filter keeps one value in 128 at 48 kHz, '
    '64 at 96 kHz and 32',
    'at 192 kHz. Within 0.1 dB it is flat up to $0.47\\,f_s$ at 48 kHz, up to $0.45\\,f_s$ at 96 kHz (43.2 '
    'kHz rather than the',
    '45.1 kHz above) and only up to $0.24\\,f_s$ at 192 kHz (46.1 kHz) [S4, p. 7]; at 192 kHz it is about '
    '3 dB down near',
    '$0.40\\,f_s$ (77 kHz) and 10 dB down at $0.5\\,f_s$ [S4, p. 9]. At 192 kHz the chip thus samples no '
    'faster than at 48 kHz;',
    'it decimates less, behind a gentler filter. The measured response of Table 46 falls faster still, '
    'so the stages around',
    'the converter add to that roll-off. A faster clock is no way out. The chip is specified up to 216 '
    'kHz [S4, p. 10], and',
    "although its filter scales with the rate, the interface's own oscillators and its USB descriptors "
    'fix the rates it',
    'offers. The roll-off itself, however, is a digital filter, the same every time, so a correction in '
    'the program could',
    'flatten it towards 90 kHz. It would lift the noise there by the same few decibels, and input above '
    '96 kHz, which that',
    'filter attenuates by only 10 dB at 96 kHz and by about 40 dB near 130 kHz [S4, p. 9], would fold '
    'into the corrected band',
    'unless an analog low-pass ahead of the input kept it out.',
]


def main():
    path = sys.argv[1]
    text = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(nl)
    if PARAGRAPH[0] in lines:
        sys.exit("the paragraph is there already")
    at = [i for i, s in enumerate(lines) if s.startswith(AFTER)]
    if len(at) != 1 or not lines[at[0] + 1].startswith("where the interface's own noise, added after the loss, is the "
                                                       "larger.") or lines[at[0] + 2] != "":
        sys.exit("the paragraph to insert after is not found once")
    end = at[0] + 2
    lines[end:end] = [""] + PARAGRAPH
    open(path, "w", encoding="utf-8", newline="").write(nl.join(lines))
    print("inserted after line", end)


if __name__ == "__main__":
    main()
