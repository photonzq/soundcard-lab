### 95.11 The standard error as decided and built

The user chose design A, the standard error measured from the seconds (Eq. 387, Figure 267), given in ppm, in the
reply, the reading cell's title and the state; the cell itself keeps the level.

**The gateway** (`gateway/src/calibration.cpp`). `do_read` keeps the blocks' $x_k$, at most ten, and after their
amplitude mean takes their sample standard deviation $s$ in a second pass over them. A sum of squares would give the
same value with fewer correct digits: at 0.1 FS each square is $10^{-2}$, while at a spread of 1 ppm the squared
deviations are $10^{-14}$, so the rounding of the squares, about $10^{-18}$ each, would leave only four digits of
$s^2$. The reading's `std_error` is $s/(\sqrt{N}\,\bar{x}_\mathrm{A})$, null for one block, and the reply adds
", standard error E ppm" after ", the mean of N readings of 1 s". `ppm_text` writes E to two significant digits
("%.2g"), in whole ppm from 99.5 ppm up, where "%.2g" would turn to an exponent, and as "less than 0.001" below
0.001 ppm. A reading of two seconds whose tone fell from 0.25 to 0.125 FS answers "input 2: -14.540 dBFS at
1000.00 Hz, rms 0.132583 FS, the mean of 2 readings of 1 s, standard error 333333 ppm".

**The page** (`frontend/web/calibration.js`, `calibration.html`). The reading cell's title adds ", standard error E
ppm", written by `ppmText` as `ppm_text` writes it, after ", the mean of N readings of 1 s"; the cell shows the level
as before, so nothing moves. The Input reading panel's information gives $u = s/(\sqrt{N}\,\bar{x})$ with $s$, what it
counts, that a precision of $10^{-5}$ is 10 ppm, and that one second gives none. The Inputs panel's information says
that the tooltip gives the standard error for an average.

**interfaces.md**, Section 22.4: the `read` action's reply and the state's `reading`, which gains `std_error`, a
fraction rather than ppm, null for one block.

**The checks.** `gateway/checks/calibration_check.cpp`:

- two seconds of 0.25 and 0.125 FS give $1/3$, "333333 ppm";
- ten seconds, nine of 0.25 FS and one of 0.125, give $s = \sqrt{0.0140625/9} = 0.0395285$ in peak FS and
  $s/(\sqrt{10} \times 0.2375) = 1/19$, "52632 ppm";
- two seconds 10 ppm apart give $10^{-5}/2/(1 + 0.5 \times 10^{-5})$, "5 ppm";
- three equal seconds give less than $10^{-9}$, "less than 0.001 ppm";
- one second gives null and no standard error in the reply.

`frontend/checks/calibration_page_check.js` checks the title for 3.14 ppm ("3.1"), $1/3$ ("333333"), 99.6 ppm
("100"), $10^{-4}$ ppm ("less than 0.001") and 0.05 ppm ("0.05"), and no standard error for a reading of one second.
