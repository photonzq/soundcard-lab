"""framework_plan.md, Section 84 (Eqs. 315 to 317, Tables 190 and 191, Figure 214): HFT144D, the main page's default
window, checked against its source, [A4] (Heinzel et al. 2002), in its coefficients, its characteristics and the
engine's own spectrum, and the default overlap with it as cases. Appended at the plan's end; refuses to run if a
Section 84 exists. Argument: the repository root.

    python hft144d_notes.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()

SECTION = r"""

## 84. HFT144D, the default window, checked against its source

HFT144D is the main page's default window, the one behind every spectrum, THD+N and noise reading unless the user
picks another, and Section 83.6 had just found that the live readings used the wrong width of its main lobe. The user
asked for a further check of the window itself. This section compares the program's HFT144D with its source, [A4]
(Heinzel, Rüdiger and Schilling 2002), read in full for this window: its definition (Section D.3, pp. 45 and 47,
Eqs. 159 to 161 and 178), its characteristics (Eqs. 179 to 181, p. 47, Table 2, p. 29, and Figure 44, p. 80) and the
definitions behind them (pp. 15 and 18 to 20, Eq. 27). It checks the coefficients, every characteristic [A4] prints,
and the engine's own spectrum, and ends with the default overlap, which this window makes a question.

### 84.1 The definition and the three copies of it

[A4] defines the window over one frame of $N$ samples as (Eqs. 159, 160 and 178)

$$w_j=1-1.96760033\cos z+1.57983607\cos 2z-0.81123644\cos 3z+0.22583558\cos 4z-0.02773848\cos 5z+0.00090360\cos 6z,$$

with $z=2\pi j/N$ and $j=0,\ldots,N-1$: a periodic window, its period exactly the frame. The engine
(`engine/src/spectrum.cpp`, `window_fill_d`), the gateway (`gateway/src/processing.cpp`, `window_values`) and the client
(`frontend/scm_client/processing.py`, `window`) each hold the seven coefficients as $a_0,\ldots,a_6$ without their
signs and evaluate $w_j=\sum_k(-1)^k a_k\cos(2\pi kj/N)$ for $j=0,\ldots,N-1$, the same periodic form. All three hold
exactly the digits of Eq. 178 (`scripts_archive/engine_edits/hft144d_verify.py`). [A4]'s condition for a window
continuous at its ends, $1+\sum_k c_k=0$ (Eq. 161), holds to the last digit:

$$w_0=1-1.96760033+1.57983607-0.81123644+0.22583558-0.02773848+0.00090360=0,$$

computed as $8.9\times10^{-17}$ in double precision.

### 84.2 Every characteristic [A4] prints, from the coefficients

The response of the window of $N$ samples at a frequency $f$ bins from a tone is the sum of its cosines' Dirichlet
kernels,

$$W(f)=\sum_{k=0}^{6}\frac{(-1)^k a_k}{2}\left[D_N(f-k)+D_N(f+k)\right],\qquad D_N(g)=e^{-i\pi g(N-1)/N}\,\frac{\sin\pi g}{\sin(\pi g/N)},\tag{315}$$

exact for every $N$; Table 190 gives what it yields at $N=8192$, the main page's default length, and at $N=2^{20}$,
which agree to every digit shown. The equivalent noise bandwidth follows from the coefficients alone,
$\mathrm{NENBW}=N\sum_j w_j^2/\left(\sum_j w_j\right)^2=1+\sum_{k\ge1}a_k^2/(2a_0^2)$ for a periodic cosine sum:
$a_1^2,\ldots,a_6^2=3.87145106,\ 2.49588201,\ 0.65810456,\ 0.05100171,\ 0.00076942,\ 0.00000082$, their sum
$7.07720958$, so $\mathrm{NENBW}=1+7.07720958/2=4.53860479$ bins against [A4]'s 4.5386 (Eq. 179). The amplitude
error within a bin, $20\log_{10}|W(f)/W(0)|$ for $0\le f\le0.5$ ([A4] p. 15), peaks at $+0.00212982$ dB at $f=0.3203$
bins and is $-0.00213$ dB at half a bin; $+0.00212982$ dB is $100\,(10^{0.00212982/20}-1)=0.02452$ %, against
[A4]'s $e_\mathrm{max}=0.0021$ dB $=0.0245$ % (Eq. 181).

*Table 190. HFT144D's characteristics from the program's coefficients, by Eq. (315) at $N=8192$ and $N=2^{20}$,
against [A4]. Script: `scripts_archive/engine_edits/hft144d_verify.py`.*

| Characteristic | From the coefficients | [A4] | Where in [A4] |
|---|---|---|---|
| Coefficients, engine, gateway and client | Eq. 178's digits | | Eq. 178, p. 47 |
| End value $w_0$ | 0 ($8.9\times10^{-17}$) | 0 | Eq. 161, p. 45 |
| NENBW | 4.53860 bins | 4.5386 bins | Eq. 179 |
| 3 dB width, at −3.000 dB | 4.46981 bins | 4.4697 bins | Eq. 180 |
| Largest amplitude error within half a bin, $e_\mathrm{max}$ | +0.00213 dB at 0.3203 bins, 0.0245 % | +0.0021 dB, 0.0245 % | Eq. 181, Figure 44 |
| First zero | 7.00 bins, no zero before | ±7.00 bins | p. 47 |
| Highest sidelobe | −144.050 dB at 17.50 bins; −144.055 dB at 8.36; −144.065 dB at 7.073 | −144.1 dB at ±7.07 bins | p. 47; 7.073 in Figure 44 |
| Sidelobe drop rate, $n$ in $f^{-n}$, 100 to 1000 bins | 2.994 | 3 | Table 2, p. 29 |
| Recommended overlap, the largest AF − OC | 79.9 % | 79.9 % | p. 47 |
| Amplitude flatness there | 0.9425 | 0.942 | p. 47 |
| Power flatness there | 0.6545 | 0.655 | p. 47 |
| Overlap correlation there | 0.0692 | 0.069 | p. 47; Eq. 27 |

Every characteristic agrees with [A4] to its printed digits but two. The 3 dB width at −3.000 dB is 4.46981 bins
against 4.4697, one unit of the fourth decimal apart; at half power, −3.0103 dB, it would be 4.47434 bins, so [A4]
means −3.000 dB, and the last digit is plausibly that of a width found on a grid. The sidelobes are nearly
equiripple: four lie within 0.12 dB of each other, and with the coefficients as printed to eight decimals the highest
is the one at 17.50 bins, −144.050 dB, while [A4] names the near-in one at 7.073 bins, which these coefficients put at
−144.065 dB. All of them round to [A4]'s −144.1 dB but the highest, which lies 0.05 dB above it; a difference of this
size is what rounding the coefficients to eight decimals can move, and it changes no reading. Two of [A4]'s terms
needed its definitions to be computed rightly: the power flatness adds the windows "quadratically" (p. 19), the root
of the sum of their squares, whose least over its largest is 0.6545 (the same ratio without the root is 0.4284); and
the recommended overlap is where the amplitude flatness less the overlap correlation is largest (pp. 19 and 20).

### 84.3 The engine's spectrum reproduces [A4]'s Figure 44

The coefficients and the formula being right does not show that the engine's spectrum, with its float32 samples, its
FFT and its scaling, gives the readings they imply. `engine/diagnostics/dsp_checks.cpp` now feeds the engine's
spectrum (`welch_power`, one segment of 8192 frames, no average) a tone of 0.5 FS from the generator, in float32, at
chosen offsets from bin 1000, and reads the level $10\log_{10}(2P_k)$ at the bin that shows each point of Figure 44,
against $20\log_{10}0.5$ (`check_hft144d_response`). On a bin's centre it reads 0 dB ($-9\times10^{-9}$ dB); at 0.3203
bins $+0.00212982$ dB, [A4]'s $e_\mathrm{max}$; at half a bin $-0.00212692$ dB; over 0 to 0.5 bins in steps of 0.01
the largest error is 0.00212982 dB; at 2.234906 bins, half the 3 dB width, $-2.9999992$ dB; and at 7.07328 bins, the
near-in sidelobe, $-144.099$ dB against $-144.065$ dB from the coefficients. The 0.034 dB is of the size that the
tone's float32 rounding can add: rounding noise of about $8.6\times10^{-9}$ FS rms reads
$10\log_{10}\left(4\sigma^2\,\mathrm{NENBW}/N\right)=10\log_{10}\left(4\times7.4\times10^{-17}\times4.54/8192\right)=
-187.9$ dBFS in a bin, 181.8 dB below the tone and 37.7 dB below this sidelobe, which it can move by up to
$20\log_{10}\left(1+10^{-37.7/20}\right)=0.11$ dB. Figure 214 shows these points on the response.

![Figure 214](figures/framework_hft144d_check.png)

*Figure 214. HFT144D's response from the program's coefficients at $N=8192$, Eq. (315) (line), with the levels the
engine's spectrum gave for a float32 tone (points, `dsp_checks`) and [A4]'s highest sidelobe and $e_\mathrm{max}$
(dashed). (a) The response to 40 bins: the main lobe, the first zero at 7 bins and the nearly equiripple sidelobes
near −144 dB. (b) The amplitude error within half a bin. Script: `scripts_archive/engine_edits/hft144d_figure.py`.*

### 84.4 The default overlap with this window, as cases

The check raises a question of a setting. The main page's spectrum overlaps its frames by 50 % by default (the
Overlap list offers None, 50, 75, 87.5, 93.75 and 96.875 %), a value suited to Hann; [A4] recommends 79.9 % for
HFT144D, whose weight is concentrated in the middle of the frame (Figure 44's first panel). The weight that the
averaged frames give each sample is measured by [A4]'s amplitude and power flatness, and what the overlap buys in
averaging by the equivalent number of independent averages per frame length of input. For white noise read at one
bin, the power estimates of two frames $m$ hops apart correlate by $\mathrm{OC}_m^2$, the square of the overlap
correlation (Eq. 27 of [A4]) at their overlap $1-mh/N$ (Gaussian noise assumed), so the mean of many frames has the
variance of

$$K_\mathrm{eff}=\frac{N/h}{1+2\sum_{m\ge1}\mathrm{OC}^2\left(1-mh/N\right)}\tag{316}$$

independent ones per frame length of input, $h$ being the hop in samples. The averaged spectrum's relative scatter
falls as $1/\sqrt{K_\mathrm{eff}}$:

$$\frac{\sigma_{r}}{\sigma_{50\,\%}}=\sqrt{\frac{K_\mathrm{eff}(50\,\%)}{K_\mathrm{eff}(r)}}.\tag{317}$$

*Table 191. The Overlap list's choices with HFT144D, at $N=10^5$ (the values do not depend on $N$): [A4]'s amplitude
flatness (AF), power flatness (PF) and overlap correlation (OC), and Eq. (316)'s equivalent independent averages per
frame length. The FFTs per second grow as $N/h$.*

| Overlap | AF | PF | OC | $K_\mathrm{eff}$ per frame length | FFTs per frame length |
|---|---|---|---|---|---|
| None | −0.066 | 0.000 | 0.000 | 1.000 | 1 |
| 50 % (the default) | −0.127 | 0.022 | 0.001 | 2.000 | 2 |
| 75 % | +0.632 | 0.395 | −0.049 | 3.981 | 4 |
| 79.9 % ([A4]'s recommendation, not offered) | +0.943 | 0.655 | 0.069 | 4.923 | 5.0 |
| 87.5 % | +1.000 | 0.989 | 0.465 | 5.556 | 8 |
| 93.75 % | +1.000 | 1.000 | 0.837 | 5.557 | 16 |
| 96.875 % | +1.000 | 1.000 | 0.957 | 5.557 | 32 |

The cases, for the user to choose from:

1. **50 %, as now.** Two equivalent averages per frame length, at two FFTs per frame length. The samples between the
   frames' middles get almost no weight (PF 0.022) and some a negative one (AF −0.127): a transient there is nearly
   missed, and for a given time the averaged spectrum scatters the most of the choices that overlap.
2. **75 %.** 3.981 equivalent averages, 1.99 times those of 50 %, at twice the FFTs: by Eq. (317) the relative
   scatter falls to $\sqrt{2.000/3.981}=0.709$ of that at 50 %.
3. **87.5 %.** 5.556, 2.78 times, at four times the FFTs: the relative scatter falls to $\sqrt{2.000/5.556}=0.600$
   of that at 50 %, and every sample gets nearly the same weight (AF 1.000, PF 0.989). Higher overlaps add nothing
   (5.557) and cost more.

The choice is the user's; nothing was changed.

### 84.5 What was checked

`scripts_archive/engine_edits/hft144d_verify.py` prints every row of Table 190 against [A4] and passes, with each
characteristic computed at two lengths, and Table 191. `engine/diagnostics/dsp_checks.cpp`'s new
`check_hft144d_response` (six checks) and all of `dsp_checks` pass.
"""

p = ROOT / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
if "\n## 84. " in s:
    raise SystemExit("framework_plan.md already has a Section 84: renumber first")
s = s.rstrip("\n") + SECTION
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("framework_plan.md: Section 84 appended")
