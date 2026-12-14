"""Adds plan Section 70.5 (the slip test on Windows), points Section 70.1 to it, adds the Windows command to the
slip test's paragraph in frontend/README.md and the shared-mode switch to the test's docstring.

    python notes_slip_windows.py REPO_ROOT

Each anchor must occur exactly once; the script stops without writing anything otherwise."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
readme = root / "frontend/README.md"
test = root / "frontend/checks/loopback_slip_test.py"

SECTION = r"""### 70.5 On Windows the test runs on the E2x2's stereo devices and in shared mode

The test's defaults fit the E2x2 under Linux, where it is one device with all its inputs and outputs, and they fail
under Windows, where Topping's driver presents it otherwise. Three things had to change before the test ran there.

The driver offers the E2x2 as stereo devices only: 'Analog 1/2', 'Loopback 1/2' and 'Loopback 3/4' for capture, and
'Playback 1/2', 'Playback 3/4' and 'Playback 5/6' for render, each name followed by Windows' instance label, such as
'(2- E2x2)'. The engine opens one capture device and one render device, so `--device E2x2` cannot name the two, the
default channels (outputs 1 and 3, inputs 1 to 3) do not fit a stereo device, and the 'Loopback' devices, which by
their names carry the digital loops, cannot be recorded together with 'Analog 1/2'. `--capture-device` and
`--render-device` now name the two devices by part of their names, and on Windows the test records the cabled analog
loop only, output 1 to inputs 1 and 2.

The driver also refused the engine's exclusive mode for the render device. In exclusive mode the engine found no
sample format that 'Playback 1/2' accepted at 44.1, 48, 96 or 192 kHz, and 'Analog 1/2' accepted one only at 44.1 kHz,
the rate the device ran at then. The registry holds no exclusive-mode setting for either device, so Windows' default,
which allows exclusive mode, applies. The engine asked 'Playback 1/2' for the 8 channels its mix format reported at
that time, while in shared mode a minute later the same device's mix format had 2 channels, and a few seconds after
that both devices ran at 192 kHz; what changed the device's channels and rate within that minute was not established.
In shared mode both devices opened, and `--shared` opens both streams in shared mode, in which the streams run at the
rate the device runs at. A run whose `--rate` differs from it stops at its first opening and names the rate the
streams run at.

The third change concerns the engine build itself. A Windows build older than the engine's `--rate` and device-name
options does not accept the test's command line, which the test reported only as "the engine did not start"; it now
adds the engine's exit code and its last lines, and `.\build.ps1` brings the build up to date. A mismatch of channels
now names both devices and their channel counts.

```
python frontend/checks/loopback_slip_test.py --capture-device "Analog 1/2" --render-device "Playback 1/2" --shared --outputs 1 --inputs 1,2 --openings 30 --label windows
```

A trial opening of 10 s at 192 kHz with these devices, channels and shared mode found no slip, no run of exact zeros
and no event of the output ring.

In shared mode Windows' audio engine sits between the test and the device and mixes the streams of all programs that
play on it. A slip that the device inserts still moves the loop's alignment by whole frames and shows as a lasting
phase step, so the test still finds it, but the engine's counters then report on the buffers that Windows' audio engine
exchanges with it, not on the device's stream. Openings in shared mode under Windows therefore carry a label of their
own and are not pooled with the exclusive-mode openings under Linux of Section 70.4.

"""

OLD_70_1 = """The test starts the engine in exclusive mode on the interface whose name contains `--device`, at the rate given, plays
one tone (1 kHz at $-10$ dBFS peak by default) on the outputs given (1 and 3 by default: the cabled analog loop and the
E2x2's digital loop) and records the inputs given (1 to 3) and the engine's output ring for `--seconds` (100 by
default), from about 0.5 s after the streams opened. It then searches each channel:"""
NEW_70_1 = """The test starts the engine in exclusive mode (in shared mode with `--shared`, Section 70.5) on the interface whose
name contains `--device`, or on the two devices that `--capture-device` and `--render-device` name, at the rate given,
plays one tone (1 kHz at $-10$ dBFS peak by default) on the outputs given (1 and 3 by default: the cabled analog loop
and the E2x2's digital loop) and records the inputs given (1 to 3) and the engine's output ring for `--seconds` (100 by
default), from about 0.5 s after the streams opened. It then searches each channel:"""

OLD_README = """```
python frontend/checks/loopback_slip_test.py --device E2x2 --rate 192000 --openings 30 --label "supply A"
python frontend/checks/loopback_slip_test.py --summary slip_results.jsonl
```
"""
NEW_README = """```
python frontend/checks/loopback_slip_test.py --device E2x2 --rate 192000 --openings 30 --label "supply A"
python frontend/checks/loopback_slip_test.py --summary slip_results.jsonl
```

On Windows the E2x2's driver offers stereo devices only and refuses exclusive mode for playback, so the test there
names the two devices, opens them in shared mode and records the analog loop (framework_plan.md, Section 70.5):

```
python frontend/checks/loopback_slip_test.py --capture-device "Analog 1/2" --render-device "Playback 1/2" --shared --outputs 1 --inputs 1,2 --openings 30 --label windows
```
"""

OLD_DOC = """On Windows the E2x2's driver offers stereo devices only ('Analog 1/2', 'Loopback 1/2', 'Loopback 3/4' for capture,
'Playback 1/2', 'Playback 3/4', 'Playback 5/6' for render), and the engine opens one capture device, so name the two
devices and stay within two channels, for the analog loop for example
    --capture-device "Analog 1/2" --render-device "Playback 1/2" --outputs 1 --inputs 1,2\"\"\""""
NEW_DOC = """On Windows the E2x2's driver offers stereo devices only ('Analog 1/2', 'Loopback 1/2', 'Loopback 3/4' for capture,
'Playback 1/2', 'Playback 3/4', 'Playback 5/6' for render) and refuses exclusive mode for playback, and the engine opens
one capture device, so name the two devices, open them in shared mode and stay within two channels, for the analog
loop for example (Section 70.5)
    --capture-device "Analog 1/2" --render-device "Playback 1/2" --shared --outputs 1 --inputs 1,2\"\"\""""


def once(text, old, what):
    n = text.count(old)
    if n != 1:
        sys.exit(f"{what}: anchor found {n} times")


p = plan.read_text(encoding="utf-8")
r = readme.read_text(encoding="utf-8")
t = test.read_text(encoding="utf-8")
once(p, OLD_70_1, "Section 70.1")
once(r, OLD_README, "README")
once(t, OLD_DOC, "docstring")
if "### 70.5 " in p:
    sys.exit("Section 70.5 is already there")
start = p.index("### 70.4 ")
ref = p.index("\n## References", start) + 1
p = p[:ref] + SECTION + p[ref:]
p = p.replace(OLD_70_1, NEW_70_1)
r = r.replace(OLD_README, NEW_README)
t = t.replace(OLD_DOC, NEW_DOC)
plan.write_text(p, encoding="utf-8", newline="\n")
readme.write_text(r, encoding="utf-8", newline="\n")
test.write_text(t, encoding="utf-8", newline="\n")
print("Section 70.5 added before line", p[:ref].count("\n") + 1, "; Section 70.1, README and docstring updated")
