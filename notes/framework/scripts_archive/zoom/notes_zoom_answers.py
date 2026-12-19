"""Plan Section 99.7: the user's answers to the first questions of Section 99.6 and the design they settle: design B
tapping a demodulator of the bank, shown one at a time in a window of its own with a foldable spectrogram and 3D view,
its centre set from the window (typed, a tone, a PLL, the spectrum's cursor); the user's design of a record that
sharpens as it fills (a ring of the newest N, a worker thread transforming the newest n at a fixed rate, a progress
bar; Eq. 377, Figure 265); the rejection of 140 dB the user chose, how it is designed and what it covers against the
measured noise of one line (Eq. 378, Tables 225 and 226); and the questions still open. The archive's row. Each edit
replaces text that must occur exactly once; nothing is written unless every edit applies. Run from the repository's
root.
"""
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")
README = Path("notes/framework/scripts_archive/README.md")

SECTION = r"""
### 99.7 The user's answers: design B on a demodulator of the bank, a record that sharpens, 140 dB

The user answered the first four questions of Section 99.6 and part of the next ones, and added two designs of their
own.

- **Design B**, the lock-in's IQ demodulation followed by a decimation of the zoom's own.
- **It taps a demodulator of the bank.** The zoom takes the product of Eq. (370) of a demodulator before its sections,
  with that demodulator's reference, harmonic and input. The lock-in's own output, history and log stay as they are,
  and the bank runs while the zoom does.
- **A window of its own**, as the 3D waterfall and the X–Y display have. It shows the zoom of one demodulator at a
  time, chosen in the window, with a spectrogram and a 3D view of its own that fold away.
- **The centre set from the window**: typed (the demodulator's fixed oscillator), locked to a generator tone,
  following a PLL, or taken from the main page's spectrum cursor. The window changes the tapped demodulator's
  reference, and the Lock-in page follows, as the pages follow one another.
- **A rejection of 140 dB**, with its design and its justification written here.

**A record that sharpens as it fills (the user's design, Figure 265).** A long record would show nothing until it is
full: 43.7 s for 1600 lines at $m = 10$, and hours at the narrowest spans (Table 223). The user's design puts the
chain's outputs into a ring that holds the newest $N$. A worker thread, not the engine's processing thread, wakes at a
fixed rate, about 10 Hz, takes the newest $n$ samples, $n$ being those since the last reset up to $N$, and transforms
them whether or not the ring is full; a progress bar in the window shows $n/N$. With fewer samples the lines are
broader; as the ring fills they narrow to the record's resolution, and every spectrum on the way is already right in
level. For the newest $n$ samples $z_i$, $i = 0$ to $n - 1$, under the window $w^{(n)}$ of length $n$:

$$
\begin{aligned}
Z_k &= \sum_{i=0}^{n-1} w_i^{(n)}\, z_i\, e^{-i 2\pi k i/N}, &
P_k &= \frac{|Z_k|^2}{\bigl(\sum_i w_i^{(n)}\bigr)^2}, \\
G_k &= \frac{|Z_k|^2}{f_\mathrm{out} \sum_i \bigl(w_i^{(n)}\bigr)^2}, &
\delta f &= B_\mathrm{enbw}\,\frac{f_\mathrm{out}}{n},
\end{aligned} \tag{377}
$$

with $k$ the line, at $f_z + k\,f_\mathrm{out}/N$, the samples padded with zeros to $N$; $P_k$ a line's power, so that
a sine's line reads its rms amplitude squared whatever $n$ (with the $\sqrt{2}$ of Eq. 370); $G_k$ the density; and
$\delta f$ the resolution, $B_\mathrm{enbw}$ being the window's noise bandwidth in bins. The lines keep their spacing
$f_\mathrm{out}/N$ while $\delta f$ falls from $B_\mathrm{enbw} f_\mathrm{out}/n$ to $B_\mathrm{enbw} f_\mathrm{out}/N$.
Once the ring is full, each update transforms the newest $N$, a record that moves on by $f_\mathrm{out}/10$ samples at
10 Hz: at $m = 10$, $46.875/10 = 4.7$ samples of 2048, so that successive updates share 99.8 % of their samples.

What can happen. The worker never holds the processing thread: that thread only writes the ring, and the worker copies
the newest $n$ under a counter that tells it whether the ring moved during the copy, and copies again if it did. A
reset (a new centre, span or reference, a break in the data, a reopened input) empties the ring after the chain's
settling, and the bar starts again. At the widest spans the ring fills faster than the updates come (at $m = 2$, 2048
samples in 0.17 s), and each update simply takes the newest $N$. Averaging and the spectrogram's rows over records that
overlap need a rule of their own, still open below.

![Figure 265](figures/framework_zoom_record.png)

*Figure 265. The user's design of the zoom's record: the chain's outputs in a ring of the newest $N$; a worker thread
that wakes at a fixed rate and transforms the newest $n$, the window over $n$ and the samples padded to $N$; the lines
relayed to the zoom window with its progress bar, spectrogram and 3D view; a reset that empties the ring. Chosen: the
display sharpens as the record fills, and no transform holds the processing thread. Left open: the update rate, the
averaging and the spectrogram's rows over overlapping records. Drawing: `scripts_archive/zoom/fig_zoom_designs.py`.*

**The rejection of 140 dB: how it is designed.** Each stage is the equiripple half-band of Eq. (373), designed by the
Remez exchange (`scipy.signal.remez`) in double precision, and lengthened by one more pair of taps in $G$ at a time
until its response, evaluated at $2^{17}$ frequencies, is at least 140 dB down over its whole stopband. Table 225
gives the result. The last stage grows from 55 to 83 taps, 22 multiplies per real output, and the chain costs 8.11
multiplies per input sample at $m = 10$, against 8.05 at 100 dB. Its delay grows to 25.2 output periods and its
settling to 50: 1.07 s at $m = 10$, 2.5 % of a 1600-line record. At 160 dB the last stage would need 95 taps and the
chain 8.21 multiplies; at 180 dB the Remez exchange in double precision no longer converges for the last stage.

*Table 225. The equiripple half-band stages of design B by their distance $d$ from the chain's end, for 140 dB, the
user's choice, and for 160 dB: length, multiplies per real output and the rejection reached. Source:
`scripts_archive/zoom/zoom_design_numbers.py`, `research_records/zoom/zoom_design_numbers.txt`.*

| $d$ | $L$ at 140 dB | Multiplies | Rejection (dB) | $L$ at 160 dB | Multiplies | Rejection (dB) |
|---|---|---|---|---|---|---|
| 0 | 83 | 22 | 144.9 | 95 | 25 | 163.6 |
| 1 | 27 | 8 | 153.2 | 31 | 9 | 173.7 |
| 2 | 15 | 5 | 140.9 | 19 | 6 | 174.3 |
| 3 | 11 | 4 | 143.8 | 15 | 5 | 189.5 |
| 4 | 11 | 4 | 179.8 | 11 | 4 | 179.8 |
| 5 | 7 | 3 | 145.9 | 11 | 4 | 188.0 |
| 6 | 7 | 3 | 170.0 | 7 | 3 | 170.0 |
| 7 and more | 7 | 3 | 194.0 | 7 | 3 | 194.0 |

**Why 140 dB, and what it covers.** A component outside the span that the chain leaves $R$ dB down lands in the span as
a line $R$ dB below its own level. A component far outside the span can cross the earlier stages' transition bands,
folding at each, and meet the stopband of the last stage alone, so that $R$ is what it gets. Whether that line shows
depends on the noise in one line of the zoom: with a density $L_\mathrm{d}$ in dBFS/√Hz and a window of
$B_\mathrm{enbw}$ bins,

$$
L_\mathrm{line} = L_\mathrm{d} + 10 \log_{10}\bigl(B_\mathrm{enbw}\,\Delta f\bigr), \qquad
L_c \le L_\mathrm{line} + R, \tag{378}
$$

the second giving the strongest component $L_c$, in dBFS, whose residue stays under that floor. The Scarlett 2i2's
noise was measured in a loopback 110.4 dB below full scale from 20 Hz to 20 kHz (Section 25, Eq. 48, [S2]), so
$L_\mathrm{d} = -110.4 - 10 \log_{10} 19\,980 = -153.4$ dBFS/√Hz. At $m = 10$, $\Delta f = 22.9$ mHz and Hann's 1.5
bins: $L_\mathrm{line} = -153.4 + 10 \log_{10}(1.5 \times 0.0229) = -153.4 - 14.6 = -168.0$ dBFS, and with
$R = 140$ dB, $L_c \le -28.0$ dBFS. Table 226 gives the other spans.

*Table 226. The noise in one line of design B for 1600 lines at 48 kHz, from the Scarlett 2i2's measured density
(Eq. 378, Hann 1.5 bins, HFT144D 4.5386 bins), and the strongest component outside the span whose residue stays under
it at 140 dB and at 160 dB. Source: `scripts_archive/zoom/zoom_design_numbers.py`.*

| $m$ | Spacing | Floor, Hann (dBFS) | Floor, HFT144D (dBFS) | Strongest at 140 dB, Hann / HFT144D (dBFS) | Strongest at 160 dB, Hann / HFT144D (dBFS) |
|---|---|---|---|---|---|
| 2 | 5.86 Hz | −144.0 | −139.2 | −4.0 / 0.8 | 16.0 / 20.8 |
| 4 | 1.46 Hz | −150.0 | −145.2 | −10.0 / −5.2 | 10.0 / 14.8 |
| 6 | 0.366 Hz | −156.0 | −151.2 | −16.0 / −11.2 | 4.0 / 8.8 |
| 8 | 91.6 mHz | −162.0 | −157.2 | −22.0 / −17.2 | −2.0 / 2.8 |
| 10 | 22.9 mHz | −168.0 | −163.2 | −28.0 / −23.2 | −8.0 / −3.2 |
| 12 | 5.72 mHz | −174.1 | −169.3 | −34.1 / −29.3 | −14.1 / −9.3 |
| 14 | 1.43 mHz | −180.1 | −175.3 | −40.1 / −35.3 | −20.1 / −15.3 |
| 16 | 0.358 mHz | −186.1 | −181.3 | −46.1 / −41.3 | −26.1 / −21.3 |
| 18 | 89.4 µHz | −192.1 | −187.3 | −52.1 / −47.3 | −32.1 / −27.3 |
| 20 | 22.4 µHz | −198.2 | −193.3 | −58.2 / −53.3 | −38.2 / −33.3 |

So 140 dB keeps the chain's residues 45 dB under what the converter itself folds from above half the sample rate, at
least 95 dB down from 0.58 $f_s$ in the CS5381 (Section 26), and 30 dB under the interface's noise over the whole
band, 110.4 dB below full scale: at the widest spans the chain adds nothing that the interface's own imperfections do
not exceed. At fine spacings the floor of one line sinks deeper than 140 dB. A component outside the span stronger than
$L_\mathrm{line} + R$, $-28$ dBFS at $m = 10$ and $-58$ dBFS at $m = 20$ with Hann, can then leave a residue above the
floor, as a line at the place its folded frequency decides: a second tone of a two-tone test, or the test tone itself
when the zoom looks beside it. Keeping the residue of a full-scale component under the floor at every span would need
about 200 dB at $m = 20$, beyond what equiripple design reaches in double precision; 160 dB raises every limit by 20 dB
for 0.1 multiplies more per sample (Table 225).

**Questions still open.**

1. **140 dB or 160 dB** (Tables 225 and 226): 160 dB raises the strongest component kept under the floor by 20 dB,
   for a last stage of 95 taps instead of 83 and a settling of 58 output periods instead of 50.
2. **The record's length**: up to 1600 lines ($N$ = 2048), or up to 12 800 lines ($N$ = 16 384), which takes eight
   times longer to fill at the same span.
3. **The update rate**: fixed at 10 Hz, or set in the window.
4. **Averaging over records that overlap**: exponential over the updates, with a time constant; or RMS over completed
   records only, one each $T$, the display between them showing the record still filling; or both.
5. **The spectrogram's and the 3D view's rows**: one per update, rows that share most of their samples; or one per
   completed record, $T$ apart and independent.
6. **The levels**: also dB relative to the centre line, dBc and dBc/Hz, for sidebands and the noise near a carrier.
7. **Later or now**: a zoom of a recording, and a generator source shifted into the span.
"""

ROW = """| `zoom/notes_zoom_answers.py` | Plan Section 99.7: the user's answers (design B on a demodulator of the bank, a window of its own with a foldable spectrogram and 3D view, the centre set from the window), the user's record that sharpens as it fills (Eq. 377, Figure 265), the 140 dB design and its justification against the measured noise of one line (Eq. 378, Tables 225 and 226), the questions still open; this row. | Historical |
"""


def edit_plan(s):
    if "### 99.7 The user's answers" in s:
        raise SystemExit("already written: nothing changed")
    end = "    shifted into the span, as the 35670A's source is [H13, p. 7].\n"
    if not s.endswith(end):
        raise SystemExit("Section 99.6 is no longer the end of the plan: nothing written")
    return s + SECTION


def edit_readme(s):
    after = next(l for l in s.splitlines(keepends=True) if l.startswith("| `zoom/notes_zoom_design.py` |"))
    return s.replace(after, after + ROW)


def main():
    out = []
    for path, fn in ((PLAN, edit_plan), (README, edit_readme)):
        raw = path.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        text = fn(raw.replace("\r\n", "\n"))
        out.append((path, text.replace("\n", "\r\n") if crlf else text))
    for path, text in out:
        path.write_bytes(text.encode("utf-8"))
        print("edited", path)


if __name__ == "__main__":
    main()
