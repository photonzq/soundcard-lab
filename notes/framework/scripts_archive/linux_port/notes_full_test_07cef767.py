"""framework_plan.md, Section 37.5: the third full test run on the Linux test computer, at 07cef767 (linux_full_test.sh):
the build without compiler warnings and its checks, the end-to-end suite against the run at a2954c52, the two checks
fixed after it (the X-Y trace's weight in grid_lines_render_check.py, the phase at 1 kHz in fra_points_live_check.py),
the failures the loop's low level explains, those as before, and the package check. Inserted before Section 37.6, each
paragraph rewrapped at 120 columns with inline mathematics and code kept whole. Run from the repository's root."""
import pathlib
import re
import sys
import textwrap

PLAN = pathlib.Path("notes/framework/framework_plan.md")
NEXT = "### 37.6 Setting up a Linux machine\n"


def rewrap(par, width=120, first="", rest=""):
    t = " ".join(par.split())
    t = re.sub(r"\$[^$]+\$", lambda m: m.group(0).replace(" ", "\x00"), t)
    t = re.sub(r"`[^`]+`", lambda m: m.group(0).replace(" ", "\x01"), t)
    lines = textwrap.wrap(t, width, initial_indent=first, subsequent_indent=rest, break_long_words=False,
                          break_on_hyphens=False)
    return "\n".join(l.replace("\x00", " ").replace("\x01", " ") for l in lines)


RUN = rewrap("""**A third run, after the zoom window's route.** At 07cef767 the same run
(`scripts_archive/linux_port/linux_full_test.sh`, the package now built on the machine's SSD) compiled without a
compiler warning, and all its checks passed: 11 engine diagnostics, 41 gateway check programs and 30 page checks. The
end-to-end suite, now 66 checks, passed 57 and failed 8, and `options_check.py` passed with the programs' paths. The
eight checks added since a2954c52 (`asio_switch_live_check.py`, `duplex_live_check.py`, `event_console_live_check.py`,
`fra_decay_render_check.py`, `genmod_live_check.py`, `mdns_live_check.py`, `zoom_route_live_check.py` and
`zoomspectrum_render_check.py`) pass, the event console's by saying that the E2x2's endpoints it watches are Windows'.
`arb_live_check.py`, `calibration_end_to_end_check.py`, `fra_live_check.py`, `fra_partial_live_check.py` and
`fra_periodic_live_check.py`, which failed at a2954c52, pass. Of the eight that failed:""")

ITEMS = [
    """Two were the checks' own, fixed after the run and passing there when run again. `grid_lines_render_check.py`
found the X-Y window's trace with a weight of 0.79 device px at one device pixel per CSS pixel, where it asked 0.8.
Measured on that column (`scripts_archive/linux_port/xy_trace_weight_diag.py`), the plot is 769 px tall there (768 on
Windows, whose fonts differ), so that $Y = 0$ falls on a row's centre, and the browser covers the 1 px polyline of 800
short segments 0.72 on that row: its pixel (221, 57, 157) lies 0.72 of the way from the axis's (206, 206, 206) to the
trace's colour (227, 0, 140). On Windows the trace straddles two rows, covered 0.43 and 0.44, and weighs 1.01 with the
axis's darker row under it. A weight of 0.8 thus lay inside what a drawn trace gives; the check now counts the trace as
found from 0.5 device px per CSS pixel, where a column it does not cross weighs 0, and leaves its place to the
centroid test, and it passes with 0.79, 1.59 and 2.00 at the three scales. `fra_points_live_check.py` still expected the phase
at 1 kHz to read 0° after the normalization, which since Section 115 divides the gain alone (Eq. 471); it now checks
the result's `norm_deg` of 0 and a measured angle at 1 kHz, 4.14° when run again on the loop, and passes.""",
    """Three because the loop now returns little of the tone. `loopback_page_check.py`, with the E2x2 in exclusive mode
at 192 kHz, reads a loop gain of $-37.1$ dB at 1 kHz on both inputs where it expects $-20.4$ dB ($-4.7$ dB at a2954c52,
$+12.6$ dB in the two runs before it), so that the interface's gains have changed again. Through PipeWire the tone
reaches the inputs at $2.0 \\times 10^{-5}$ FS rms ($-93.9$ dBFS): `retune_live_check.py` asks above $10^{-4}$ FS rms
before it retunes, and in `lockin_end_to_end_check.py` PLL 1 follows the tone, its phase error 0.005 rad rms, without
reporting lock within 10 s. Both passed at a2954c52; their other checks pass.""",
    """Three as before: `histogram_live_check.py` counted 36 860 samples in 1 s where it asks 38 400,
`preset_live_check.py` skips the presets' "Default input" and "Default output", which this computer does not have, and
`pages_header_check.py` fails on the header's outline and the Stop reply as at a2954c52.""",
]

PACKAGE = rewrap("""The package (`soundcardlab-0.1.0-07cef76-linux-x86_64`) was built without a compiler warning and passed
`packaging/package_check_linux.py` in full (94 checks).""")


def main():
    text = PLAN.read_text(encoding="utf-8")
    if "**A third run, after the zoom window's route.**" in text:
        sys.exit("the third run is written already")
    if text.count(NEXT) != 1:
        sys.exit("Section 37.6 not found once")
    items = "\n".join(rewrap(i, first="- ", rest="  ") for i in ITEMS)
    block = f"{RUN}\n\n{items}\n\n{PACKAGE}\n\n"
    i = text.index(NEXT)
    text = text[:i] + block + text[i:]
    PLAN.write_text(text, encoding="utf-8", newline="\n")
    print("Section 37.5: the third run written")


if __name__ == "__main__":
    main()
