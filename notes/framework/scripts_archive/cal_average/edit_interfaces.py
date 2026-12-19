"""One-off edit of interfaces.md for plan Section 95: the read action's averages, the state's reading.averages, and the
Calibration page's Input reading panel and Amplitude (V pp) fields (Sections 22.4 and 22.5).

Argument: the path of interfaces.md (the working file, or a copy of the committed text).
"""
import sys

path = sys.argv[1]
t = open(path, encoding="utf-8", newline="").read()
crlf = "\r\n" in t
t = t.replace("\r\n", "\n")


def sub(old, new, count=1):
    global t
    n = t.count(old)
    if n != count:
        sys.exit(f"expected {count} of {old[:70]!r}, found {n}")
    t = t.replace(old, new)


sub("| `read` | `input`, `freq_hz`, `seconds` | Takes a block of the raw input and measures the tone's rms in FS as the "
    "level sweep does (Section 21.2), in the third of an octave round `freq_hz`, so that hum or a louder line elsewhere "
    "is not taken for the tone; answers `x_rms_fs` and `level_dbfs` |",
    "| `read` | `input`, `freq_hz`, `seconds`, `averages` (optional) | Takes a block of the raw input and measures the "
    "tone's rms in FS as the level sweep does (Section 21.2), in the third of an octave round `freq_hz`, so that hum or "
    "a louder line elsewhere is not taken for the tone; answers `x_rms_fs` and `level_dbfs`. With `averages` $N$, a "
    "whole number from 1 to 10 (1 without it or with null), it takes the newest $N$ blocks of `seconds` each, one after "
    "the other and all at once from the engine's ring, measures each, and answers the mean of their $x_\\mathrm{rms}$ "
    "(the amplitude mean, plan Section 95, Eq. 356), the level $20 \\log_{10}(\\sqrt{2}\\, \\bar{x})$ dBFS of that "
    "mean, the mean of the lines' frequencies, the power mean of their THD+N, and clipped when any block clipped; the "
    "reply adds \", the mean of N readings of 1 s\". Refused with \"the averages must be a whole number from 1 to 10\", "
    "with \"the engine's ring holds T s of the input, less than S s; take fewer averages\" when the engine runs with a "
    "ring shorter than the reading (`--ring-seconds`), and with \"no tone near f Hz on input n in reading k of N\" when "
    "one block has no tone |")
sub("an action no panel sends; and `reading` (the last `read`). And the message",
    "an action no panel sends; and `reading` (the last `read`: `input`, `freq_hz`, `level_dbfs`, `x_rms_fs`, `f1_hz`, "
    "`thdn_db`, `clipped`, `averages` (the blocks averaged, 1 for one) and `at`). And the message")
sub("the CSV imports and exports); outputs (per output, a tone at the calibration frequency and level, the DMM's reading,\n"
    "$K_\\mathrm{out}$); inputs (per input, a reading of the tone, the DMM's reading, $K_\\mathrm{in}$); sound pressure (per",
    "the CSV imports and exports); the input reading (Averages (s), the newest seconds a reading averages, 1 to 10, kept\n"
    "in the browser as `scm-ui:calibration:averages` and sent with each Read as `averages`); outputs (per output, a tone\n"
    "at the calibration frequency and level, the DMM's reading, $K_\\mathrm{out}$); inputs (per input, a reading of the\n"
    "tone, the DMM's reading, $K_\\mathrm{in}$); sound pressure (per")
sub("-60 to 0 dBFS peak\"), and Set K and Set send an input's reading only when the last reading is of that input.\n",
    "-60 to 0 dBFS peak\"), and Set K and Set send an input's reading only when the last reading is of that input.\n"
    "Both tables give the DMM's value in two fields, DMM (V rms) and Amplitude (V pp), the convention of signal generators\n"
    "and oscilloscopes: typing in either writes the other at once, $V_\\mathrm{pp} = 2\\sqrt{2}\\, V_\\mathrm{rms}$ for a\n"
    "sine (plan Section 95.6, Eq. 359), rounded to 6 significant digits, and Set K takes the field typed last, converted\n"
    "exactly, as `v_dmm` in V rms; the fields are the page's alone, and neither the request nor the file changes. The\n"
    "reading's title adds \", the mean of N readings of 1 s\" for an averaged reading.\n")
sub("checked before sending (DMM above 0 V rms, calibrator 40 to 140 dB SPL,",
    "checked before sending (DMM above 0 V rms or V pp, averages a whole number from 1 to 10,\ncalibrator 40 to 140 dB SPL,")

if crlf:
    t = t.replace("\n", "\r\n")
open(path, "w", encoding="utf-8", newline="").write(t)
print("interfaces.md edited")
