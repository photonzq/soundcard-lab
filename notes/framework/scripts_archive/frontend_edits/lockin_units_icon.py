"""The Lock-in page's Units label: its explanation moved from a hover title to an information icon (Section 9.3)."""
import sys
p = sys.argv[1]
t = open(p, encoding="utf-8").read()
old = ('for="li-units" title="The units of the readouts, the statistics and the plots: full scale, or volts or sound '
       'pressure where the calibration (the Calibration page) gives the input\'s factor; a demodulator that cannot be '
       'converted stays in FS rms and its unit says so">Units</label>')
new = ('for="li-units">Units<button type="button" class="info" id="li-units-about-i" data-info="li-units-about" '
       'aria-label="Information">&#xE946;</button><span id="li-units-about" class="info-pop" popover="manual">The units '
       'of the readouts, the statistics and the plots: full scale, or volts or sound pressure where the calibration '
       '(the Calibration page) gives the input\'s factor; each demodulator converts by its input\'s factor and its '
       'equaliser at its frequency. A demodulator that cannot be converted stays in FS rms and its unit says so; '
       'ratios, the fast demodulators, the PLL and the controller stay as they are.</span></label>')
if t.count(old) != 1:
    raise SystemExit("anchor")
open(p, "w", encoding="utf-8", newline="\n").write(t.replace(old, new))
print("done")
