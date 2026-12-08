"""frontend/README.md: the feedback check on hardware. Argument: the repository root."""
import sys

root = sys.argv[1]
path = f"{root}/frontend/README.md"
s = open(path, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
reps = [
    ("`meters_page_check.js`, `meters_page_render_check.py`, `lockin_history_check.js` |",
     "`meters_page_check.js`, `meters_page_render_check.py`, `lockin_history_check.js`, `feedback_end_to_end_check.py` |"),
    ('''takes no frames.
''',
     '''takes no frames.

```powershell
python frontend\\checks\\feedback_end_to_end_check.py --delta-dbfs -12 --delta-seconds 1
```

starts the engine and the gateway, measures the offset from a noise burst, plays a tone and checks a fast demodulator
on it and the controller holding $R$ by the tone's amplitude through the room or a cable: the path gain, a step of the
setpoint up by 6 dB and back (settling, $R$ against the setpoint, the amplitude against setpoint over gain), the hold
when the fast demodulator stops, and the last amplitude kept when the controller stops. It plays sound (the burst, and
a tone of about 25 s at -30 dBFS, at most -14 dBFS); without an accepted offset it references the fast demodulator to
a fixed oscillator at the tone's frequency.
'''),
]
for old, new in reps:
    old = old.replace("\n", nl)
    new = new.replace("\n", nl)
    if s.count(old) != 1:
        raise SystemExit(f"anchor found {s.count(old)} times: {old[:60]!r}")
    s = s.replace(old, new)
open(path, "w", encoding="utf-8", newline="").write(s)
print("patched", path)
