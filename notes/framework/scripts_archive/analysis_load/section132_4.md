### 132.4 As built, no overlap above 96.875 % reaches the analysis, and each refusal says why

The user chose case A with $k = 32$, refused with a reason. The rule lives in the engine's `spectrum.h`, which the
gateway compiles too: `welch_overlap_ok` takes an overlap from 0 to `kWelchMaxOverlap`, $31/32 = 0.96875$, at which
`welch_hop_from_overlap` gives a hop of exactly $N/32$ for every length from 256 to 524 288 points. Three places apply
it (Figure 397).

- The engine's spectrum command (code 33) refuses a higher overlap from any client with "overlap out of range", its
  detail naming the range and the least hop.
- The gateway refuses a spectrum message with a higher overlap as a whole, so that nothing changes, and gives the reason
  in `spectrum.message`, which the page shows as a refusal: "refused: overlap 99.99 %; the spectrum takes 0 to
  96.875 %, a hop of at least 1/32 of the FFT length". A program's messages through the REST interface go the same way.
- A preset's spectrum section with a higher overlap loads without it, with a note in the load's report, and its other
  settings are set.

The pages' choices are unchanged. The worst load is then the pages' own, the first row of Table 330 for each length: at
most 30.4 % of a core for eight channels at 192 kHz with FFTW and 64.7 % with pocketfft, and the overlap's copy at most
190.5 MB/s at any length; the 31 earlier segments that 96.875 % overlaps lie within the equivalent count's 256. Cases D
and E stay open, for a computer slower than the Linux test computer near those figures.

![Figure 397](figures/framework_overlap_limit_flow.png)

*Figure 397. The spectrum's highest overlap as built: the pages offer overlaps up to 96.875 %; the gateway refuses a
message above it with the reason and loads a preset's section without it, with a note; the engine refuses it from any
client; the analysis keeps a hop of at least 1/32 of the length.*

The checks are `dsp_checks`, five checks of the rule (0.96875 taken; 0.97, 0.9999, $-0.1$ and NaN refused) and one of
the hop at 31/32 over the twelve lengths from 256 to 524 288 points, and `preset_check`'s `check_overlap_limit`, six:
a message at 0.9999 refused whole with its reason, $-0.1$ refused, 0.96875 taken, and a preset's 0.99 left out with a
note while its length loads.

The whole build ran on the Linux computer with `build.sh --run-checks`, from an export of commit 663fe66a with the six
changed files laid over it, in a scratch home folder (`scripts_archive/calibration_fixes/linux_run_checks.sh`). It
compiled with 0 warnings, and its 11 engine diagnostics, 41 gateway check programs and 30 page checks all passed,
`preset_check` with 145 checks, in 5 minutes.
