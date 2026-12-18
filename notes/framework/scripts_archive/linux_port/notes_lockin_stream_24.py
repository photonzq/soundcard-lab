"""framework_plan.md, Section 37.5: the lock-in check's failure of the suite's run, and its fix (fix_lockin_stream_24.py)
with the run that followed on the same loop. The list item rewrapped at 118 columns behind its marker. Run from the
repository's root."""
import pathlib
import re
import textwrap

OLD = """- `lockin_end_to_end_check.py` expects 16 channels in the lock-in stream and gets 24: since 0841e172 the stream carries
  each PLL's frequency (two columns), lock and phase error after the demodulators' $X$ and $Y$ (Section 92), which the
  check, and `interfaces.md`'s description of the lock-in message (kind 4, "`channels` is 16"), do not yet say.
"""
NEW_TEXT = """`lockin_end_to_end_check.py` expected 16 channels in the lock-in stream and got 24: since 0841e172 the stream carries
each PLL's frequency (two columns), lock and phase error after the demodulators' $X$ and $Y$ (Section 92), which the
check, and `interfaces.md`'s description of the lock-in message (kind 4), did not yet say. Both say 24 now
(`scripts_archive/linux_port/fix_lockin_stream_24.py`), and the check also finds both PLLs NaN while off and, with
PLL 1 locked on the 1.5 kHz tone, its frequency $f_\\mathrm{hi} + f_\\mathrm{lo}$ in the stream's last frame within
0.0008 Hz of the tone and 0.0007 Hz of the snapshot's, its lock 1, its phase error under the lock limit, and PLL 2
NaN. On the same loop it passes in full."""


def item(text):
    t = " ".join(l.strip() for l in text.split("\n"))
    t = re.sub(r"\$[^$]+\$", lambda m: m.group(0).replace(" ", "\x00"), t)
    t = re.sub(r"`[^`]+`", lambda m: m.group(0).replace(" ", "\x01"), t)
    lines = [l.replace("\x00", " ").replace("\x01", " ")
             for l in textwrap.wrap(t, 118, break_long_words=False, break_on_hyphens=False)]
    return "\n".join(("- " if k == 0 else "  ") + l for k, l in enumerate(lines)) + "\n"


p = pathlib.Path("notes/framework/framework_plan.md")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
if s.count(OLD) != 1:
    raise SystemExit("the lock-in item not found once")
s = s.replace(OLD, item(NEW_TEXT))
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("Section 37.5: the lock-in item updated")
