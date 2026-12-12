"""The live check of the retune and the knob (frontend/checks/retune_live_check.py) written into the notes:
interfaces.md Section 16.8's checks (the live results on the Windows test computer through the room), Section 8.8
(the value held on the finest digit's grid, the live check of the pages), and frontend/README.md (the check, after the
feedback check).

Argument: the repository root.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def patch(rel, pairs):
    p = ROOT / rel
    s = p.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in pairs:
        old, new = old.replace("\n", nl), new.replace("\n", nl)
        if s.count(old) != 1:
            sys.exit(f"{rel}: not found once: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print("patched", rel)


LIVE_168 = r"""`freq_hz`, and nothing sent for a demodulator beyond the bank.

Live, `frontend/checks/retune_live_check.py`, with the engine and the gateway in shared mode on the Windows test
computer and a tone of 1500 Hz at −30 dBFS from its speakers to its microphones (R about 0.0043 FS rms, −47.4 dBFS):
three demodulators on fixed oscillators at 1500 Hz (four sections of 50 ms, 100 Sa/s) settled, the first was retuned
to 1500.1 Hz and the third was given a Set to 1500.1 Hz for comparison. In three runs the retuned demodulator's
smallest R in the 0.6 s after the retune was 0.995 to 1.000 of its R before, the Set one's 0.000 (it starts again from
0); the phase difference between the retuned demodulator and its untouched twin, which cancels the room's phase wander
and the two clocks' drift, turned at −36.003, −35.984 and −35.999 °/s against $-360\,\delta = -36$ °/s, with an rms
residual of 0.01 to 0.03°; and its line crossed the filter's phase at the new offset,
$4\arctan(2\pi \cdot 0.1 \cdot 0.05) + 360 \cdot 0.1 \cdot 479/48000 = 7.557°$, between the capture times at which
the retune was sent and answered (within 0.06 s of the send), so the oscillator's phase did not jump. The ratio of the
retuned demodulator's R to its twin's was 0.9974 and 0.9980 against $|H(-\delta)| = 0.99803$. The snapshot showed the
retuned demodulator not settled and then settled again, and its reference frequency 1500.1 Hz. A fast demodulator (a
one-period mean and one section of 100 ms) retuned the same way was reported not valid and then valid, its R after
0.93 and 0.99 of its R before (the latest output, not averaged, in the room's noise); a synchronous mean of 10 periods
retuned started again with its reply; the refusals at half the rate and for a demodulator that is off kept the stored
frequency. The pages in a headless Edge: three quick presses of + on the 0.1 Hz digit of the Lock-in page's knob left
1500.4 Hz stored and as the snapshot's reference (the first press sent at once, the last after 50 ms), and the field
showed it once the state had followed.

"""

patch("notes/framework/interfaces.md", [
    ("""`freq_hz`, and nothing sent for a demodulator beyond the bank.

""", LIVE_168),
    ("""Each step writes the field with $d$ decimals and calls the page's `apply`, which does what a typed change of the field
does (Table 8.8).""",
     """Each step writes the field with $d$ decimals and calls the page's `apply`, which does what a typed change of the field
does (Table 8.8). A value between the grid's points is first taken to the nearest one: a step of 1 mHz from 1000.0004
Hz gives 1000.001 Hz, and a step of $10^{-6}$ FS from −29.99 dBFS (0.0316592 FS) gives 0.031660 FS."""),
    ("""screenshots of `scripts_archive/knob/knob_shots.py` (pages served as files, no gateway, no engine) were looked at by eye.""",
     """screenshots of `scripts_archive/knob/knob_shots.py` (pages served as files, no gateway, no engine) were looked at by eye.
Live, in `frontend/checks/retune_live_check.py` (Section 16.8): the Lock-in page's knob in a headless Edge, three quick
presses giving the last value; the main page's tone level stepped by 0.01 dB, accepted by the browser's own field
check and played at −29.99 dBFS, and by $10^{-6}$ FS in its absolute form, played at
$20\\log_{10}(0.031659 + 10^{-6})$ dBFS to $2 \\times 10^{-7}$ dB."""),
])

patch("frontend/README.md", [
    ("""a fixed oscillator at the tone's frequency.

```powershell
python frontend\\checks\\counters_reset_check.py""",
     """a fixed oscillator at the tone's frequency.

```powershell
python frontend\\checks\\retune_live_check.py
```

starts the engine and the gateway, plays a tone of 1500 Hz at -30 dBFS for about 30 s and checks the lock-in's live
retune (interfaces.md, Section 16.8): a demodulator retuned by 0.1 Hz keeps its filter (R does not collapse, as it does
after a Set), its phase against an untouched twin turns at -36 °/s and crosses the filter's phase at the retune moment
(no jump), a fast demodulator and a synchronous mean retuned, and the refusals; then, in a headless Edge with a fresh
profile, the Lock-in page's knob (three quick presses sending the last value) and the main page's tone level stepped by
0.01 dB and by 1e-6 FS (Section 8.8). Its default port is 8779 (port 8769 is held by Windows' own HTTP service on the
test computer).

```powershell
python frontend\\checks\\counters_reset_check.py"""),
])
