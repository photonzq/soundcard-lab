## 8. A second record with the room's temperature: the phase follows it, the levels only in part

Section 7 left open whether the slow stages are changes of temperature. A second record was therefore taken with a
temperature logger running beside the interface. This section sets the lock-in's levels and phases against the room's
temperature and finds the lag between them. It then separates what the temperature explains from what it does not.
The analysis is `scripts_archive/lockin_temperature.py`, run without arguments. It writes Figures 6 to 8 and prints
every number quoted here. Its printed output is kept with the two records in `research_records/lockin_stability/local/`,
which `.gitignore` keeps out of the repository. The scripts that explored the record first are in
`scripts_archive/lockin_temperature/`.

### 8.1 The second record and the temperature log

**The lock-in record.** `lockin_stream-20261216-211428.csv` holds 348 130 frames, 34 813 s (9.67 h) without a gap,
from 109.0 to 34 921.9 s of the lock-in stream. The capture ran at 192 kHz. Demodulators 1 and 2 read inputs 1 and 2
at 1000 Hz with the same filter as the first record: four sections, $\tau = 0.1$ s, a noise bandwidth of 0.757 Hz.
The Calibration page's compensation was off. The levels are $R_1 = 0.272262$ FS rms ($-11.30$ dBFS) and
$R_2 = 0.465052$ FS rms ($-6.65$ dBFS), so $\rho = R_1/R_2 = 0.585444$. In the 11.6 h record $\rho$ was 0.640219, so at
least one input's gain or the output's level differs between the two records. The file records neither, nor the
wiring.

**The clock.** The lock-in's file carries only the stream's time. Its name carries 21:14:28, the time the page saved
it, which is taken as the time of the last frame. The record then runs from 11:34:15 to 21:14:28.

**The temperature log.** A LogEt 5 THE logger with its external temperature and humidity probe sampled every 60 s from
11:09:58 to 21:13:58, to 0.1 °C. Its time base is UTC−05:00, the computer's local time. Where the probe sat is not
recorded. The two records overlap in 580 of the logger's samples, from 11:34:58 to 21:13:58. In that span the
temperature ran from 23.8 to 27.1 °C, with a mean of 25.30 °C.

**The quantities.** On each of the logger's samples, the script takes the mean of each lock-in quantity over the 60 s
centred on it. The quantities are each input's level relative to its mean, $y$ in ppm (Eq. 1), and the ratio's $y_\rho$
in ppm (Eq. 3). They also include each phase less its mean, in µrad. The temperature is used in two forms: as the
logger read it, and as its 5-min centred moving average, which smooths the logger's 0.1 °C steps.

### 8.2 What the room did, and how the lock-in followed

Figure 6 shows the whole record. From 11:35 to 18:45 the room stayed between 24.4 and 25.5 °C, apart from two short
dips. One reached 23.9 °C at 12:28; the other held 23.8 °C from 18:50 to 18:58. Then the room warmed from 23.8 °C to
26.5 °C at 19:15, 2.7 K in 17 minutes, and to 27.1 °C at 20:05. A last dip at 20:21 reached 25.5 °C and recovered to
26.3 °C within six minutes, and the room stayed at 26.2 to 26.6 °C to the end.

The lock-in shows two different behaviours.

- **Through the seven steady hours**, both levels fell steadily, input 1 by several hundred ppm and input 2 by over
  a thousand, while the room stayed within about 1 K. The phases rose slowly. This fall is not the room's
  temperature.
- **Across the warming at 19:00**, the phases fell sharply and input 1's level rose. Between 18:30–18:40 and
  20:00–20:10 the room's mean rose by 2.43 K. Over the same windows input 1's level rose by 467 ppm and input 2's by
  167 ppm. Input 1's phase fell by 16.21 µrad and input 2's by 9.61 µrad
  (`scripts_archive/lockin_temperature/window_step.py`).

![Figure 6](figures/framework_lockin_temp_record_e2x2_temp.png)

*Figure 6. The second record against clock time. From the top: the room's temperature, as the logger read it and as
its 5-min moving average; each input's level relative to its mean ($y$, Eq. 1); the ratio of the levels ($y_\rho$,
Eq. 3); and each phase less its mean. The lock-in's quantities are means over the logger's 60 s. The dashed lines are
the model of Eq. (18), a straight drift plus the temperature through a first-order lag, fitted to each quantity on its
own, with the coefficients in the notes. The clock assumes the last frame at 21:14:28, the time the file was saved.*

### 8.3 The model, and how the lag is found

A steady drift and the temperature both move the levels, so a plain correlation of a level with the temperature mixes
the two. The zero-lag correlations in Table 3 show this: input 2's level even correlates negatively with the
temperature, because it fell for seven hours and the room warmed only at the end. Each quantity $v$ is therefore
fitted with both terms together:

$$
v(t) = a + b\,(t - \langle t \rangle) + c\,\big[\,T_\tau(t) - \langle T_\tau \rangle\,\big] ,
\tag{18}
$$

with $a$ the mean, $b$ the drift per hour, $c$ the temperature coefficient (ppm/K or µrad/K) and $\langle\cdot\rangle$
the mean over the 580 samples. $T_\tau$ is the logger's temperature through a first-order lag of time constant
$\tau$. This is the temperature of a body that exchanges heat with the room through a single thermal resistance:

$$
\frac{dT_\tau}{dt} = \frac{T - T_\tau}{\tau} , \qquad
T_\tau[k] = T_\tau[k-1] + \big(1 - e^{-\Delta t/\tau}\big)\,\big(T[k] - T_\tau[k-1]\big) ,
\tag{19}
$$

with $\Delta t = 60$ s the logger's interval. The recursion starts at the logger's first sample, 25 minutes before the
lock-in record, and $T_\tau = T$ for $\tau = 0$. A step of the room reaches $T_\tau$ to 63 % after $\tau$, and a steady
ramp arrives late by $\tau$.

**How the lag is found.** For every $\tau$ from 0 to 180 min in steps of 1 min, the script fits $a$, $b$ and $c$ of
Eq. (18) by linear least squares and computes the rms residual. The $\tau$ with the smallest residual is the lag
(Figure 7, top), and $c$ is read at that $\tau$. Too short a $\tau$ makes the model move before the data at the
warming of 19:00 and at the dips; too long a one makes it move after them and rounds the changes too much. The record
fixes $\tau$ mainly through these few fast changes of the room; the seven steady hours tell the fit only about the
drift.

How sharply the residual falls shows how well $\tau$ is fixed:

- For the phases, the residual falls to 18 % (input 1) and 17 % (input 2) of what the drift alone leaves, at
  $\tau = 26$ min for both, and rises steeply on either side.
- For input 1's level the minimum is 39 %, at 13 min. For input 2's level it is a shallow 61 %, at 6 min.
- For the ratio it is 76 %, at 27 min, hardly a minimum at all.

$c$ grows with $\tau$ (Figure 7, bottom), because a longer lag both shrinks and delays the temperature's swings. Table
3 therefore gives, beside $c$ at the best $\tau$, the range of $c$ over every $\tau$ whose rms residual lies within
10 % of the smallest. The residuals are correlated in time, so no formal standard error is quoted.

The fitted $\tau$ holds more than the interface's thermal lag. It includes:

- the lag between the probe's air and the part of the interface that sets each quantity;
- any offset between the logger's clock and the computer's, since the lock-in's clock comes from the file's save
  time and the two clocks were not compared;
- how long the page took to save after the last frame.

A clock offset of a few minutes would move $\tau$ by about as much, and the phases' $c$ by about 1 % per minute
(Figure 7, bottom).

![Figure 7](figures/framework_lockin_temp_lag_e2x2_temp.png)

*Figure 7. How the lag is found. Top: the rms residual of Eq. (18), relative to the rms that a straight drift alone
leaves, for every time constant $\tau$ of the lag. Bottom: the fitted coefficient $c$ relative to its value at the best
$\tau$. Dots mark the $\tau$ with the smallest residual; the phases are dashed. The logger's interval of 1 min is the
step of the scan.*

*Table 3. Each quantity of the second record against the room's temperature. The zero-lag columns use the 5-min moving
average. The fit is Eq. (18) with the lag of Eq. (19). The range of $c$ covers every $\tau$ whose rms residual lies
within 10 % of the smallest.*

| Quantity | Span | Zero lag: $r$, slope | rms, drift alone | $\tau$ (min) | Drift $b$ | $c$ (range) | rms, with the temperature |
|---|---|---|---|---|---|---|---|
| Input 1 level | 904.6 ppm | $+0.199$, $+65.8$ ppm/K | 165.2 ppm | 13 | $-91.5$ ppm/h | $+264.8$ ppm/K ($+240.3$ to $+289.1$) | 64.5 ppm |
| Input 2 level | 1482.0 ppm | $-0.257$, $-174.6$ ppm/K | 138.8 ppm | 6 | $-190.3$ ppm/h | $+179.7$ ppm/K ($+167.5$ to $+206.0$) | 85.1 ppm |
| Ratio $\rho = R_1/R_2$ | 1080.4 ppm | $+0.567$, $+240.4$ ppm/K | 70.1 ppm | 27 | $+98.5$ ppm/h | $+89.4$ ppm/K ($+60.9$ to $+237.2$) | 53.5 ppm |
| Input 1 phase | 23.0 µrad | $-0.623$, $-4.89$ µrad/K | 5.55 µrad | 26 | $+1.49$ µrad/h | $-10.67$ µrad/K ($-11.36$ to $-10.17$) | 1.00 µrad |
| Input 2 phase | 13.6 µrad | $-0.615$, $-2.80$ µrad/K | 3.21 µrad | 26 | $+0.88$ µrad/h | $-6.19$ µrad/K ($-6.53$ to $-5.90$) | 0.53 µrad |

### 8.4 The phase drift is the quadrature signal of Section 5, and it follows the room

Figure 8 shows each quantity against the temperature, coloured by clock time. In the top row, plotted against the
5-min average as measured, the phases trace a loop. Their steady rise in the steady hours and their sharp fall after
19:00 lie on different paths. In the bottom row the fitted drift is removed and the temperature is lagged by 26 min.
Both phases then fall on one straight line across the whole record, the steady hours and the warming alike. The drift
and the lagged temperature together leave 1.00 µrad rms of input 1's span of 23.0 µrad, and 0.53 µrad of input 2's
13.6 µrad.

The two coefficients are not equal, as a delay would make them. Their ratio is the one that Eq. (14) gives for a
quadrature signal $q$ added in the same amount to both inputs:

$$
\frac{c_{\theta,2}}{c_{\theta,1}} = \frac{-6.19}{-10.67} = 0.580 , \qquad \frac{R_1}{R_2} = 0.585 .
$$

The quadrature signal therefore has the temperature coefficient

$$
\frac{dq}{dT} = c_{\theta,i}\,R_i ,
\tag{20}
$$

which gives
$-10.67 \times 10^{-6}\ \text{rad/K} \times 0.272262\ \text{FS} = -2.90 \times 10^{-6}$ FS/K for input 1 and
$-6.19 \times 10^{-6} \times 0.465052 = -2.88 \times 10^{-6}$ FS/K for input 2. The two agree within 1 %. The warming
between the windows of Section 8.2 gives the same picture: the phases fell by 16.21 and 9.61 µrad, a ratio of 0.593.

The slow phase drift of Section 5 is thus this quadrature signal following the room's temperature with a lag of about
26 minutes. It falls by $2.9 \times 10^{-6}$ FS per kelvin, of the same size in full scale on both inputs. The 11.6 h
record's quadrature signal spanned $6.8 \times 10^{-6}$ FS over its block means. At this coefficient that span would
take $6.8/2.9 = 2.3$ K of the room. That record had no thermometer, so the comparison stops there. This second record
does not tell where the coupling sits, any more than the first did.

![Figure 8](figures/framework_lockin_temp_xy_e2x2_temp.png)

*Figure 8. Each quantity of the second record against the room's temperature, coloured by clock time. Top: the
lock-in's 60 s means as measured, against the temperature's 5-min moving average at zero lag, with the correlation $r$
and the least-squares slope. Bottom: the same with the fitted straight drift of Eq. (18) removed, against the
temperature through the fitted lag of Eq. (19); the dashed line is the fitted coefficient $c$. Clock as in Figure 6.*

### 8.5 The levels follow the warming in part, and keep a drift of their own

**The warming.** Both levels rose when the room warmed, input 1 more than input 2. The fit gives $+265$ ppm/K at a lag
of 13 min for input 1 and $+180$ ppm/K at 6 min for input 2. These coefficients rest almost entirely on the one
warming at 19:00 and on the drift being straight. They are therefore less certain than the phases'. The drift and the
temperature together still leave 65 and 85 ppm rms, against 165 and 139 ppm for the drift alone. In Figure 8's bottom
row the early hours leave the line.

**The drift.** Both levels fell through the steady hours: $b = -91.5$ and $-190.3$ ppm/h in the fit, against $-46.4$
and $-78.5$ ppm/h for the 11.6 h record's straight lines. The room did not cause this fall. It may be the interface's
own warming after it was switched on, a change of the output's level, or another slow cause; the record does not say
how long the interface had been on.

**The ratio.** The ratio drifted by $+98.5$ ppm/h, and the temperature explains little of it: the rms falls only from
70 to 53 ppm, and $c$ ranges from $+61$ to $+237$ ppm/K over the taus that fit almost equally well. The ratio's
coefficient is close to the difference of the two inputs' coefficients, $264.8 - 179.7 = 85.1$ ppm/K, as Eq. (3)
leads one to expect.

**The phase against the level.** The two temperature coefficients give the phase's change per ppm of input 1's level,
$-10.67\ \mu\text{rad/K} / 264.8\ \text{ppm/K} = -40$ nrad per ppm. Section 5 found $-26.8$ nrad per ppm in the
11.6 h record, and $-15$ to $-56$ in its single stages. These are consistent with the first record's shared moves
being, at least in part, the same response to the room.

**A shared step at 20:20.** When the room dipped at 20:21, both levels stepped down together and stayed down while the
room recovered within six minutes. Between 20:08–20:18 and 20:24–20:34 input 1's level fell by 118.2 ppm and input 2's
by 122.3 ppm. The ratio moved by only $+4.1$ ppm, and the phases by $+0.65$ and $+0.75$ µrad. A change of the same
fraction on both inputs, with the ratio unchanged, is a change of a gain that both paths share: the output's level, or
a reference that both converter channels use. Eq. (18) does not describe it, since the temperature came back and the
levels did not. What happened at 20:20 is not recorded.

### 8.6 What the second record leaves open

- **Where the probe sat, and the clocks.** A probe on the interface's case, beside the room probe, would show the
  interface's own temperature and its lag behind the room. Comparing the logger's clock with the computer's would
  separate a clock offset from the thermal lag in $\tau$.
- **The levels' drift.** A record from a cold start, with the time the interface was switched on noted, would show
  whether the steady fall is the interface warming up.
- **The step at 20:20.** A note of what happened in the room, or a repeat, would tell whether a draught, a touch or a
  change of the output caused the shared step.
- **The humidity**, which the logger also recorded (37.8 to 52.1 % over its log), is not analysed here.

