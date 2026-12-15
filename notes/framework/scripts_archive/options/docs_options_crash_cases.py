"""The options' crash cases in the READMEs: engine/README.md (Running: what the engine refuses at start), gateway/README.md
(--port, --fps), frontend/README.md (frontend/checks/options_check.py).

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
            sys.exit(f"{rel}: not found once: {old[:90]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print("patched", rel)


patch("engine/README.md", [
    ("""## Running

Build any archived tools you need before running them.""",
     """## Running

`engine --help` lists the engine's options. A value that would crash the engine, reach undefined behaviour or leave it
stuck is refused at start, with a line naming the option and exit code 2: a `--buffer-ms` or `--queue-ms` that is not
finite or lies outside 0 to 10^9 ms (their counts of 100 ns and of frames are 64-bit integers), a `--ring-seconds`
outside 0 to 10^9 s (the ring's frames are rounded up to a power of two in 64 bits; a ring shorter than one packet,
0 included, is refused when the stream opens), a `--ramp-ms` outside 0 to 5 x 10^6 ms (its frames are a 32-bit integer
at up to 768 kHz), and a `--poll-ms` outside 0 to 2^31 - 1 (the timer's period is a 32-bit integer). Every other value
is taken as before, odd or not; text that is not a number reads as 0. Only the crash cases are refused here: whether a
value makes sense is for the application to judge. `frontend/checks/options_check.py` checks this.

Build any archived tools you need before running them."""),
])

patch("gateway/README.md", [
    ("""- `--port`: the HTTP and WebSocket port, 8765 by default.""",
     """- `--port`: the HTTP and WebSocket port, 8765 by default. A port the server cannot take is refused by it."""),
    ("""- `--fps`: the rate at which traces are sent to the pages: the gateway's passes per second, each sending the newest
  scope trace, spectrum and persistence picture that came since the pass before.""",
     """- `--fps`: the rate at which traces are sent to the pages: the gateway's passes per second, each sending the newest
  scope trace, spectrum and persistence picture that came since the pass before. An infinite rate is refused (its pass
  period of 0 would make the loop spin); 0, a negative rate or text that is not a number takes 30."""),
])

patch("frontend/README.md", [
    ("""```powershell
python frontend\\checks\\counters_reset_check.py""",
     """```powershell
python frontend\\checks\\options_check.py --engine <engine.exe> --gateway <gateway.exe> --launcher <soundcardlab.exe>
```

runs the engine, the gateway and the launcher with option values that would crash them, reach undefined behaviour or
leave them stuck, and checks that each is refused at once with exit code 2 and a line naming the option, and that
values that break nothing are taken as before (engine/README.md, "Running"). No device is opened and no engine or
gateway starts: each run ends at its options.

```powershell
python frontend\\checks\\counters_reset_check.py"""),
])
