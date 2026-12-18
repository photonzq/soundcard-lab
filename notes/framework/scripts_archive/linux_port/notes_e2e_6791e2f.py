"""framework_plan.md: the end-to-end suite on the Linux test computer's USB-interface loop at 6791e2fd, as a paragraph
and list at the end of Section 37.5; and Section 89.8's estimate of the PipeWire path corrected with the loop's gain
that the suite's loopback check read in exclusive mode (at least +12.6 dB, not -20.4 dB). Paragraphs rewrapped at 120
columns with inline mathematics kept whole. Run from the repository's root."""
import pathlib
import re
import textwrap


def rewrap(par):
    t = " ".join(l.strip() for l in par.split("\n"))
    t = re.sub(r"\$[^$]+\$", lambda m: m.group(0).replace(" ", "\x00"), t)
    t = re.sub(r"`[^`]+`", lambda m: m.group(0).replace(" ", "\x01"), t)
    return "\n".join(l.replace("\x00", " ").replace("\x01", " ")
                     for l in textwrap.wrap(t, 120, break_long_words=False, break_on_hyphens=False))


def rewrap_lines(text, width):
    t = " ".join(l.strip() for l in text.split("\n"))
    t = re.sub(r"\$[^$]+\$", lambda m: m.group(0).replace(" ", "\x00"), t)
    t = re.sub(r"`[^`]+`", lambda m: m.group(0).replace(" ", "\x01"), t)
    return [l.replace("\x00", " ").replace("\x01", " ")
            for l in textwrap.wrap(t, width, break_long_words=False, break_on_hyphens=False)]


INTRO = """**The suite on the USB interface's loop.** With the E2x2's output 1 cabled to its inputs 1 and 2, and PipeWire's
default sink and source switched to the E2x2 for the run and back after (`scripts_archive/linux_port/e2e_suite_linux.sh`),
the 56 Python checks of the build at 6791e2fd (FFTW) pass 45 and fail 10; `options_check.py`, which needs the programs'
paths, passes when given them. The ten that fail:"""

ITEMS = [
    """- Five where too little of the tone or pilot reaches the inputs through PipeWire (Section 89.8): the stepped runs of
`fra_live_check.py`, `fra_partial_live_check.py` and `fra_points_live_check.py` end "No alignment signal found.", as
they run no Align delay first, which finds such a path (Section 89.8); `fra_periodic_live_check.py` finds the impulse
11.5 to 11.9 dB over its floor where it asks 20 dB, its peak 517 and 566 ms after the origin; and
`calibration_end_to_end_check.py` finds no tone near 1 kHz on input 1.""",
    """- `loopback_page_check.py`, which opens the E2x2 directly in exclusive mode at 192 kHz, reads a loop gain of
$+12.6$ dB at 1 kHz and $+11.1$ dB at 40 kHz on both inputs, which clip, where it expects $-20.4$ dB, with
$-64.2$ and $-65.0$ dBFS rms on the inputs with the tone off. Its FRA reads $-68.0$ dB at 959 Hz and a spread of
17.5 dB from 100 Hz to 20 kHz. The run at ccc2e981 read the same, $+12.6$ dB and $-67.1$ dB.""",
    """- `lockin_end_to_end_check.py` expects 16 channels in the lock-in stream and gets 24: since 0841e172 the stream
carries each PLL's frequency (two columns), lock and phase error after the demodulators' $X$ and $Y$ (Section 92),
which the check, and `interfaces.md`'s description of the lock-in message (kind 4, "`channels` is 16"), do not yet
say.""",
    """- `preset_live_check.py` reports 2 items skipped when it loads a preset: its input and output, "Default input" and
"Default output", are not present on this computer.""",
    """- `grid_lines_render_check.py` finds the X-Y window's trace with a weight of 0.79 device px where it asks 0.8, and
`pages_header_check.py` finds the Stop reply whole on every page, where it expects it cut, its full text in the
title.""",
]

OUTRO = """Against the same suite at ccc2e981, `arb_live_check.py`, `histogram_live_check.py` and `zoom_render_check.py` pass
now, and `lockin_end_to_end_check.py` fails as above; the other nine failed then as now."""

OLD_89_8 = ("where\nthe loop's $-20.4$ dB and the sink's volume of 0.40 ($-23.9$ dB if PipeWire's volume is cubic) would give "
            "about 44 dB.\nWhy the loss is 35 dB larger, and the noise $-67.5$ dBFS rms, was not looked into.")
NEW_89_8 = ("where the loop's $-20.4$ dB and the sink's volume of 0.40 ($-23.9$ dB if PipeWire's volume is cubic) "
            "would give about 44 dB. The loop does not gain $-20.4$ dB now, however: with the E2x2 opened directly in "
            "exclusive mode, `loopback_page_check.py` reads at least $+12.6$ dB at 1 kHz, the inputs clipping "
            "(Section 37.5). Through PipeWire, with the sink's $-23.9$ dB, the path would then lose about 11 dB, "
            "$-12.6 + 23.9 = 11.3$, and at least 67.7 dB of the 79 lost goes missing in PipeWire's path, its routing of "
            "the channels or its volumes, rather than in the cable. That, and the noise of $-67.5$ dBFS rms, were "
            "not looked into further.")

p = pathlib.Path("notes/framework/framework_plan.md")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
if "**The suite on the USB interface's loop.**" in s:
    raise SystemExit("the paragraph is there already")
if s.count(OLD_89_8) != 1:
    raise SystemExit("Section 89.8's sentence not found once")
i = s.index(OLD_89_8)
a = s.rfind("\n\n", 0, i) + 2
b = s.find("\n\n", i)
s = s[:a] + rewrap(s[a:b].replace(OLD_89_8, NEW_89_8)) + s[b:]
anchor = "\n### 37.6 Setting up a Linux machine\n"
if s.count(anchor) != 1:
    raise SystemExit("Section 37.6's heading not found once")
block = (rewrap(INTRO) + "\n\n" + "\n".join("\n".join(("- " if k == 0 else "  ") + l
                                                       for k, l in enumerate(rewrap_lines(it[2:], 118)))
                                              for it in ITEMS) + "\n\n" + rewrap(OUTRO) + "\n")
s = s.replace(anchor, "\n" + block + anchor)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("Section 37.5 extended; Section 89.8 corrected")
