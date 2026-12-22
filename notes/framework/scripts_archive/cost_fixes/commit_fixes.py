"""Commits the four cost fixes on the cost-fixes branch of the local clone, one commit per fix, each with its own files
(git add, then git commit without paths). Run from the clone's root."""
import subprocess

COMMITS = [
    (["gateway/src/measure.cpp"],
     "Readout: the A-weighting's power gains made once per bin spacing and shared by every row of a spectrum and the "
     "spectra that follow at the same settings, instead of evaluated per bin and row (meters_csv_and_dsp_review.md "
     "row 22, performance_review.md C8; plan Section 137). On the Linux test computer two rows of 262 145 bins take "
     "11.1 ms instead of 12.5 and eight 44.7 instead of 50.5; the readings are the same bit for bit. Checks: "
     "main_check\n"),
    (["gateway/src/main_page.cpp", "gateway/src/main_page.h", "gateway/checks/main_check.cpp"],
     "Readout: the waveform readings kept for the scope trace taken, with the frequency hints, rate and channels they "
     "were made with, and the correlation peak for the spectrum taken, so that a stopped, single or held trace is "
     "measured once instead of at every readout, five a second (meters_csv_and_dsp_review.md row 15; plan Section "
     "137). A trace of two channels without a frequency hint costs 0.95 ms at 0.2 s and 48 kHz and 27.5 ms at 1 s "
     "and 192 kHz on the Linux test computer. main_check: a second readout of the same trace measures nothing again "
     "and gives the same text, a new trace is measured again\n"),
    (["engine/src/harmonics.h", "engine/src/harmonics.cpp", "engine/diagnostics/dsp_checks.cpp"],
     "Harmonic fit: each frame adds the 4K + 1 weighted sums of cos(j phi) and sin(j phi), and the factorisation forms "
     "the Gram matrix from them by the product-to-sum identities, instead of adding its 231 products for ten "
     "harmonics at every frame (performance_review.md C11; plan Section 137). On the Linux test computer 1 s at "
     "192 kHz takes 16.2 ms instead of 24.8 (one channel, Hann) and the meters' path 15.1 instead of 28.2. "
     "dsp_checks: on double-precision samples both windows give the amplitudes, phases and constant within 1e-12 FS "
     "(largest 7.4e-15)\n"),
    (["gateway/src/input_filter.cpp", "gateway/checks/filter_check.cpp", "gateway/checks/coeff_import_check.cpp"],
     "Filters page previews: the FIR's response by rotations with the angle taken exactly every 32 taps instead of a "
     "cosine and a sine per tap, and its time responses beyond a million products by overlap-add FFT convolution "
     "instead of the direct sum (performance_review.md C24; plan Section 137). On the Linux test computer a "
     "high-pass at 1 Hz with a Gaussian low-pass of 205 taps at 192 kHz previews in 8.3 ms instead of 37.4 without "
     "the time responses and in 23.2 instead of 206.7 with them. filter_check: both against the plain sums, within "
     "7.3e-15 and 9.2e-16 of the scale. coeff_import_check: the convolved Gaussian's response against its own sum "
     "is held to 1e-8 of its floor at 1e-8 of the peak instead of 1e-9, since in the deep stopband two evaluations "
     "whose angles round differently part by about 5e-17 of the peak\n"),
]


def git(*args, data=None):
    r = subprocess.run(["git", *args], input=data, capture_output=True)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:2])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout.decode()


git("reset", "-q")
for paths, msg in COMMITS:
    git("add", "--", *paths)
    staged = git("diff", "--cached", "--name-only").split()
    if sorted(staged) != sorted(paths):
        raise SystemExit(f"staged {staged}, wanted {paths}")
    git("commit", "-q", "-F", "-", data=msg.encode())
    print(git("log", "-1", "--format=%h %an %s")[:100])
