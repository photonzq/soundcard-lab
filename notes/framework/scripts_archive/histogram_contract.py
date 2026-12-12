r"""interfaces.md, Section 29: the histogram of the samples (page and gateway messages, the view, the binary message of
kind 8, the state, the page), inserted before the references; the binary kinds' row names kinds 7 and 8, and the views
row names the view `histogram`.

    python histogram_contract.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "notes/framework/interfaces.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")


def rep(old, new):
    global s
    if new in s:
        return
    assert s.count(old) == 1, old[:80]
    s = s.replace(old, new)


rep("""| 0 | `kind` | 32-bit unsigned | 1 scope, 2 spectrum, 3 spectrogram rows, 4 lock-in stream frames, 5 the output's trace and 6 the output's spectrum (the generator page's preview, Section 8.1) |""",
    """| 0 | `kind` | 32-bit unsigned | 1 scope, 2 spectrum, 3 spectrogram rows, 4 lock-in stream frames, 5 the output's trace and 6 the output's spectrum (the generator page's preview, Section 8.1), 7 the scope's persistence picture (Section 24.5), 8 the histogram of the samples (Section 29) |""")
rep("""`out_scope`, `out_spectrum`, `lockin`, `meters` and `impedance` are sent only to a page that asks for them, and a `views` message without such a field leaves it off.""",
    """`out_scope`, `out_spectrum`, `lockin`, `meters`, `impedance` and `histogram` (Section 29) are sent only to a page that asks for them, and a `views` message without such a field leaves it off.""")

section = r"""## 29. The histogram of the samples

The Meters page shows a histogram of the input's samples (framework plan, Section 41): how the values of each channel are
distributed over a range, with their statistics. The gateway computes it, from every sample, while a page asks for it.

**Page to gateway.** `{"type": "histogram", "bins", "lo", "hi", "window_s", "hold", "seq"}` sets it: `bins` from 64 to
4096, a power of two; `lo` and `hi` the range in full scale, $-1 \le$ `lo` $<$ `hi` $\le 1$; `window_s` 0 to count until
cleared, or 1 or 10 to count over the last seconds; `hold` true to stop counting and keep what was counted; `seq` the
page's number for the settings, which the messages carry back. A change of `bins`, `lo`, `hi` or `window_s` starts the
histogram again; so does `{"type": "histogram", "action": "clear"}`. Settings out of range are refused, and the reply
says why in the state's `histogram.message`. The page asks for the view `histogram` while its panel is open.

**Counting.** The gateway reads the input stream the scope and the meters read (the filtered one when an input filter is
on, Section 27) with a reader of its own (Section 5), started when a page first asks for the view and stopped when none
does, so that no sample is counted while nobody looks. Each sample of each channel goes into its bin by Eq. (130) of
the plan, the last bin also taking `hi`; samples below `lo` and above `hi` are counted apart, and so are the samples at or
beyond full scale, $|x| \ge 1$. The mean, the deviation and the third and fourth central moments are kept for every
channel, sample by sample, in blocks of `round(0.1 rate)` frames, which combine exactly (plan, Eqs. 132 to 134). Until
cleared, every finished block goes into the total; over the last seconds, the newest 10 or 100 finished blocks are
kept and summed with the block being filled. Frames the reader missed are counted apart.

**Gateway to page.** Binary messages of kind 8 to the pages that ask for the view `histogram`, at most four a second
and only when something was counted since the last: the 32-byte header of Section 8 (`kind` 8, `channels` $C$,
`points` $B$, `flags` bit 0 while held, `x0` = `lo`, `dx` $= \Delta$ = (`hi` $-$ `lo`)/$B$), then six 64-bit floats
(`seq`, the seconds counted, the sample rate, `window_s`, the frames the reader missed, 0), then for each channel
twelve 64-bit floats (the samples counted $N$, the mean $\mu$, the deviation $\sigma$, the RMS, the smallest and the
largest sample, the skewness $\gamma_1$, the excess kurtosis $\gamma_2$, the samples below and above the range, the
samples at or beyond full scale, 0), all in full scale, then the $C \times B$ counts as 64-bit floats, channel by
channel. A statistic that the samples do not define (a deviation of 0 for the skewness and the kurtosis) is NaN.

**State.** `histogram`: `bins`, `lo`, `hi`, `window_s`, `hold`, `seq` and `message` (the reply to the last setting, kept
with its tag as Section 8.3 says).

**Page.** The Meters page has a panel "Histogram of the samples" under the trend plot, closed at first, which asks for
the view only while open. It offers the channels (every input channel in its colour, or one), the range (full scale,
symmetric spans down to $\pm 10^{-5}$ FS in steps of 1, 2 and 5, and Fit, which picks the smallest span that holds
$|\mu| + 6\sigma$ of every channel shown), the bins, the time (until cleared, the last second, the last ten seconds),
the display (counts, probability density or cumulative distribution by Eq. (131) of the plan, on a linear or a
logarithmic axis), the normal curve of Eq. (135), Hold, Clear and Save CSV. Under physical units (Section 22) the
horizontal axis, the statistics and the density take each channel's factor where every channel shown has one in the
same unit, and stay in full scale otherwise. The statistics table follows Section 9.4: fixed column widths in
characters, a row per statistic and a column per channel, each value with a unit slot. Save CSV writes, per bin, its
edges and centre in full scale and in the units shown, and per channel the count, the density and the cumulative
distribution, after header rows with the settings, the statistics and the calibration.

**Checks.** `gateway/checks/histogram_check.cpp`: the bins of a ramp spread evenly over the range hold the same count
each; a sine over whole periods, a square wave and Gaussian noise give the plan's statistics within their sampling
tolerance; samples at the range's edges, below it, above it and at full scale are counted where this section says;
blocks combined equal one pass to $10^{-12}$ relative; the last second holds the newest ten blocks; the message's
layout. `frontend/checks/histogram_page_check.js`: the page reads a message, draws the counts, the density and the
cumulative distribution, the normal curve and the table, picks the Fit span, and asks for the view while the panel is
open.

"""
rep("""## References
""", section + """## References
""")
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("edited", p)
