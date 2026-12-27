"""fra_impulse_review.md: the user's choice for finding 1 (options B and D), the design of both, and the choices left
open, with the shading's extent from shading_extent.py. Appended at the end of the note.
Usage: python notes_design_bd.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes/framework/fra_impulse_review.md"
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")
if "### Building options B and D" in s:
    raise SystemExit("already there")

ADD = r"""
### Building options B and D

The user chose B together with D. This is how both would work, and the choices left open.

**B, excitation beyond the analysis band, a setting off by default.**

- The page gets the setting in the impulse settings, with an information tip that names the risk to the device and
  the cost in signal-to-noise ratio.
- The gateway sends it with the start (command 73) and keeps it with the FRA settings and the presets.
- The engine plays the excitation from $f_1 2^{-m_\mathrm{low}}$ to $\min(f_2 2^{m_\mathrm{high}},\ 0.45 f_s)$ and
  regularises over that band, so that $B\approx1$ across the analysis band $f_1$ to $f_2$. The analysis band stays the
  user's. The impulse result carries both bands. The MLS is broadband already, so for it only the regulariser's band
  widens.
- The sweep keeps its length, so it spends less time per octave in the analysis band: the in-band signal-to-noise
  ratio falls by $10\log_{10}\bigl(\ln(f_{2,\mathrm{ex}}/f_{1,\mathrm{ex}})/\ln(f_2/f_1)\bigr)$, 0.9 dB for 50 Hz to
  14 kHz against 100 Hz to 10 kHz.

**D, the gate's own error marked.**

- The engine also computes the unity path's band-limited impulse $b=\mathcal F^{-1}\{|X|^2/(|X|^2+\varepsilon)\}$ on the
  same frames as the impulse, from the measurement's own reference spectrum (generated or recorded), and publishes it
  as a third row of the impulse result.
- The gateway gates $b$ with the same gate and phase origin as the impulse, which gives $C_g$ at the same frequencies,
  and sends its gain and phase with the gated curve. The snapshot keeps them.
- The page shades the frequencies of the gated curve, on the magnitude and the phase plots, where $C_g$ departs from
  unity by more than the threshold. An information tip says what the shading means.

Table R3 shows how much of the default band the shading would cover for a unity loopback with the default gate (50 ms
after the peak, 1 ms tapers), for three thresholds. "None" means no shading at that end. The calculation is
`scripts_archive/fra_review/shading_extent.py`.

*Table R3. The frequencies shaded at each end of the band 100 Hz to 10 kHz.*

| Excitation | Gate before the peak | 0.1 dB or 1° | 0.5 dB or 5° | 1 dB or 10° |
| --- | --- | --- | --- | --- |
| 100 Hz to 10 kHz (as now) | 5 ms (as now) | up to 330 Hz, from 9,648 Hz | up to 142 Hz, from 9,974 Hz | up to 125 Hz, from 9,974 Hz |
| 100 Hz to 10 kHz (as now) | 20 ms | up to 202 Hz, from 9,872 Hz | up to 114 Hz, from 9,999 Hz | up to 106 Hz, from 9,999 Hz |
| 50 Hz to 14 kHz (B) | 5 ms (as now) | up to 624 Hz, none at the top | up to 182 Hz, none at the top | none |
| 50 Hz to 14 kHz (B) | 20 ms | up to 123 Hz, none at the top | none | none |

With B and the default gate, a small phase error spreads further up from the low end than without B. The wider band
rings more slowly before the peak, and 5 ms cuts that ringing. 20 ms before the peak removes most of it.

**The choices left open.**

1. **The form of the margin.**
   - (a) Separate low and high margins, in octaves. The low end is where extra excitation can harm a driver, while the
     top end needs only about half an octave and is usually safe to extend.
   - (b) One margin for both ends.
   - (c) A checkbox with a fixed margin of one octave at both ends.
2. **The threshold of the shading.**
   - (a) 0.1 dB or 1°: the curve outside the shading is accurate to laboratory standard, but the shading is wide
     without B.
   - (b) 0.5 dB or 5°: the shading covers only the last few per cent of the band.
   - (c) A page setting, with one of these as its default.
3. **The gate before the peak when B is on.**
   - (a) Leave the gate as the user sets it; D shows any remaining error.
   - (b) With B on, the page's default edge before the peak becomes 20 ms instead of 5 ms. This changes a default only
     in that case, and keeps more noise and any pre-echo before the peak.
   - (c) Make 20 ms the default always. That is option C, which was not chosen.
4. **Where to build it.** The work changes the impulse result (a third row and the excitation band), command 73, the
   gated curve's message, the FRA settings and presets, and the FRA page.
   - (a) In a clone on C:, merged into the Drive checkout by fast-forward when it is done. Other sessions merge into
     the Drive checkout, and one such merge overwrote uncommitted files there during the fixes above.
   - (b) In the Drive checkout, committing each part as soon as its checks pass.
"""
s = s.rstrip("\n") + "\n" + ADD
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("fra_impulse_review.md: the design of B and D and the open choices")
