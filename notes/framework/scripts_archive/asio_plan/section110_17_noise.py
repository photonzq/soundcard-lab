"""Writes the run with noise on the E2x2's outputs into plan Section 110.17: a paragraph on the delays from each output
to each input against Eq. (447)'s D, a sentence after the derivation that it takes the driver's latencies for the true
delays, option (A) corrected (a published offset has no scatter but keeps the driver's latency error, as the stamps'
mapping does), the word "exact" dropped from option (C), and the open item on the noise run replaced by the one it
leaves. Adds no numbered item. Refuses unless every anchor occurs exactly once in the plan and Section 110.17 lies
before "## 111. "; then nothing is written. Keeps the plan's line endings.

    python section110_17_noise.py"""
import re
import sys
from pathlib import Path

PLAN = Path(__file__).resolve().parents[2] / "framework_plan.md"

DERIVATION_OLD = ("or position back intervenes, the input frame taken while output frame $n$ sounds has the input index "
                  "$n + D$. A\nrestart or a position back shifts the input's index by an amount the core knows at that "
                  "switch.")
DERIVATION_NEW = ("or position back intervenes, the input frame taken while output frame $n$ sounds has the input index "
                  "$n + D$. A\nrestart or a position back shifts the input's index by an amount the core knows at that "
                  "switch. The\nderivation takes the driver's latencies for the true delays; the run with noise below "
                  "finds the E2x2's\nanalog loop 52.7 frames shorter than $D$ at 256 frames.")

OPTION_A_OLD = ("  the stamps. The mapping is then exact. It needs a field in the stream's state and a branch in each "
                "mapping; any other\n  client still sees stamps that scatter by 0.27 ms rms.")
OPTION_A_NEW = ("  the stamps. The mapping then has no scatter, but it keeps whatever error the driver's latencies have, "
                "52.7\n  frames on the E2x2's analog loop at 256 frames (below), as the mapping through the stamps "
                "does too. It needs a\n  field in the stream's state and a branch in each mapping; any other client "
                "still sees stamps that scatter by\n  0.27 ms rms.")

OPTION_C_OLD = "- **(C) Both.** The smoothed stamps serve every client, and the exact offset serves the mappings that can use it."
OPTION_C_NEW = "- **(C) Both.** The smoothed stamps serve every client, and the offset serves the mappings that can use it."

OPEN_OLD = ("**What remains open.** The run with noise on the outputs, `asio_stream_check --noise DBFS`, measures the delay "
            "from\neach output to each input against $D$: the E2x2's digital loopback on inputs 3 to 6 and, with a "
            "cable, the analog\npath. It plays noise through the device's outputs, so it waits for the user's word. At "
            "32 frames the longest callback")
OPEN_NEW = ("**What remains open.** Whether the driver's latency error stays at 52.7 frames at other buffer sizes is not "
            "measured;\nabove 256 frames at 192 kHz the driver's output latency follows another rule (Section 110.16), "
            "so the same run\nwith noise at 32 and 2048 frames would show it. At 32 frames the longest callback")

NOISE = """**With noise on the outputs, the E2x2's loops come back 52.7 and 75 frames sooner than the driver's latencies
say.** At the user's word, `asio_stream_check --size 256 --seconds 3 --noise -40` played uniform white noise at
−40 dBFS rms, a different sequence on each output, for 3 s at 192 kHz
(`research_records/asio_plan/asio_stream_e2x2_noise.txt`). It served all 2253 callbacks with no jump. It then
cross-correlated the last 96,000 frames of each output with each input over lags of 0 to 19,200 frames
(`estimate_delay`, `engine/src/xcorr.h`). The lag $\\ell$ it finds is the input index minus the output index of the
same sound, the quantity that Eq. (447) predicts as $D = 544 + 672 = 1216$ frames.

- The digital loopback, inputs 3 to 6 (named Loopback 1 to 4), returns outputs 3 to 6 exactly: quality 1.0000, level
  −40.0 dBFS, and a gain of 0.00 to +0.02 dB, within the spread of a finite record's rms. For 96,000 uniform samples
  the mean square varies by $\\sqrt{4/45} \\times 3/\\sqrt{96\\,000} = 0.29$ %, the rms by half that, 0.012 dB. The lag
  is $\\ell = 1141$ frames, 5.943 ms, which is 75 frames (0.391 ms) less than $D$.
- The analog loop is cabled from output 1 to input 1 and from output 2 to input 2. Its lag is $\\ell = 1163.29$
  frames, 6.059 ms, which is 52.71 frames (0.275 ms) less than $D$; the fraction comes from the parabola through the
  correlation's peak. Over the whole band the gain is −34.44 dB, set by the front-panel knobs, and the quality is
  0.6915 and 0.6969.

Three things follow. First, the driver's latencies overstate this device's loop: at 256 frames the true analog round
trip is $D - 52.7$ frames. Eq. (447)'s offset, and every mapping built on the driver's latencies, the stamps' among
them, is therefore off by 52.7 frames (0.275 ms) on this path. Only a measurement of the loop removes that error, such
as the FRA's alignment with its pilot (Section 89), which measures the delay in each run. A loop measured once per
device, rate and size could be kept instead if it proves the same from one start to the next, which one run cannot
show. Second, the analog loop takes 22.29 frames (0.116 ms) longer than the digital loopback. That is the
converters' delay if the loopback taps the stream next to them. Third, the analog quality fits a band limit. A path
that passes a fraction $\\beta$ of white noise's power with a gain $g$ and removes the rest gives the correlation peak
$g \\beta \\sum x^2$ and $\\sum y^2 = g^2 \\beta \\sum x^2$, so its quality is

$$
\\frac{g \\beta \\sum x^2}{\\sqrt{\\sum x^2 \\cdot g^2 \\beta \\sum x^2}} = \\sqrt{\\beta} .
$$

A quality of 0.69 thus means $\\beta \\approx 0.48$: the path passes about half of the noise's band, which reaches
96 kHz. The gain within the passband is then about $-34.44\\ \\mathrm{dB} + 10 \\log_{10}(1/0.48) = -31.3$ dB.

With noise playing, the callback's work rose from 0.030 to 0.035 ms on average. One callback took 0.658 ms, half the
half, against 0.100 ms at most with silent outputs. The run does not tell whether that was the first callback, which
uses the noise sources for the first time, or an interruption; phase 4's timing of every callback will tell."""


def main():
    raw = PLAN.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    s17 = text.find("### 110.17 ")
    heads = [m.start() for m in re.finditer(r"(?m)^## 111\. ", text)]
    if s17 < 0 or len(heads) != 1 or s17 > heads[0]:
        sys.exit("Section 110.17 or Section 111's heading is not where expected: nothing written")
    if "With noise on the outputs, the E2x2's loops" in text:
        sys.exit("the run with noise is in the plan already: nothing written")
    for old in (DERIVATION_OLD, OPTION_A_OLD, OPTION_C_OLD, OPEN_OLD):
        if text.count(old) != 1:
            sys.exit(f"an anchor occurs {text.count(old)} times: nothing written\n{old[:80]}")
        if not s17 < text.find(old) < heads[0]:
            sys.exit(f"an anchor lies outside Section 110.17: nothing written\n{old[:80]}")
    if re.search(r"\\tag\{|^\*Table \d|^!\[Figure", NOISE, re.M):
        sys.exit("the new text holds a numbered item: nothing written")
    text = text.replace(DERIVATION_OLD, DERIVATION_NEW).replace(OPTION_A_OLD, OPTION_A_NEW)
    text = text.replace(OPTION_C_OLD, OPTION_C_NEW)
    text = text.replace(OPEN_OLD, NOISE + "\n\n" + OPEN_NEW)
    PLAN.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("Section 110.17: the run with noise written in")


if __name__ == "__main__":
    main()
