"""notes/framework/framework_plan.md, Section 23: the calibrator's level in one inline-math span on one line (a
backslash at the end of a line is a hard line break in Markdown, which split the span). Keeps CRLF. Run from the
repository root."""
import pathlib

P = pathlib.Path(r"notes\framework\framework_plan.md")
raw = P.read_bytes()
crlf = b"\r\n" in raw
t = raw.decode("utf-8").replace("\r\n", "\n")
old = (r"With an acoustic calibrator of 94 dB SPL (1 Pa rms, $20 \log_{10}(1/(20" + "\\" + "\n"
       r"\mu\mathrm{Pa})) = 93.98$ dB) on the microphone and the meter reading $L_\mathrm{cal}$ on its channel," + "\n")
new = (r"With an acoustic calibrator of 94 dB SPL (1 Pa rms," + "\n"
       r"$20 \log_{10}(1\ \mathrm{Pa}/20\ \mu\mathrm{Pa}) = 93.98$ dB) on the microphone and the meter reading"
       r" $L_\mathrm{cal}$ on" + "\n"
       r"its channel," + "\n")
assert t.count(old) == 1, t.count(old)
t = t.replace(old, new)
if crlf:
    t = t.replace("\n", "\r\n")
P.write_bytes(t.encode("utf-8"))
print("ok")
