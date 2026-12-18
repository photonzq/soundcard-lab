"""The notes of the correlation within 0.7 of the record's lags and its delay in the snapshot:
- framework_plan.md: Section 91 appended (Eqs. 340 to 342, Table 213, Figure 235); the numbers are those
  corr_edge_numbers.py and fig_corr_edges.py print, and the checks' as the build printed them;
- interfaces.md, Section 30.1's "Gateway and Files" paragraph: the readout's lag_limit_s and the search within it, the
  correlation trace's new header fields; rewrapped from the first line edited;
- .gitignore: notes/framework/research_records/corr_lag_limit/local/ (the figure's PDF).
Usage: python notes_corr_lag_limit.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def load(rel):
    raw = (root / rel).read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    return raw.decode("utf-8").replace("\r\n", "\n"), crlf


def save(rel, s, crlf):
    (root / rel).write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(rel, "written;", "CRLF" if crlf else "LF")


def once(s, old, new):
    if s.count(old) != 1:
        raise SystemExit(f"{s.count(old)} occurrences of {old[:70]!r}")
    return s.replace(old, new)


def words(text):
    out, cur = [], None
    for w in text.split():
        cur = w if cur is None else cur + " " + w
        if cur.count("$") % 2 == 0 and cur.count("`") % 2 == 0:
            out.append(cur)
            cur = None
    if cur is not None:
        out.append(cur)
    return out


def wrap(text, indent, width=120):
    lines, line = [], indent
    for w in words(text):
        candidate = (line + " " + w) if line.strip() else line + w
        if len(candidate) > width and line.strip():
            lines.append(line)
            line = indent + w
        else:
            line = candidate
    lines.append(line)
    return "\n".join(lines)


def rewrap_from(s, line_anchor, indent):
    i = s.index(line_anchor)
    start = s.rfind("\n", 0, i) + 1
    end = min(e for e in (s.find("\n\n", i), s.find("\n- ", i)) if e != -1)
    return s[:start] + wrap(s[start:end], indent) + s[end:]


SECTION = r"""
## 91. The correlation's lags within 0.7 of the record's range

The main page's Cross-spectrum box, in its two correlation forms, draws the correlation of channel $b$ against channel
$a$ against lag and gives the delay from its peak (Section 51). The user found artifacts at the edges of its lags and
asked that the plot in the side bar and the peak search stop at 0.7 of the range, the range being the one the record
gives, and that a snapshot save the correlation and the delay readout. This section gives their choices, why the
edges go wrong, what was built and the checks.

### 91.1 What the user chose

- **The range** is the one the record gives: from a record of $N$ frames (the FFT length) the engine's correlation row
  holds the lags $-N/4$ to $+N/4$ (`welch_correlation`, `engine/src/spectrum.cpp`). The plot's Whole range and the
  peak search stop at $\pm 0.7\,N/4$: for 8192 frames at 48 kHz, $0.7 \times 2048 = 1433.6$ frames, $\pm 29.87$ ms
  instead of $\pm 42.67$ ms. The Lag range choices of $\pm 10$, $\pm 1$ and $\pm 0.1$ ms stay as they are, unless one
  exceeds the limit.
- **The snapshot** keeps the whole row, from $-N/4$ to $+N/4$, and notes the limit the peak was sought within.
- **The delay readout** goes into the correlation trace's header, beside the form and the record's length.

### 91.2 Why the edges go wrong

The engine divides the inverse transform of the averaged cross-spectrum by the window's circular correlation, so that
the window does not pull the peak towards lag 0. With $w[n]$ the window over the record's $N$ frames,

$$
c_w(\tau) = \frac{\sum_{n=0}^{N-1} w[n]\, w[(n+\tau) \bmod N]}{\sum_{n=0}^{N-1} w[n]^2}, \tag{340}
$$

and the engine divides by $\max(c_w(\tau), 0.001)$. Two effects follow, both growing towards the edges.

**What a true delay reads.** Let channel $b$ be channel $a$ delayed by $\tau > 0$ frames, $a$ white with variance
$\sigma^2$. In one frame, the products $w[n]\,a[n]\cdot w[(n+\tau) \bmod N]\,b[(n+\tau) \bmod N]$ carry the common
signal only where $n + \tau < N$: the $\tau$ samples that wrap round meet samples of $a$ from another time. Their
expected sum is therefore $\sigma^2 \sum_{n=0}^{N-1-\tau} w[n]\,w[n+\tau]$. The plain form divides it by the channels'
power, $\sigma^2 \sum_n w[n]^2$, and by the clipped $c_w(\tau)$, so the delay's peak reads

$$
h_e(\tau) = \frac{\sum_{n=0}^{N-1-|\tau|} w[n]\, w[n+|\tau|]}{\sum_{n=0}^{N-1} w[n]^2 \cdot \max\!\left(c_w(\tau),\ 0.001\right)},
\tag{341}
$$

which is 1 wherever the window's wrapped products are negligible and $c_w(\tau)$ lies above the clip.

**The noise.** For two unrelated white signals of variances $\sigma_a^2$ and $\sigma_b^2$, each frame's sum
$\sum_n w[n]\,a[n]\, w[(n+\tau) \bmod N]\, b[(n+\tau) \bmod N]$ has mean 0 and variance
$\sigma_a^2 \sigma_b^2 \sum_n w[n]^2\, w[(n+\tau) \bmod N]^2$, its terms being independent. Dividing by the power,
$\sigma_a \sigma_b \sum_n w[n]^2$, and by the clipped $c_w(\tau)$, and taking the ratio to the same at lag 0, where
$c_w = 1$, the noise grows by

$$
G_e(\tau) = \frac{\sqrt{\sum_n w[n]^2\, w[(n+\tau) \bmod N]^2}}{\max\!\left(c_w(\tau),\ 0.001\right)\sqrt{\sum_n w[n]^4}}.
\tag{342}
$$

Averaging over frames lowers the noise at every lag alike, so $G_e$ is the same after any number of frames.

*Table 213. Eqs. 340 to 342 for the engine's windows (`window_fill_d`, `engine/src/spectrum.cpp`) and a record of
$N = 8192$ frames, at the limit, $|\tau| = 0.7\,N/4 = 1433$ frames, and at the row's edge, $|\tau| = N/4 = 2048$ frames;
$f_0$ is the first fraction of $N/4$ at which $c_w$ falls to the clip, 0.001. From
`scripts_archive/corr_lag_limit/corr_edge_numbers.py`.*

| Window | $c_w$ at 0.7 | $c_w$ at the edge | $h_e$ at 0.7 | $h_e$ at the edge | $G_e$ at 0.7 | $G_e$ at the edge | $f_0$ |
|---|---|---|---|---|---|---|---|
| Rectangular | 1.000 | 1.000 | 0.825 | 0.750 | 1.00 | 1.00 | none |
| Hann | 0.818 | 0.667 | 0.998 | 0.989 | 1.03 | 1.05 | none |
| Blackman-Harris, 4 terms | 0.686 | 0.460 | 1.000 | 0.999 | 1.01 | 1.03 | none |
| SciPy's flat top | 0.342 | 0.046 | 1.000 | 0.989 | 1.28 | 3.89 | none |
| Blackman-Harris, 7 terms | 0.517 | 0.257 | 1.000 | 1.000 | 1.01 | 1.02 | none |
| HFT90D | 0.318 | 0.026 | 1.000 | 0.988 | 1.31 | 6.25 | none |
| HFT116D | 0.243 | $-0.020$ | 1.000 | $-20.17$ | 1.43 | 121.7 | 0.961 |
| HFT144D (the default) | 0.179 | $-0.049$ | 1.000 | $-49.02$ | 1.61 | 95.6 | 0.894 |
| Albrecht, 7 terms | 0.518 | 0.258 | 1.000 | 1.000 | 1.01 | 1.02 | none |

The flat tops cause the artifacts. Their circular correlation falls fast with lag and, for HFT116D and HFT144D, turns
negative before the row's edge. Past $f_0$, the engine divides by the clip, 0.001, so a true delay at the edge would
read $-49$ with HFT144D, the spectrum's default window, and the noise there is 96 times that at lag 0. The largest,
135, lies just past $f_0 = 0.894$ (Figure 235). Within the limit every tapered window reads a true delay at its full
height, 0.998 of it for Hann, and keeps its noise within 1.61 times that at lag 0 (HFT144D). The rectangular window
differs: it does not taper, so the wrapped samples carry as much weight as the others, and a true delay reads
$1 - |\tau|/N$, 0.825 at the limit, whatever the division. Hann and the 7-term windows are nearly as good at the edge
as at lag 0.

![Figure 235](figures/framework_corr_edges.png)

*Figure 235. The noise of the correlation against lag over its noise at lag 0, $G_e$ of Eq. 342, as the engine computes
it, for a record of $N = 8192$ frames and four of its windows; the shaded lags lie beyond the limit, 0.7 of $N/4$. From
`scripts_archive/fig_corr_edges.py`.*

### 91.3 What was built

**The gateway.** `meas_correlation_peak` (`gateway/src/measure.cpp`) takes the largest lag to seek, `max_lag` frames,
and looks for the value of largest magnitude only among the lags within it. The parabola refines that value only when it
is a local maximum of the magnitude, so that a magnitude still rising at the limit gives the lag there rather than a fit
reaching past it. `kCorrLagFraction` = 0.7 (`gateway/src/measure.h`) sets the limit, $0.7\,N/4$ frames. The readout's
`correlation` gains `lag_limit_s`, that limit in seconds.

**The page.** `drawCorrelation` (`frontend/web/app.js`) draws Whole range over $\pm 0.7\,N/(4 f_s)$, with
`CORR_LAG_FRACTION` = 0.7 beside the gateway's. The shorter Lag ranges stay as they are while within it. No lag beyond
the limit is drawn, even in a zoomed view kept from a longer record. The Cross-spectrum tip gives the limit, the search
within it and what Snapshot keeps.

**The snapshot.** The correlation trace (`trace_correlation`, `gateway/src/files.cpp`), which a snapshot takes whenever
a correlation form is on, keeps the whole row. Its header gains:
- the pair, `a` and `b`, numbered from 0 as in the readout;
- `lag_limit_s`;
- the delay readout from the same row with the same search: `lag_frames`, `delay_s` and `peak`, null without a peak.

The trace's Save CSV on the Files page carries the same header.

**interfaces.md.** Section 30.1's paragraph on the gateway and the Files page gives the readout's `lag_limit_s`, the
search within it, and the trace's new fields.

### 91.4 Checks

- `gateway/checks/main_check.cpp`, "the correlation readout's peak":
  - a sampled parabola at lag 20.4 frames of height 0.6, with artifacts of magnitude 0.95 and 0.99 at lags $-100$ and
    $+100$ of a row of $\pm 100$, gives lag 20.4 and height 0.6 within 0.7 of the lags; over the whole row, the artifact
    at $+100$;
  - a magnitude rising through the limit of 70 lags gives lag 70 exactly and the value there, 0.170, with no parabola;
  - a limit below one lag gives lag 0.
  - All 1026 checks pass.
- `gateway/checks/files_check.cpp`, the correlation trace, with a correlation row of 33 lags ($N = 64$) holding a
  parabola at lag 5.3 frames of height 0.6 and artifacts of magnitude 0.9 and 0.95 at lags $-16$ and $+16$:
  - `correlation.csv` keeps all 33 rows, from $-16/f_s$;
  - its header gives `lag_limit_s` = $11.2/f_s$, `lag_frames` 5.3, `delay_s` $5.3/f_s$, `peak` 0.6, `a` 0 and `b` 1.
  - All 471 checks pass.
- `frontend/checks/page_logic_check.js`:
  - with 8192 frames at 48 kHz, Whole range labels its x axis from $-20$ to 20 ms, none at 30 or 40 ms;
  - a view of $\pm 50$ ms draws the trace from 0.200 to 0.800 of the plot's width, that is to $\pm 29.9$ ms. Without
    the clip it would reach 0.073 and 0.927.
- `build.ps1 -Checks -RunChecks`: the 8 engine diagnostics, the 34 gateway check programs and the 27 page checks pass,
  with no compiler warning.
- Not tried live: a correlation of the real inputs, and a snapshot taken from the page.
"""

s, crlf = load("notes/framework/framework_plan.md")
if "## 91." in s:
    raise SystemExit("framework_plan.md has a Section 91 already")
s = s.rstrip("\n") + "\n" + SECTION
save("notes/framework/framework_plan.md", s, crlf)

s, crlf = load("notes/framework/interfaces.md")
s = once(s, """`"off"`). When `cross_form` is `3` or `4`, `main_readout` adds `"correlation": {"form", "lag_frames", "delay_s",
"peak", "a", "b", "inverted"}` using `meas_correlation_peak` (parabolic three-point interpolation around the value of
largest magnitude, the height keeping its sign, so that an inverted input gives the true lag with a negative height;
fields `null` only for a row that is zero throughout;""",
         """`"off"`). When `cross_form` is `3` or `4`, `main_readout` adds `"correlation": {"form", "lag_frames", "delay_s",
"peak", "lag_limit_s", "a", "b", "inverted"}` using `meas_correlation_peak` (the value of largest magnitude among the lags within `kCorrLagFraction` = 0.7 of $N/4$, `lag_limit_s` being that limit in seconds, framework_plan.md, Section 91; parabolic three-point interpolation around it where it is a local maximum of the magnitude, the height keeping its sign, so that an inverted input gives the true lag with a negative height;
fields `null` only when the lags within the limit are all zero;""")
s = once(s, """`dx = 1 / sample_rate`, column `"correlation"`, unit `""`). With flag bit 10 both traces carry the key
`"second_input": "inverted"`.""",
         """`dx = 1 / sample_rate`, column `"correlation"`, unit `""`; the whole row, from $-N/4$ to $+N/4$). Its header also gives the pair, `a` and `b` (from 0, as in the readout), `lag_limit_s`, and the delay readout from the same row with the same search: `lag_frames`, `delay_s` and `peak`, `null` without a peak (framework_plan.md, Section 91). With flag bit 10 both traces carry the key
`"second_input": "inverted"`.""")
s = rewrap_from(s, """`"off"`). When `cross_form` is `3` or `4`, `main_readout` adds""", "")
save("notes/framework/interfaces.md", s, crlf)

s, crlf = load(".gitignore")
s = once(s, "notes/framework/research_records/fra_dwell/local/\n",
         "notes/framework/research_records/fra_dwell/local/\nnotes/framework/research_records/corr_lag_limit/local/\n")
save(".gitignore", s, crlf)
