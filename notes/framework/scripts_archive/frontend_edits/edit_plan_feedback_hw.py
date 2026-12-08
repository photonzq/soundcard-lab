"""framework_plan.md, Section 24.2 item 3: the controller run on the hardware through the room (feedback_end_to_end_check,
2026-12-08). Argument: the repository root."""
import sys

root = sys.argv[1]
path = f"{root}/notes/framework/framework_plan.md"
s = open(path, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
old = '''3. **The controller.** Built, with the checks of `dsp_checks.cpp` holding $R$ in a simulated loop of 50 ms; not yet
   run on the hardware. A proportional-integral controller'''
new = '''3. **The controller.** Built, with the checks of `dsp_checks.cpp` holding $R$ in a simulated loop of 50 ms, and run
   on the hardware through the room (laptop speakers to its microphones) by `frontend/checks/feedback_end_to_end_check.py`.
   With a pure integral law the loop gain is $G k_i / s$, so it crosses unity at $f_c = G k_i / (2\\pi)$ and a step
   settles to within 10 % in $t_{10} = \\ln 10 / (2\\pi f_c)$ plus the loop time. The run measured the path gain
   $G = 4.08 \\times 10^{-2}$ FS rms per FS peak ($-27.8$ dB, a tone at $-30$ dBFS arriving at
   $R = 1.29 \\times 10^{-3}$ FS rms, spread 11 %) and the loop time 127 ms (Eq. 42 limit 0.98 Hz); for $f_c = 0.3$ Hz
   it set $k_i = 2\\pi \\cdot 0.3 / 0.0408 = 46.2\\ \\mathrm{s^{-1}}$, so $t_{10} = 2.303 / (2\\pi \\cdot 0.3) = 1.22$ s
   plus 0.13 s. A step of the setpoint up by 6 dB settled within 10 % in 1.11 s; over the last second $R$ was 6 % above
   the setpoint and the amplitude $6.03 \\times 10^{-2}$ FS peak against $2R_0/G = 6.32 \\times 10^{-2}$. The step back
   down settled in 0.34 s, $R$ 2 % below the setpoint and the amplitude $2.72 \\times 10^{-2}$ against
   $3.16 \\times 10^{-2}$. With the fast demodulator switched off the controller held, the amplitude kept within 1 %;
   switched off, the tone kept its last amplitude. The room's noise moves both levels by about 10 %, which bounds these
   agreements. A proportional-integral controller'''
old = old.replace("\n", nl)
new = new.replace("\n", nl)
if s.count(old) != 1:
    raise SystemExit("anchor not found")
s = s.replace(old, new)
open(path, "w", encoding="utf-8", newline="").write(s)
print("patched", path)
