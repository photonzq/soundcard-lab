"""Writes into plan Section 47 why room_acoustics_check failed with gcc, the scatter and bias of the decay times over
1000 rooms (Eqs. 226 to 230, Tables 109 and 110, Figure 153), corrects the Checks paragraph, and adds this work's rows
to the scripts archive's README. Run once from this folder; refuses if an anchor is missing or already replaced."""

from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parent / "framework_plan.md"
README = HERE / "README.md"

OLD_CHECKS = """**Checks.** `gateway/checks/room_acoustics_check.cpp` tests synthetic exponential decays (0.8 s, 0.25 s and 1.2 s) in
broadband and octave bands against closed-form EDT, $T_{20}$, $T_{30}$, $C_{50}$, $C_{80}$, $D_{50}$ and $T_s$; verifies
Lundeby truncation and compensation in white noise at several SNRs (checking the 20 / 35 / 45 dB INR gates and the
still-decaying-tail note); checks the time-reversed filter's $BT < 4$ warning, start-time detection, two-slope
curvature, all-zero and too-short guards, and `fra_room` JSON formatting (54 checks pass, and all 23 gateway check
executables pass). """

NEW_CHECKS = """**Checks.** `gateway/checks/room_acoustics_check.cpp` tests synthetic exponential decays of Gaussian noise ($T = 0.8$ s,
and 0.08 s for the short-decay guard) in the broadband and the octave bands against the closed-form $\\mathrm{EDT}$,
$T_{20}$, $T_{30}$, $C_{50}$, $C_{80}$, $D_{50}$ and $T_s$. It verifies Lundeby's truncation and compensation over noise
floors 60 dB and 30 dB under the start, with the INR gates and the note of a record that ends before the noise. It also
checks the start-time detection, the octave bands' edges, the curvature of a straight decay, the all-zero, partial and
too-narrow guards, the means of 32 independent rooms, and the `fra_room` message and its replay (71 checks pass, and
all 28 gateway check programs pass). Its noise is the same on every compiler, and its statistical tolerances come from
1000 rooms; the next paragraphs say why.
"""

ANCHOR = "**Live results.** On the Windows test computer (Surface Omnisonic Speakers to Surface Stereo Microphones at 48 kHz)"

BLOCK = r"""**Why the check failed with gcc: rooms that differed between compilers, and tolerances under two standard
deviations.** On the Linux computer, built with gcc, `room_acoustics_check` failed, while the same source passed all
its checks when built with MSVC on Windows. The synthetic rooms are Gaussian noise. Its uniform source is `std::mt19937`,
whose output for a given seed the C++ standard fixes. The noise itself came from `std::normal_distribution`, whose
algorithm the standard leaves to the library: libstdc++ (gcc's library) uses Marsaglia's polar method on
`generate_canonical`, and MSVC's library uses its own. The same seed therefore gave different rooms on the two
compilers. Reproducing libstdc++'s generator inside the old check and building it with MSVC fails exactly one of its
54 checks: the mean $T_{30}$ of eight rooms in the octaves from 125 Hz to 8 kHz, whose largest relative error was
0.0549 (the 250 Hz octave, mean 0.844 s) against a tolerance of 0.04. Over the same 1000 seeds, libstdc++'s generator,
MSVC's and the check's new one give the same statistics within their standard errors. At 250 Hz, for example, the bias
of $T_{30}$ is $+0.62$, $+0.54$ and $+0.43$ %, each with a standard error of $0.13$ %. Neither compiler computes anything
wrong. The tolerances had been set on the one set of rooms that MSVC produced, and several of them lay within two
standard deviations of the scatter that any set of rooms has.

**The noise is now the same on every compiler.** The check draws its normal values by the Box–Muller transform from the
raw 32-bit outputs $m_1, m_2$ of `std::mt19937`, which every standard library computes alike:

$$
u_j = \frac{m_j + 1/2}{2^{32}} \in (0, 1), \qquad
z_1 = \sqrt{-2 \ln u_1}\,\cos 2\pi u_2, \qquad
z_2 = \sqrt{-2 \ln u_1}\,\sin 2\pi u_2. \tag{226}
$$

Only `std::log`, `std::cos` and `std::sin` remain library-dependent, and only in the last bit, so both compilers now
compute the same rooms to rounding.

**One room's scatter falls as $1/\sqrt{BT}$.** To set the tolerances from statistics rather than from one draw,
`scripts_archive/room_acoustics_stats.cpp` analyses 1000 independent rooms of the kind the check's full impulse builds.
Each room is a direct sound at 10 ms, 20 dB above the reverberation's start, then the reverberation from 12 ms with
$T = 0.8$ s, a floor 70 dB under it, 20 Hz to 20 kHz at 48 kHz, periodic-noise excitation. Table 109 and Figure 153 give
the results. Over all nine bands, one room's standard deviation of each decay time relative to $T$ follows

$$
\frac{\sigma_X}{T} \approx \frac{k_X}{\sqrt{B\,T}}, \qquad
k_\mathrm{EDT} = 1.58, \quad k_{T_{20}} = 0.80, \quad k_{T_{30}} = 0.50, \tag{227}
$$

where $B = f_2 - f_1$ is the band's width. For an octave of Eq. (168), $B = (10^{0.15} - 10^{-0.15})\,f_m = 0.7046\,f_m$;
for the broadband from 20 Hz to 20 kHz, $B = 19\,980$ Hz. Each $k$ is the mean over the nine bands, which spread from
1.51 to 1.65, 0.78 to 0.81 and 0.49 to 0.52. The decay of a band of noise of width $B$ that lasts about $T$ carries of
the order of $BT$ independent samples, so its relative fluctuations go as $1/\sqrt{BT}$. For the 63 Hz octave,
$B = 0.7046 \times 63.10\ \mathrm{Hz} = 44.46$ Hz and $BT = 35.57$, so $\sigma_{T_{30}}/T = 0.50/\sqrt{35.57} = 0.084$
(measured 0.0836). A longer evaluation range averages more of the decay: $T_{30}$ scatters three times less than
$\mathrm{EDT}$.

**The low octaves read long by about $1/(BT)$.** The mean of $T_{30}$ over the 1000 rooms is longer than $T$, by
$+2.54$ % at 63 Hz, $+1.43$ % at 125 Hz and $+0.43$ % at 250 Hz. These are 10, 7.5 and 3 standard errors, so the bias
is real; in the bands from 2 kHz up it is under 0.1 %. Part of it is Jensen's inequality. The fit returns a slope
$\hat b = b\,(1 + \varepsilon)$ with $\mathrm{E}[\varepsilon] = 0$, and $T = -60/b$ is a convex function of it. To second
order, with $\sigma_T/T \approx \sigma_b/\lvert b\rvert$:

$$
\mathrm{E}[\hat T] = \mathrm{E}\!\left[\frac{-60}{b\,(1 + \varepsilon)}\right]
= T\,\mathrm{E}\!\left[1 - \varepsilon + \varepsilon^2 - \dots\right]
\approx T\left(1 + \frac{\sigma_T^2}{T^2}\right). \tag{228}
$$

With Eq. (227), the relative bias is $\sigma_T^2/T^2 \approx k_{T_{30}}^2/(BT) = 0.25/(BT)$. For the 63 Hz octave it is
$0.0836^2 = 0.70$ %, less than a third of the $2.54$ % measured. The rest comes mostly from
the evaluation range. ISO 3382-1 places the range where the measured curve itself crosses $-5$ and $-35$ dB [AC1], so
the range's ends depend on the same fluctuations that the fit measures. A second estimate, fitted over the fixed window
where the true decay lies between $-5$ and $-35$ dB (70 ms to 470 ms after the start), halves the bias. Least-squares
fits of

$$
\frac{\mathrm{E}[\hat T_{30}] - T}{T} \approx \frac{c}{B\,T}, \tag{229}
$$

weighted by the inverse squared standard errors, give $c = 0.92$ for ISO's range found on the curve itself and
$c = 0.42$ for the fixed window. At 63 Hz, $0.92/35.57 = 2.6$ %, against $2.54 \pm 0.26$ % measured.
The fixed window's $0.42/(BT)$ is still above
Jensen's $0.25/(BT)$ by about $0.2/(BT)$. That excess is $+0.56 \pm 0.26$ % at 63 Hz and $+0.31 \pm 0.18$ % at 125 Hz,
about two standard errors each, and its cause has not been traced. $\mathrm{EDT}$ and $T_{20}$ read longer still at low
$BT$: $+6.6$ % and $+4.4$ % at 63 Hz, $+3.1$ % and $+2.5$ % at 125 Hz. The clarity values have small biases of their
own: $+0.014$ dB for $C_{50}$, $+0.009$ dB for $C_{80}$ and $-0.11$ ms for $T_s$. These come from the direct sound,
which carries 3.6 % of the energy 2 ms before the reverberation; the exact values are those of the exponential alone.
For a real room measured once, the 63 Hz octave's $T_{30}$ at $T = 0.8$ s thus reads about 2.5 % long, which is small
beside one room's scatter of 8 %. Averaging $N$ positions shrinks the scatter by $\sqrt{N}$ but leaves this bias, which
the gateway does not correct. Choosing the range on the curve is what ISO 3382-1 prescribes, so it stays.

*Table 109. One room's scatter and the bias of the mean over 1000 synthetic rooms ($T = 0.8$ s), per band. $\sigma/T$
is one room's standard deviation relative to $T$. The bias of the mean of $T_{30}$ is given over ISO 3382's range on
the curve itself and over the fixed window, each with one standard error, beside Jensen's term
$(\sigma_{T_{30}}/T)^2$ of Eq. (228). Program: `scripts_archive/room_acoustics_stats.cpp`; numbers:
`scripts_archive/room_tolerance_numbers.py`.*

| Band | $B$ (Hz) | $BT$ | $\sigma_\mathrm{EDT}/T$ (%) | $\sigma_{T_{20}}/T$ (%) | $\sigma_{T_{30}}/T$ (%) | Bias of $T_{30}$, ISO range (%) | Bias of $T_{30}$, fixed window (%) | $(\sigma_{T_{30}}/T)^2$ (%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Broadband | 19 980 | 15 984 | 1.26 | 0.62 | 0.41 | $+0.02 \pm 0.01$ | $+0.02 \pm 0.01$ | 0.00 |
| 63 Hz | 44.5 | 35.6 | 26.5 | 13.1 | 8.36 | $+2.54 \pm 0.26$ | $+1.26 \pm 0.26$ | 0.70 |
| 125 Hz | 88.7 | 71.0 | 19.6 | 9.39 | 5.94 | $+1.43 \pm 0.19$ | $+0.66 \pm 0.18$ | 0.35 |
| 250 Hz | 177.0 | 141.6 | 13.6 | 6.74 | 4.29 | $+0.43 \pm 0.14$ | $+0.07 \pm 0.13$ | 0.18 |
| 500 Hz | 353.1 | 282.5 | 9.40 | 4.77 | 3.01 | $+0.33 \pm 0.10$ | $+0.11 \pm 0.09$ | 0.09 |
| 1 kHz | 704.6 | 563.7 | 6.34 | 3.39 | 2.10 | $+0.26 \pm 0.07$ | $+0.15 \pm 0.07$ | 0.04 |
| 2 kHz | 1405.8 | 1124.7 | 4.76 | 2.37 | 1.45 | $+0.05 \pm 0.05$ | $+0.01 \pm 0.04$ | 0.02 |
| 4 kHz | 2805.0 | 2244.0 | 3.26 | 1.69 | 1.06 | $+0.05 \pm 0.03$ | $+0.03 \pm 0.03$ | 0.01 |
| 8 kHz | 5596.8 | 4477.4 | 2.39 | 1.20 | 0.76 | $+0.04 \pm 0.02$ | $+0.03 \pm 0.02$ | 0.01 |

![Figure 153](figures/framework_room_stats.png)

*Figure 153. The scatter and the bias of the decay times over 1000 synthetic rooms ($T = 0.8$ s, the check's full
impulse: a direct sound, a floor 70 dB down, 20 Hz to 20 kHz), against the band's bandwidth-time product $BT$. The
broadband is the point at the right and the octaves from 63 Hz the others. (a) One room's standard deviation of
$\mathrm{EDT}$, $T_{20}$ and $T_{30}$ relative to $T$, with the lines of Eq. (227). (b) The bias of the mean of $T_{30}$,
over ISO 3382's range found on the curve itself and over the fixed window where the true decay lies between $-5$ and
$-35$ dB, with the fits of Eq. (229) and Jensen's term of Eq. (228); the error bars are one standard error. Script:
`scripts_archive/fig_room_stats.py`.*

**The tolerances now come from these statistics.** A statistical check now compares a value from $N$ rooms (one, or the
mean of 32) with the exact one, with the tolerance

$$
\epsilon_\mathrm{tol} = \lvert\beta\rvert + 4\,\frac{\sigma}{\sqrt{N}}, \tag{230}
$$

where $\beta$ is the bias and $\sigma$ one room's standard deviation, both from Table 109 or, for the clarity values,
from the broadband's statistics. A correct analysis then fails any one such check with a probability of at most
$2\,P(Z > 4) = 6.3 \times 10^{-5}$ for any set of rooms. For all 28 such checks together the probability is at most
0.18 %. For the 250 Hz octave and $N = 32$, $\epsilon_\mathrm{tol} = 0.0043 + 4 \times 0.0429/\sqrt{32} = 0.0346$,
which is 0.0277 s at $T = 0.8$ s. Each band is now checked on its own, for one room and as the mean of 32 rooms (eight
before), and the broadband's mean $C_{50}$, $C_{80}$, $D_{50}$ and $T_s$ over the 32 rooms are new checks. Without
noise, $T_{20}$'s tolerance becomes 0.02 s instead of 0.016 s. By Eq. (227) with the unfiltered noise's $B = 24$ kHz,
$\sigma_{T_{20}}/T = 0.80/\sqrt{24\,000 \times 0.8} = 0.58$ %. The old 2 % bound was therefore 3.5 standard deviations,
and the new 2.5 % is 4.3. The $\mathrm{EDT}$ (5 %, 4.4 standard deviations) and $T_{30}$ (2 %, 5.5) bounds stay.
Table 110 sets the old tolerances beside the new ones: about one fresh set of rooms in two (49 %) would have failed at
least one old check. MSVC's set passed; gcc's set lay 3.3 standard errors out at 250 Hz.

*Table 110. The statistical checks of `room_acoustics_check`, before and after. The margin is the tolerance minus
$\lvert\beta\rvert$, in standard deviations of the checked value, at the narrowest band. The chance is that of a fresh,
correct set of rooms failing the check, for Gaussian scatter and independent bands. Numbers:
`scripts_archive/room_tolerance_numbers.py`.*

| Check | Old tolerance | Old margin (sd) | Old chance of failing | New tolerance, Eq. (230) |
|---|---|---:|---:|---|
| One room, $T_{30}$ of the octaves from 250 Hz to 8 kHz | Largest error 5 % | 1.07 (250 Hz) | 33 % | Per band: 17.6 % at 250 Hz to 3.1 % at 8 kHz |
| One room, $T_{30}$ of the 125 Hz octave | 15 % | 2.28 | 1.4 % | 25.2 % |
| One room, $T_{30}$ of the 63 Hz octave | None | — | — | 36.0 % |
| One room, $T_{30}$ of the broadband | 0.04 s (5 %) | 12.2 | 0.00 % | 0.0133 s (1.66 %) |
| Mean of eight (now 32) rooms, $T_{30}$ of the octaves from 125 Hz to 8 kHz | Largest error 4 % | 1.22 (125 Hz) | 12.5 % | Per band: 5.63 % at 125 Hz to 0.58 % at 8 kHz |
| Mean of eight (now 32) rooms, $T_{30}$ of the 63 Hz octave | 8 % | 1.85 | 3.3 % | 8.45 % |
| One room, $C_{50}$ | 0.3 dB | 1.89 | 4.9 % | 0.62 dB; mean of 32: 0.121 dB |
| One room, $C_{80}$ | 0.3 dB | 2.27 | 2.0 % | 0.52 dB; mean of 32: 0.100 dB |
| One room, $D_{50}$ | 0.02 | 2.26 | 1.9 % | 0.035; mean of 32: 0.0068 |
| One room, $T_s$ | 2.0 ms | 2.59 | 0.7 % | 3.03 ms; mean of 32: 0.62 ms |
| All of them | | | 49 % | At most 0.18 % (28 checks) |

"""

README_ROWS = """| `room_acoustics_stats.cpp` | The scatter and bias of `room_acoustics()`'s decay times and clarity over many synthetic rooms of the check's kind (Section 47), with the check's portable generator, libstdc++'s normal distribution reproduced, or the build's own; copy it into `gateway/checks` as a `*_check.cpp` to build it. | Printed; Table 109 via `room_stats_data.py` |
| `room_acoustics_gccnoise.cpp` | `room_acoustics_check.cpp` as it was before its noise was made portable, with libstdc++'s normal distribution reproduced, so that gcc's failure shows on any compiler (the eight-room mean at 250 Hz, 0.0549 against 0.04). | Printed |
| `room_stats_data.py` | The 1000-room statistics as `room_acoustics_stats.cpp` printed them (generator 0, seeds from 20000). | Imported by the two below |
| `room_tolerance_numbers.py` | Check runner (instant): the constants of Eq. (227), the fits of Eq. (229), Jensen's term, and each statistical check's old and new tolerance with its margin and chance of failing. | Tables 109 and 110, Eqs. (227) to (230) |
| `fig_room_stats.py` | One room's scatter of EDT, $T_{20}$ and $T_{30}$ against $BT$, and the bias of $T_{30}$'s mean over ISO's range and the fixed window. | Figure 153, `framework_room_stats` |
| `room_stats_notes.py` | Writes Section 47's paragraphs on the check's failure, the scatter and the bias, corrects its Checks paragraph, and adds these rows. | Historical |
"""


def main() -> None:
    plan = PLAN.read_text(encoding="utf-8")
    crlf = "\r\n" in plan
    text = plan.replace("\r\n", "\n")
    for name, anchor in (("Checks paragraph", OLD_CHECKS), ("Live results", ANCHOR)):
        if text.count(anchor) != 1:
            raise SystemExit(f"anchor '{name}' found {text.count(anchor)} times; nothing written")
    if "\\tag{226}" in text or "*Table 109." in text or "![Figure 153]" in text:
        raise SystemExit("Eq. 226, Table 109 or Figure 153 already taken; renumber first")
    text = text.replace(OLD_CHECKS, NEW_CHECKS)
    text = text.replace(ANCHOR, BLOCK + ANCHOR)
    PLAN.write_text(text.replace("\n", "\r\n") if crlf else text, encoding="utf-8", newline="")

    readme = README.read_text(encoding="utf-8")
    rcrlf = "\r\n" in readme
    rtext = readme.replace("\r\n", "\n")
    if "`room_acoustics_stats.cpp`" in rtext:
        raise SystemExit("README rows already present")
    rtext = rtext.rstrip("\n") + "\n" + README_ROWS
    README.write_text(rtext.replace("\n", "\r\n") if rcrlf else rtext, encoding="utf-8", newline="")
    print("plan and README written")


if __name__ == "__main__":
    main()
