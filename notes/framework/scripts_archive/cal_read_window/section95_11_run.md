The Windows build (`build.ps1 -RunChecks`) compiled with no warning, and all 70 check programs passed:
`calibration_check` with 489 checks, 9 of them new, and `calibration_page_check.js` with 283, 6 of them new. The first
run failed two of the new expectations, both of the check's own making. The case of two seconds 10 ppm apart read
$5.0031 \times 10^{-6}$ against $4.99998 \times 10^{-6}$, $3.2 \times 10^{-9}$ apart: the stand-in's samples are
float32, and each 1 s block repeats the same 48 sample values 1000 times, so their rounding does not average away and
moves the two seconds' ratio by a few $10^{-9}$, far below anything $10^{-5}$ cares about. Its tolerance is now
$10^{-8}$. The clipped reading's reply now has the standard error before "; the input clipped", and the check looks for
both. Not done: a build and the checks on Linux, and a reading of a live tone.
