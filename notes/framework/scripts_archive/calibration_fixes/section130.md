## 130. Three calibration defects are fixed: a stale design, a unity input changed alone, a lone Match reference

A review of the all-pass phase compensation and the two-channel FRA import (commits bf4e60c5 to 0a7aa9c2, Section
29.4) found three defects that could leave a wrong correction in force without telling the user, and the user asked
to fix them. Each subsection below states what the code did, derives why it was wrong, and records the fix as built
in `gateway/src/calibration.cpp` and `gateway/src/calibration_calc.cpp`. The gateway's `calibration_check` holds each
fix with checks that fail on the code before it (Section 130.4, Table 326). The review's other findings stay open;
Section 130.5 lists them.

### 130.1 A change made with no input stream drops the designs it would leave stale

The equaliser is designed at the input stream's sample rate. With no stream there is no rate, and `fit_channels`
returned success without designing anything. `apply_design` then stored the new settings, but each curve kept its old
sections and the rate they were made at. A design counts as out of date only through its rate: `stale_eq_channels`
marks input $n$ for a new design when

$$
\left| f_{s,d,n} - f_s \right| > 0.5\ \mathrm{Hz} ,
\tag{498}
$$

where $f_{s,d,n}$ is the rate input $n$'s design was made at, 0 without a design, and $f_s$ is the stream's rate.
When the stream opened again at the rate the old design was made at, Eq. (498) was false, and the old sections ran,
and were saved, under the new settings. The gateway's check shows it (Table 326). A curve that falls by 4 dB from
1 kHz to 5 kHz gets five gain sections under Gain only. The stream is then closed and the compensation changed to
Phase only with Linear phase. When the stream opens again at 48 kHz, the old code keeps the five gain sections under
the label Phase only, although the curve's phase is a pure delay of 2 samples and Phase only gives it no section at
all.

As built, `fit_channels` with no stream drops the stored designs of the inputs the change touches. These are the
inputs a design with a stream would fit again (`design_inputs`): the input alone in Gain only or with Linear phase,
and every curve with Match channels or Match + linear phase. Without a design, Eq. (498) holds for each of them when a
stream opens, and `cal_refresh_for_rate` designs them at the stream's rate, as it does after a change of rate
(Figure 391). Until then the state's design fields of those inputs are null. The compensation's reply reads
"compensation on: the equalisers are designed when an input stream opens", where the old code said "compensation on:
no curves" with curves present. Loading a file with no stream still keeps the file's designs, since they were made
with the file's own settings.

Three other ways were weighed. Keeping the sections but marking their rate unknown would trigger the same design at
the opening, but Save would still write sections made for other settings into the file. Refusing every change while
no stream is open would stop the user from editing a calibration with the interface unplugged. Storing with each
design a fingerprint of the settings it was made with, and comparing it at the opening, would keep a design that is
still valid, such as one whose compensation was switched off and on again. It would cost a new field in the file
(calibration_file_format.md), and every setting that shapes a design would have to be in the fingerprint, so one
left out would bring the defect back. The cost of the fix as built is one design when the stream opens, which takes
as long as a design at Apply does with a stream.

![Figure 391](figures/framework_calfix_no_stream_flow.png)

*Figure 391. A change of the compensation or of a curve made with no input stream, as built: the designs it touches
are dropped and made again, for the new settings, when a stream opens.*

### 130.2 The unity input of an FRA ratio stands or falls with its ratio

A two-channel FRA (Section 29.4, "Calibrating two inputs from one splitter") plays one output into both inputs and
measures their ratio. With $C_1(f)$ and $C_2(f)$ the two inputs' responses and $S(f)$ the common output path, the
ratio is

$$
R(f) = \frac{S\,C_1}{S\,C_2} = \frac{C_1}{C_2} ,
\tag{499}
$$

with $S$ cancelled. Importing onto input 1 stores $R$ on input 1 and a unity curve (0 dB, 0°) on input 2, labelled
"FRA unity reference for input 1". Each input's equaliser approximates the inverse of its curve, $H_1 \approx 1/R$
and $H_2 = 1$, so the corrected inputs read

$$
C_1 H_1 = C_1\,\frac{C_2}{C_1} = C_2 , \qquad C_2 H_2 = C_2 ,
\tag{500}
$$

the same response, input 2's as it is, which is what the import is for. The importer already refused a ratio whose
unity curve would replace a measured curve on the other input ("input 2 already has a curve. Use a new calibration or
clear that curve before importing a ratio"). The opposite order was open. When input 2 then took a curve $C_2'$ of
its own (a microphone file, a CSV file or a single-channel loopback), $H_2 \approx 1/C_2'$ while $H_1$ stayed, and
the two inputs differed by

$$
\frac{C_1 H_1}{C_2 H_2} = \frac{C_2}{C_2 / C_2'} = C_2' ,
\tag{501}
$$

the whole of input 2's new curve. Input 1 went on being made equal to input 2's uncorrected response, while input 2
was corrected by its own curve. Clearing the unity curve opened the same way, since nothing then marked input 2 as
bound to the ratio. `clear_ratio_partner` removed only the unity curves that belonged to the input being changed,
never the ratio that a changed unity input belonged to. In the gateway's check the old code took a microphone curve
onto input 2, and a clear of input 2, without a word (Table 326).

As built, the curve on input $u$ is the unity reference of input $h$'s ratio when it is a loopback curve labelled
"FRA unity reference for input $h+1$" and input $h$ holds a curve (`unity_holder`). While that holds, every request
that would change input $u$'s curve is refused: a new curve from FRA, a file or a microphone, a preview of one
(`prepare_ratio`, which all three pass through), and a clear (`curve_settings`). The refusal names both inputs:
"refused: input 2 holds the unity reference of input 1's FRA ratio. Clear input 1's curve, which removes both, or use
a new calibration, before changing input 2's curve". Clearing input 1 removes the ratio and its unity reference
together, as before, and input 2 is then free for a curve of its own (Figure 392). Taking the ratio again onto input 1
stays allowed.

Table 324 sets the refusal beside two other ways to treat a new curve on the unity input. The third way, composing
the curves, is the one that keeps both inputs corrected. With $C_2'$ a measurement of input 2 on its own, input 1's
curve becomes $R\,C_2'$ and its correction $1/(R\,C_2')$, so that

$$
C_1\,\frac{1}{R\,C_2'} = \frac{C_2}{C_2'} , \qquad C_2\,\frac{1}{C_2'} = \frac{C_2}{C_2'} ,
\tag{502}
$$

the same for both inputs, and flat where $C_2' = C_2$. It needs the two curves on one frequency grid, over the band
both cover, and it changes input 1's curve on a request about input 2. The refusal is built because it changes
nothing the user did not ask for, and either of the other ways can replace it later; which one, if any, is the
user's choice.

*Table 324. Three ways to treat a new curve, or a clear, on the unity input of an FRA ratio.*

| Way | Mechanism | Input 1 after a curve $C_2'$ on input 2 | What can go wrong | Status |
|---|---|---|---|---|
| Refuse | `unity_holder` finds the ratio's input; the request is refused and names it | Unchanged; the user clears input 1 first, or starts a new calibration | One more step for the user | Built |
| Replace and drop the ratio | The unity curve is replaced and input 1's ratio removed with it | No curve: input 1 uncorrected | Removes a curve the request did not name | Not built |
| Replace and compose | Input 1's curve becomes $R\,C_2'$, Eq. (502) | Corrected to the same response as input 2 | Joins two grids and bands; changes input 1 on a request about input 2 | Not built; the user's choice |

![Figure 392](figures/framework_calfix_unity_flow.png)

*Figure 392. A new curve, a preview or a clear for the unity input of an FRA ratio, as built: refused while the
ratio's input holds its curve; clearing the ratio's input removes both curves.*

### 130.3 A lone Match reference matches itself and gets no all-pass section

With Match channels the corrected phase of each input $i$ is fitted to the corrected phase of the reference input
$r$, less a common delay (Section 29.4, the second of the phase modes):

$$
\phi_i + \arg H_{M,i} + \arg H_{P,i} = \phi_r + \arg H_{M,r} - \omega d ,
\tag{503}
$$

where $\phi_i$ is input $i$'s curve phase, $H_{M,i}$ its gain sections (peaking and shelving), $H_{P,i}$ its
all-pass sections, $\omega = 2\pi f / f_s$ the frequency in radians per sample, and $d \ge 0$ the added delay in
samples. When the reference is the only input with a curve, $i = r$, and the code fixes $d = 0$, Eq. (503) leaves

$$
\arg H_{P,r} = 0 ,
\tag{504}
$$

so the reference needs no all-pass section: its equaliser is Gain only's in Gain and phase, and none in Phase only.
The old code built the reference's target from its curve alone, without its gain sections; the option that carries
them, `ref_sos_mag`, was set nowhere. It therefore asked the all-pass stage for

$$
\arg H_{P,r} = -\arg H_{M,r} ,
\tag{505}
$$

the gain sections' own phase cancelled, with no added delay, and held back two of the sixteen sections for it.

That target is mostly out of reach, because an all-pass stage with no added delay can only lag. A first-order section
$H(z) = (a + z^{-1})/(1 + a z^{-1})$ with real $|a| < 1$ has, on $z = e^{j\omega}$, the numerator
$a + e^{-j\omega} = e^{-j\omega}(1 + a e^{j\omega})$, and $1 + a e^{j\omega}$ is the conjugate of the denominator
$1 + a e^{-j\omega}$. Its phase is therefore $\theta(\omega) = -\omega + 2\psi(\omega)$ with
$\psi = \arg(1 + a e^{j\omega})$. With
$d\psi/d\omega = \mathrm{Re}[a e^{j\omega}/(1 + a e^{j\omega})] = (a\cos\omega + a^2)/(1 + 2a\cos\omega + a^2)$
the group delay is

$$
\tau(\omega) = -\frac{d\theta}{d\omega} = 1 - \frac{2\,(a\cos\omega + a^2)}{1 + 2a\cos\omega + a^2}
= \frac{1 - a^2}{1 + 2a\cos\omega + a^2} > 0 .
\tag{506}
$$

A second-order section with poles $p$ and $p^*$, $|p| < 1$, is the product of two first-order sections with the
complex coefficients $-p^*$ and $-p$, and the same steps give each a group delay of
$(1 - |p|^2)/|1 - p\,e^{-j\omega}|^2 > 0$. A cascade adds the delays, and its phase is 0 at $\omega = 0$, so

$$
\theta(\omega) = -\int_0^{\omega} \tau(\nu)\, d\nu < 0 \quad \text{for } 0 < \omega < \pi ,
\tag{507}
$$

with $\nu$ the variable of integration: a phase below 0 that falls with frequency. A target that is positive anywhere
in the band, or rises with frequency, is out of its reach.

The gateway's check takes the falling tilt of Section 130.1 and its mirror image, a curve that rises by 4 dB from
1 kHz to 5 kHz (Table 325, Figure 394). Both get five gain sections under Gain only. For the falling tilt the target
of Eq. (505) is $-8.02°$ at 1 kHz, falls to $-11.20°$ at 1495 Hz, and then rises through 0 at 3921 Hz to $+14.15°$ at
5 kHz. It rises over most of the band and ends above 0, so the old code added no all-pass section and reported a phase
error of 14.15°, a missed 1° tolerance on an input that matches itself exactly. For the rising tilt the target is the
same curve with the opposite sign: $+8.02°$ at 1 kHz and $+11.20°$ at 1495 Hz, then falling through 0 at 3921 Hz to
$-14.15°$ at 5 kHz. The old code added two all-pass sections for its falling part, still reported 14.03°, and changed
the equaliser's response by up to $|\Delta H| = 0.0239$ against Gain only's, on 41 frequencies from 20 Hz to 20 kHz.

As built, the caller marks a lone reference (`ref_is_self` in `CalPhaseDesignOptions`). `cal_design_equaliser_ex` then
gives the gain sections the whole section budget, adds no all-pass section and no delay, and reports a phase error of
0 and a phase target of $\arg H_{M,r}$, which the gain sections already give (Figure 393). For both tilts the
equaliser is now Gain only's, $|\Delta H| = 0$ (Table 326). The phase target the design reports with Match channels
now also includes the reference's gain sections whenever a caller passes them, as Eq. (503) has it. No caller passes
them at present, since the joint fit of several inputs in `fit_channels` works out each input's phase with its gain
sections itself.

*Table 325. The phase the old code asked the all-pass stage to give a lone reference, $-\arg H_{M,r}$ of Eq. (505), on
the curves' band, 1 kHz to 5 kHz, and what it did, for the two tilts of the gateway's check at 48 kHz.*

| Curve | At 1 kHz | Extreme in the band | Zero crossing | At 5 kHz | All-pass sections, old code | Phase error reported, old code | As built |
|---|---|---|---|---|---|---|---|
| Falling tilt, +2 dB at 1 kHz to −2 dB at 5 kHz | $-8.02°$ | $-11.20°$ at 1495 Hz | 3921 Hz | $+14.15°$ | 0 | 14.15° | No section, 0°, Gain only's equaliser |
| Rising tilt, −2 dB at 1 kHz to +2 dB at 5 kHz | $+8.02°$ | $+11.20°$ at 1495 Hz | 3921 Hz | $-14.15°$ | 2 | 14.03° | No section, 0°, Gain only's equaliser |

![Figure 393](figures/framework_calfix_lone_ref_flow.png)

*Figure 393. The design of a lone Match reference in Gain and phase, as built: Gain only's gain sections over the
whole budget, its own phase as the target, no all-pass section and no delay.*

![Figure 394](figures/framework_calfix_lone_ref_target.png)

*Figure 394. The old target of the all-pass stage for a lone reference, $-\arg H_M$ of Eq. (505), for the two tilts of
Table 325. A stage with no added delay gives a phase below 0 that falls with frequency, Eq. (507), so neither target
can be met; as built the target is 0 and needs no section.*

### 130.4 Checks hold each fix and fail on the code before it

The gateway's `calibration_check` has 27 new checks in its section 6g, and the refusal check at the end of its
section 6f now expects the new refusal, which names the pair. Built from the gateway of commit 5ca24d20 with the new
check file, 14 of the 610 checks fail, all of them new or changed, and no other; with the fix all 610 pass.
Table 326 lists the 14 with the value each gives. The other new checks hold what must stay as it was. The design made
at the opening runs at 48 kHz, and Gain only's sections are five for both tilts. A ratio onto input 1 is still
refused while input 2 has a curve of its own. Taking the ratio again onto input 1 is accepted, and clearing input 1
removes both curves.

*Table 326. The checks that fail on the code before the fix (commit 5ca24d20), with the value each gives before and
as built; section 6g of `gateway/checks/calibration_check.cpp` unless named.*

| Check | Before the fix | As built |
|---|---|---|
| No stream: the Gain only design is dropped on the change to Phase only | Kept | Dropped |
| No stream: the compensation's reply | "compensation on: no curves" | "compensation on: the equalisers are designed when an input stream opens" |
| No stream: the opening at the same rate asks for a design | No | Yes |
| No stream: gain sections of Phase only after the opening | 5 | 0 |
| Unity: a microphone curve on input 2 | Accepted | Refused |
| Unity: input 2's curve after that request | `mic.csv` | The unity reference of input 1 |
| Unity: a preview of a curve for input 2 | Accepted | Refused |
| Unity: a clear of input 2 alone | Accepted | Refused |
| Unity: input 2's curve after that request | None | The unity reference of input 1 |
| Section 6f: a ratio onto input 1 while input 1 is the unity reference of input 2's ratio | Refused as "input 2 already has a curve" | Refused, naming the pair |
| Lone reference, falling tilt: phase error | 14.15° | 0° |
| Lone reference, rising tilt: all-pass sections | 2 | 0 |
| Lone reference, rising tilt: phase error | 14.03° | 0° |
| Lone reference, rising tilt: $\lvert\Delta H\rvert$ against Gain only's on 41 frequencies | 0.0239 | 0 |

The whole build ran on the Linux computer with `build.sh --run-checks`, from an export of commit 5ca24d20 with the
four changed files laid over it, in a scratch home folder. It compiled with 0 warnings, and its 11 engine diagnostics,
41 gateway check programs and 30 page checks all passed, in 5 minutes. That run used the check file before the rising
tilt was added (605 checks). The final check file, rebuilt there with 0 warnings, passed 610 of 610, as it did on
Windows. The scripts are in `scripts_archive/calibration_fixes/`.

### 130.5 The review's other findings stay open

The review found more than the three defects fixed here. Table 327 lists the rest as the review stated them, for the
user to choose from; none of them is changed by this section, except where the table says so.

*Table 327. The review's findings that this section does not fix, with where each lies and what it can do.*

| Finding | Where | What it can do | Status |
|---|---|---|---|
| An import does not check whether the FRA run was measured through the equaliser in force: the gated result's `equaliser_corrected` flag is not read, the stepped result has no such flag, and the page's note does not say to switch the compensation off | `latest_fra_curve`, the Calibration page's note | Importing the checking run of Section 29.4 stores the residual as the curve, and every later fit is wrong | Open |
| Taking a ratio onto input 1 against another input leaves the old unity curve on the first one | `prepare_ratio` | With three or more inputs the stale unity curve takes part in Match fits; since Section 130.2 it also stays locked until input 1 is cleared | Open |
| Removing a curve, loading a file and importing a ratio fit every curve again, in every mode | `design_inputs` with no input | Removing one curve can be refused because of another input's filter; Load refuses the whole file, factors included, where it loaded with a warning; the unity input gets two sections that do nothing | Open |
| Phase only is refused for the whole file when any curve has no phase | `fit_channels` | A microphone file on a third input blocks Phase only for the other two | Open |
| The phase error is checked only on the 120 to 160 points of the fit | `cal_design_allpass_phase` | A narrow phase swing of an all-pass section could fall between points and hide a large error; plausible, not seen | Open |
| A check cannot fail: "clear removes ratio partner" passes with the unity curve left, since that curve fits to zero sections | `calibration_check.cpp`, section 6f | The clean-up of the unity curve was untested | Covered since Section 130.4: section 6g reads the curve itself |
| Two file round-trip checks compare with the default values; the shared-delay check compares a value with itself; the gain-and-phase check accepts 0.15 dB and 1.2° for 0.1 dB and 1° asked; no check holds the 0.075° of Section 29.4 | `calibration_check.cpp` | Each would pass with the behaviour it names broken | Open |
| Untested: the state's `identity` field, the preview's new fields, the gateway's restore of a run's phase offset, the gateway's import onto the reference input | `calibration_check.cpp` | A change there would pass unseen | Open |
| Two sections are held back in Gain and phase even when the curve has no phase | `cal_design_equaliser_ex` | Two fewer sections for the gain | Open |
| A budget of one section per side lets the matched pair report success with a meaningless error | `cal_design_matched_allpass_pair` | A wrong phase error on the page | Open |
| A hand-edited file with unsorted frequencies is not refused | `parse_cal_file_json` | Interpolation over unsorted points | Open |
| The page shows "N / 16 biquads" even when the Filters page uses sections; a missed phase tolerance shows only in a tooltip; a stale Reference input resets to input 1 without a word | `calibration.html`, `calibration.js` | The page misleads | Open |
| The page's note says to switch FRA normalisation off for a timing skew, though normalisation changes the gain only (Section 115); the Compensation note lost its earlier details; some refusals are vague, such as "choose one of the two measured FRA inputs" | `calibration.html`, `calibration.cpp` | The user is told the wrong step or not which input | Open |
| Notes out of date: Section 29.4 still says the latest single-channel FRA result is taken as the curve; `interfaces.md` Section 22.2 lists only shelving and peaking sections and the old compensation fields; Section 29.4 breaks the notes' conventions (a displayed equation without a number, lines up to 1080 characters, label headings, symbols not defined, no derivation of the phase target) | `framework_plan.md`, `interfaces.md` | Readers of the notes are misled | Open; the phase target is now derived by Eq. (503) |
| Table 56 lost its "Decided" markers, and the user's recorded decision ("the IIR equaliser, so a file's phase is not used") was deleted rather than amended | `framework_plan.md`, Section 29.7 | The decision record no longer shows what the user decided | Open; how to record it is the user's call |
