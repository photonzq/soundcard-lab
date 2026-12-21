r"""framework_plan.md Section 122 (appended at the end): decay views of the FRA page's impulse response in a pop-up of
the Room acoustics panel, as a design with the questions for the user: why they are wanted beside the panel's octave
curves (Figure 374), the three views and their equations (Eqs. 479 to 486, Table 304), what the program has, the two
places they can be computed (Figures 375 and 376), the settings each view needs with the values REW documents as cases
(Table 305), and the questions. The file keeps its line endings; Section 122 must not be there yet.

Usage: python notes_decay_design.py <repository root>"""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
if "\n## 122." in s:
    raise SystemExit("Section 122 is there already")

SECTION = r"""
## 122. Decay views of the impulse response, in a pop-up of the Room acoustics panel (design)

The user asked for the decay views of Table 29, the first of the features still to build (Section 20), as a pop-up of
the FRA page's Room acoustics panel. The panel already resolves the decay in time, but in octaves: one energy decay
(Schroeder) curve for each octave band from 63 Hz to 8 kHz (interfaces.md, Section 13.4). A decay view resolves it in
frequency as finely as its window allows, so that a mode or a resonance that rings longer than its neighbours shows as
a ridge of its own. Room modes inside one octave, and a loudspeaker's resonances over a few milliseconds, are what such
views are for. This section sets out the views, what the program has for them, the two places they can be computed,
and the settings and questions for the user. Nothing is built yet.

### 122.1 The octave's decay curve hides what rings inside the octave

Figure 374 shows a made-up room response with three modes in the 63 Hz octave (44.7 to 89.1 Hz): 50 Hz and 58 Hz,
which ring long ($T_{60}$ = 0.9 s and 0.8 s), and 54 Hz, which dies fast ($T_{60}$ = 0.15 s), over a diffuse tail
($T_{60}$ = 0.4 s). The panel's curve for the octave, panel (a), is one curve: it falls in steps where the modes beat
and passes $-6.8$ dB at 100 ms, $-21.5$ dB at 300 ms and $-41.7$ dB at 600 ms, and nothing in it tells which modes ring.
The slices of a decay view, panel (b), show it at once: at 200 ms the 54 Hz mode lies 30.1 dB below the largest level
of the first slice, while 50 Hz and 58 Hz are only 12.7 dB and 14.9 dB down.

![Figure 374](figures/framework_decay_example.png)

*Figure 374. A made-up room response with modes at 50, 54 and 58 Hz in the 63 Hz octave ($T_{60}$ = 0.9, 0.15 and
0.8 s) over a diffuse tail. (a) The octave's energy decay (Schroeder) curve, as the Room acoustics panel draws it: one
curve for the octave. (b) Slices of a sliding-window decay view (Hann rise 100 ms, 500 ms in all) at five delays: the
54 Hz mode is gone after 200 ms while 50 Hz and 58 Hz decay slowly. Not a measurement. Script:
`scripts_archive/decay_views/fig_decay_example.py`.*

The two are linked exactly. For an octave's band-filtered response $h_b$, the panel's backward integral is the energy of
the spectrum of the response cut at the delay, summed over frequency (Parseval's theorem, Eq. 482 below). So the panel
shows each slice's total over the octave, and a decay view shows how that total is spread over the octave.

### 122.2 Three views: the cumulative spectral decay, the sliding window and the burst decay

**What a slice means.** Let a steady sine $e^{j2\pi f t}$ drive the system until $t = 0$ and stop, $x(t) =
e^{j2\pi f t}\,u(-t)$. The output at a delay $\tau > 0$ is the convolution with the impulse response $h$, in which only
$s > \tau$ meets the sine:

$$
y(\tau) = \int_{-\infty}^{\infty} h(s)\, x(\tau - s)\, ds = \int_{\tau}^{\infty} h(s)\, e^{j2\pi f(\tau - s)}\, ds
= e^{j2\pi f \tau} \int_{\tau}^{\infty} h(s)\, e^{-j2\pi f s}\, ds . \tag{479}
$$

The magnitude of the last integral is the level still coming out at $f$, $\tau$ after the tone stopped. A decay view
plots it, slice by slice, against frequency.

**The cumulative spectral decay (CSD).** The integral of Eq. 479, with a taper $w_L$ that rises over the rise time $T_r$
up to the delay, so that the cut makes no step, and with its right end fixed at $t_0 + T_w$, $t_0$ the impulse's peak
and $T_w$ the window's width:

$$
C(\tau, f) = \int_{\tau - T_r}^{t_0 + T_w} h(t)\, w_L(t - \tau)\, w_R(t)\, e^{-j2\pi f t}\, dt . \tag{480}
$$

Each slice is shorter than the one before, so its frequency resolution worsens as the delay grows; REW calls this its
CSD mode and recommends it where the late response sinks into the noise, for drive units and cabinets
[M6, graph_csd.html].

**The sliding window (waterfall).** The whole window, of fixed width $T_w$, moves with the delay:

$$
W(\tau, f) = \int h(t)\, w(t - \tau)\, e^{-j2\pi f t}\, dt, \qquad \Delta f \approx \frac{1}{T_w} . \tag{481}
$$

Every slice keeps the resolution $\Delta f$ of its width: 500 ms gives 2 Hz, enough for the modes of Figure 374, and
10 ms, a gated loudspeaker measurement, gives 100 Hz. REW draws its waterfall so, with a Hann left side of width $T_r$
ending at the delay and a Tukey 0.25 right side [M6, graph_waterfall.html].

**How the panel's curve and the slices meet.** With a rectangular left edge and the octave's band-filtered response
$h_b$, $C_b(\tau, f)$ is the Fourier transform of $h_b$ cut before $\tau$, and Parseval's theorem gives the panel's
backward integral as that cut response's energy:

$$
E_b(\tau) = \int_{\tau}^{\infty} h_b^2(t)\, dt = \int_{-\infty}^{\infty} \lvert C_b(\tau, f) \rvert^2\, df . \tag{482}
$$

The script of Figure 374 checks it in the discrete form at four cuts, to a relative difference of $2.2 \times
10^{-16}$.

**The burst decay.** The response is convolved, at each frequency $f$, with a complex Morlet wavelet, a sine of
frequency $f$ under a Gaussian of width $\sigma_t$, and the envelope is read on an axis of periods of $f$ rather than
seconds, $n$ periods after the peak $t_0$:

$$
\psi_f(t) = e^{-t^2/(2\sigma_t^2)}\, e^{j2\pi f t}, \qquad B(f, n) = \left\lvert (h * \psi_f)\!\left(t_0 + \frac{n}{f}
\right) \right\rvert . \tag{483}
$$

ARTA computes its burst decay so [M2, p. 119] and REW offers a wavelet of 1/3 or 1/6 octave [M6, graph_waterfall.html].
Here the bandwidth $b$ (in octaves) is taken as the wavelet's $-3$ dB width. The Gaussian's spectrum has the standard
deviation $\sigma_f = 1/(2\pi\sigma_t)$ and its power falls to half at $\pm\sigma_f\sqrt{\ln 2}$, so the $-3$ dB width is
$2\sigma_f\sqrt{\ln 2}$. Setting it equal to the band $f\,(2^{b/2} - 2^{-b/2})$ gives the wavelet's width in periods:

$$
\sigma_t f = \frac{\sqrt{\ln 2}}{\pi\,(2^{b/2} - 2^{-b/2})} . \tag{484}
$$

For $b = 1/3$: $2^{1/6} - 2^{-1/6} = 1.12246 - 0.89090 = 0.23156$, so $\sigma_t f = 0.83255/(\pi \times 0.23156) =
1.144$ periods. For $b = 1/6$: $2^{1/12} - 2^{-1/12} = 0.11559$, so $\sigma_t f = 2.293$ periods. The narrower band
resolves frequency better and time worse.

**Why periods.** A resonance $h(t) \propto e^{-\sigma t} \sin(\omega_d t)$ with $\sigma = \omega_0/(2Q)$ falls over one
period $T_0 = 2\pi/\omega_0$ by $e^{-\sigma T_0} = e^{-\pi/Q}$, in decibels

$$
20 \log_{10} e^{-\pi/Q} = -\frac{20\pi}{\ln 10}\, \frac{1}{Q} = -\frac{27.29}{Q}\ \mathrm{dB\ per\ period}, \tag{485}
$$

the same for every frequency: on a period axis, resonances of equal $Q$ decay alike wherever they lie. $Q = 10$ gives
$-2.73$ dB per period and $Q = 2$ gives $-13.6$ dB per period.

**What a slice's fall says in seconds.** On a time axis a mode of reverberation time $T_{60}$ decays by $3\ln 10/T_{60}$
nepers per second in amplitude, that is

$$
\frac{d L}{d\tau} = -\frac{60}{T_{60}}\ \mathrm{dB/s} . \tag{486}
$$

For the 50 Hz mode of Figure 374, $T_{60} = 0.9$ s gives $-66.7$ dB/s; its slices fall from $-6.0$ dB at 100 ms to
$-25.0$ dB at 400 ms, $-63.3$ dB/s. For 58 Hz, $T_{60} = 0.8$ s gives $-75.0$ dB/s; its slices fall from $-7.3$ to
$-28.3$ dB, $-70.0$ dB/s. Both are 5 to 7 % slower than the mode alone, the window taking in the neighbouring mode's
skirt and the tail.

*Table 304. The three decay views: what moves from slice to slice, their resolution, what they suit and who offers
them.*

| View | What moves | Frequency resolution | Time axis | Suits | Offered by |
|---|---|---|---|---|---|
| Cumulative spectral decay (Eq. 480) | The left edge only; the right end stays | Coarser with each slice, $1/(t_0 + T_w - \tau)$ | Seconds | Drive units and cabinets over a few milliseconds, where the late response is noise | REW's CSD mode [M6, graph_csd.html]; ARTA [M2, §6] |
| Sliding window (Eq. 481) | The whole window, of fixed width | The same in every slice, $1/T_w$ | Seconds | Room modes over hundreds of milliseconds | REW's Fourier waterfall [M6, graph_waterfall.html]; ARTA's STFT sonogram [M2, §6] |
| Burst decay (Eq. 483) | The envelope at each frequency | A fraction of each frequency, $b$ octaves (Eq. 484) | Periods of each frequency | Resonances of different frequencies compared by their $Q$ (Eq. 485) | REW [M6, graph_waterfall.html]; ARTA [M2, p. 119] |

### 122.3 What the program has

- **The impulse response**, kept by the gateway for the run (`g_impulse` in `gateway/src/fra.cpp`), the samples the
  room parameters and the STI are computed from, and fetched by the page for its impulse plot (`/fra/impulse/<run>`,
  `loadImpulse` in `frontend/web/fra.js`).
- **A request answered by the gateway from that impulse:** the gate's frequency response, which the page asks for with
  `{type: "fra", action: "gate", run, revision, ...}` and gets back as `fra_gate` (`fra.cpp`, action `gate`), computed
  with the gateway's FFT (`fft_reald_*`, as in `fra_calc.cpp`).
- **The room parameters' origin**, the first sample within 0.1 s before the peak that reaches $-20$ dB of it, and its
  end, the kept impulse capped at `tail_s` after the origin for sweeps (interfaces.md, Section 13.4).
- **A 3D drawing of slices** one behind another, `frontend/web/wf3d.js`, which the 3D waterfall window (Section 80) and
  the zoom spectrum's 3D view (Section 99.9) share.
- **Floating dialogs** with a title bar to move them by (interfaces.md, Section 9.10), and the STI's Levels dialog as
  the pattern of a pop-up opened from a panel of the FRA page.
- **No FFT in the pages.** None of `frontend/web/*.js` transforms a signal; the pages draw what the gateway computes.

### 122.4 Two places to compute the slices

**Design A, the gateway (Figure 375).** The pop-up sends its view and settings with the run, as the gate does; the
gateway computes the slices from the impulse it keeps and replies with them, levels against frequency, slice after
slice; the page draws them. The work is one FFT per slice for Eqs. 480 and 481, and for the burst decay one FFT of the
response and one inverse FFT per frequency point, its product with the Gaussian of Eq. 483 in the frequency domain. At
48 kHz, with a response of 1 s, 96 points per octave over 10 octaves (960 points) and 51 slices make 51 transforms
of $2^{16}$ for the first two views and 480 inverse transforms for the burst decay at 48 points per octave, run with
the gateway's lock released, as the gate's response is (`fra.cpp` copies the impulse and unlocks for its FFT). The reply of 960 points by 51 slices is 48 960 levels. The checks
are a gateway check program with made-up modes of known $Q$ and $T_{60}$, whose slices must fall as Eqs. 485 and 486
say, and the page's checks of the pop-up.

![Figure 375](figures/framework_decay_gateway.png)

*Figure 375. Design A: the gateway computes the slices from the impulse it keeps, on the pop-up's request, as it
computes the gate's response, and the page draws them. Suggested. Script:
`scripts_archive/decay_views/fig_decay_designs.py`.*

**Design B, the page (Figure 376).** The page computes the slices from the samples it fetched. It needs an FFT and a
wavelet transform written in JavaScript, which no page has now, works the slices out again in the browser at each
change of a setting, and has only Node checks with no C++ reference beside them.

![Figure 376](figures/framework_decay_page.png)

*Figure 376. Design B: the page computes the slices in the browser from the samples it fetched for its impulse plot.
Limited by the new transforms in JavaScript and the work at each change. Script:
`scripts_archive/decay_views/fig_decay_designs.py`.*

The suggestion is design A: it keeps the analysis where the gate, the room parameters and the STI are, in C++ with its
FFT, and the page as it is, a view of what the gateway computes.

### 122.5 The pop-up

A button **Decay…** in the Room acoustics panel's heading, beside the band list, opens a floating dialog titled "Decay
views" (interfaces.md, Section 9.10), as the STI's Levels dialog opens from its panel. It holds the view (Table 304),
its settings (Table 305), the plot and a cursor readout of the frequency, the delay (or periods) and the level. It
shows the measurement whose room parameters the panel shows, and it is hidden with the panel in stepped mode, since a
decay view needs an impulse response. The questions of Section 122.6 decide which views, where they are computed, how
they are drawn, what frequency range they take, and the settings' values.

*Table 305. The settings each view needs, with the values REW's documentation gives as cases. The program's values are
the user's to set (none is chosen here).*

| Setting | View | REW's documentation | Here |
|---|---|---|---|
| Rise time $T_r$, the left side's width | CSD, sliding window | 100 ms by default, "aimed at revealing room resonances"; 1.0 ms or lower for drive units and cabinets [M6, graph_csd.html] | To set |
| Window width $T_w$ | CSD, sliding window | Sets the resolution, shown beside it; around 10 ms for drive units [M6, graph_csd.html] | To set |
| Time range and slices | CSD, sliding window | The slice interval is the range over the slices less one: 300 ms and 51 slices give 6 ms [M6, graph_waterfall.html] | To set |
| Points and smoothing | CSD, sliding window | 96 points per octave, 1/48 octave smoothing at least, up to 1/3 octave [M6, graph_csd.html] | To set |
| Bandwidth $b$ | Burst decay | 1/3 or 1/6 octave [M6, graph_waterfall.html] | To set |
| Span in periods and slices | Burst decay | An example of 40 periods in 201 slices, 0.2 periods apart; 48 points per octave from 10 Hz [M6, graph_waterfall.html] | To set |
| Level range | All | The colour scheme's top, bottom and range [M6, graph_waterfall.html] | To set |

### 122.6 The questions for the user

1. **Which views:** all three of Table 304, or which of them.
2. **Where they are computed:** in the gateway (design A, Figure 375, suggested) or in the page (design B, Figure 376).
3. **How they are drawn:** slices one behind another in 3D with `wf3d.js`, as the 3D waterfall window draws them; the
   slices as curves on one plot, as Figure 374(b); or both, with a switch.
4. **Which frequency range:** the band picked in the Room acoustics table (Broadband the measured band, an octave row
   that octave), or always the measured band, with range fields of the pop-up's own.
5. **The settings' values** of Table 305, and whether the pop-up saves its slices as CSV, as REW exports them.
"""


def wrap_md(text, width=120):
    """Wraps each paragraph and list item at `width` columns without breaking an inline $...$ span; tables, display
    equations ($$ blocks), figures and headings stay as written."""
    out = []
    for block in text.split("\n\n"):
        first = block.lstrip("\n")
        if not first or first.startswith(("|", "$$", "![", "#")) or "\n$$" in block:
            out.append(block)
            continue
        items, cur = [], None
        for line in block.split("\n"):
            st = line.strip()
            if st.startswith("- ") or (st[:1].isdigit() and ". " in st[:4]):
                cur = [st]
                items.append(cur)
            elif cur is None:
                cur = [st]
                items.append(cur)
            else:
                cur.append(st)
        lines = []
        for it in items:
            words = " ".join(it).split(" ")
            toks, acc, inside = [], [], False
            for w in words:
                acc.append(w)
                inside ^= (w.count("$") % 2 == 1)
                if not inside:
                    toks.append(" ".join(acc))
                    acc = []
            if acc:
                toks.append(" ".join(acc))
            lead = toks[0].split(" ")[0] if toks else ""
            indent = " " * (len(lead) + 1) if (lead == "-" or (lead[:-1].isdigit() and lead.endswith("."))) else ""
            line = ""
            for t in toks:
                if line and len(line) + 1 + len(t) > width:
                    lines.append(line)
                    line = indent + t
                else:
                    line = t if not line else line + " " + t
            lines.append(line)
        out.append("\n".join(lines))
    return "\n\n".join(out)


s = s.rstrip("\n") + "\n" + wrap_md(SECTION)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print(f"framework_plan.md written ({'CRLF' if crlf else 'LF'})")
