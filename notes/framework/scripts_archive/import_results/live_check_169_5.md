**The live check with the program as packaged.** After many more commits had landed on main, the user asked for both
imports to be tried live with the newest build, the speaker giving an actual response. The Windows package
0.1.0+a23a101 was run as installed: its own engine (both streams shared), its gateway on a free local port serving its
own pages, and a headless Edge driving the pages through their buttons and file inputs
(`scripts_archive/import_results/import_live_check.py`). The FRA page measured the computer's built-in speaker into
its microphone (Surface Omnisonic Speakers to Surface Stereo Microphones, 48 kHz, $-16$ dBFS peak), the user having
agreed that it sounds. It made a stepped run of 30 points from 100 Hz to 10 kHz, which the engine makes 31 by adding
the 1 kHz point that a normalized run needs (`engine/src/fra_run.cpp`), and a swept run of 1443 points after the
gate. All 34 checks of the run passed:

- Save of the stepped run, imported again, gives the same 31 frequencies, gains and phases exactly, and keeps the
  run's SNR.
- The swept run written as an FRD file with six decimals comes back within $5\times10^{-7}$ dB and degrees, with no
  whole turn between the two unwrappings of the phase.
- Its gain alone comes back with the gateway's minimum phase, finite at all 1443 points.
- The FRD import's time response came from the gateway, and the curve fit ran on it without an SNR, weighing its
  points by the floor alone. It found no fit within its bounds: the closest, 20 poles and 20 zeros, has
  $\chi^2/\nu$ = 14 900, so that it misses the points by about $\sqrt{14\,900} \approx 120$ times the floor's 0.3 %
  of $|H|$ on average, as a speaker in a room, whose dense response is no low-order rational function, should give.
- A file with a decimal comma was refused with its reason.

The Impedance page imported a ZMA file of a model loudspeaker, the impedance of its electrical equivalent with
$R_e$ = 6 Ω, $f_s$ = 48 Hz, $Q_{ms}$ = 3.5, $Q_{es}$ = 0.45 and $L_e$ = 0.5 mH at 300 points from 10 Hz to 20 kHz.
The gateway's Save ZMA gave the file back within $9\times10^{-7}$ relative, its CSV named it, and the free-air T/S
capture of it found $R_e$, $f_s$, $Q_{ms}$, $Q_{es}$ and $Q_{ts}$ within $3\times10^{-7}$ relative of the model's. The
page refused a file of 1.2 MiB itself; the gateway refused a file of two columns with its reason while the file before
stayed; and a sweep of the device (the speaker and microphone again, so that its impedance means nothing) replaced the
imported file. Nothing was left running.

Two things the run showed are not faults of the import. The result bar of an imported ZMA file ("Imported from
model-driver.zma at 13:18:22 · 300 points · |Z| and phase as the file gives them, no calibration applied") is longer
than the bar at a width of 1600 px and is cut with an ellipsis, its whole text in its title; a shorter wording would
show whole. And the check first waited for a stepped result's `method` field, which a stepped result does not carry,
since the page takes a result without one as stepped; the check was corrected, not the program.
