"""engine/README.md, "Running": the engine's --pilot-search-s among the options whose crash cases are refused at start,
and what it sets (framework_plan.md, Section 89.9); the paragraph rewrapped at 120 columns. Run from the repository's
root."""
import pathlib
import textwrap

OLD = ("at up to 768 kHz), and a `--poll-ms` outside 0 to 2^31 - 1 (the timer's period is a 32-bit integer). Every other "
       "value")
NEW = ("at up to 768 kHz), a `--poll-ms` outside 0 to 2^31 - 1 (the timer's period is a 32-bit integer), and a "
       "`--pilot-search-s` outside 0 to 10^6 s (the bound Align time has too, keeping the frame counts inside 64 bits). "
       "Every other value")
ADD = (" `--pilot-search-s S` makes the FRA's stepped runs and Align delay search for their pilot over the streams' "
       "buffering plus S seconds, 0.5 by default; a path longer than that, such as through a wireless link, needs a "
       "larger S (`notes/framework/framework_plan.md`, Section 89.9).")
END = "`frontend/checks/options_check.py` checks this."

p = pathlib.Path("engine/README.md")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
start = s.index("`engine --help` lists the engine's options.")
stop = s.index("\n\n", start)
par = " ".join(l.strip() for l in s[start:stop].split("\n"))
if par.count(OLD) != 1 or not par.endswith(END):
    raise SystemExit("the paragraph is not as expected")
par = par.replace(OLD, NEW) + ADD
s = s[:start] + "\n".join(textwrap.wrap(par, 120, break_long_words=False, break_on_hyphens=False)) + s[stop:]
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("engine/README.md: Running paragraph updated")
