"""Corrects plan Section 70.5, the frontend README and the slip test's docstring: the E2x2's Windows driver accepts
exclusive mode at the rate the device runs at (set in the control panel of Topping's driver), and refused it at the
first attempt because the device ran at 44.1 kHz and the render device's mix format had 8 channels then.

    python notes_slip_win_exclusive.py REPO_ROOT

Each anchor must occur exactly once; the script stops without writing anything otherwise."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
readme = root / "frontend/README.md"
test = root / "frontend/checks/loopback_slip_test.py"

PLAN_OLD_HEAD = "### 70.5 On Windows the test runs on the E2x2's stereo devices and in shared mode"
PLAN_NEW_HEAD = ("### 70.5 On Windows the test runs on the E2x2's stereo devices, in exclusive mode only at the rate set in "
                 "the driver's control panel")

PLAN_OLD_END = """own and are not pooled with the exclusive-mode openings under Linux of Section 70.4; Section 72 compares the
two.
"""
PLAN_NEW_END = """own and are not pooled with the exclusive-mode openings under Linux of Section 70.4; Section 72 compares the
two.

Later the same evening, with the E2x2 enumerated afresh (Windows' instance label had become '(3- E2x2)') and running at
192 kHz, the engine opened 'Analog 1/2' and 'Playback 1/2' in exclusive mode at 192 kHz, both with 2 channels, while
at 48 kHz it found no format that either device accepted. The driver therefore accepts exclusive mode at the rate the
device runs at, which its control panel sets, and refuses every other rate. The first attempts above met the device
at 44.1 kHz, where the capture device was accepted, and asked the render device for the 8 channels its mix format then
reported, which it refused. Without `--shared`, and with `--rate` equal to the rate set in the control panel, the test
runs in exclusive mode under Windows as well, which removes Windows' audio engine from the comparison that Section
72.4 lists among the differences between the two systems:

```
python frontend/checks/loopback_slip_test.py --capture-device "Analog 1/2" --render-device "Playback 1/2" --rate 192000 --outputs 1 --inputs 1,2 --openings 30 --label "windows exclusive"
```
"""

README_OLD = """On Windows the E2x2's driver offers stereo devices only and refuses exclusive mode for playback, so the test there
names the two devices, opens them in shared mode and records the analog loop (framework_plan.md, Section 70.5):

```
python frontend/checks/loopback_slip_test.py --capture-device "Analog 1/2" --render-device "Playback 1/2" --shared --outputs 1 --inputs 1,2 --openings 30 --label windows
```
"""
README_NEW = """On Windows the E2x2's driver offers stereo devices only, so the test there names the two devices and records the
analog loop (framework_plan.md, Section 70.5). The driver accepts exclusive mode only at the rate set in its control
panel, so `--rate` must equal that rate; `--shared` opens the devices in shared mode at whatever rate that is:

```
python frontend/checks/loopback_slip_test.py --capture-device "Analog 1/2" --render-device "Playback 1/2" --rate 192000 --outputs 1 --inputs 1,2 --openings 30 --label "windows exclusive"
python frontend/checks/loopback_slip_test.py --capture-device "Analog 1/2" --render-device "Playback 1/2" --shared --outputs 1 --inputs 1,2 --openings 30 --label windows
```
"""

DOC_OLD = """'Playback 1/2', 'Playback 3/4', 'Playback 5/6' for render) and refuses exclusive mode for playback, and the engine opens
one capture device, so name the two devices, open them in shared mode and stay within two channels, for the analog
loop for example (Section 70.5)
    --capture-device "Analog 1/2" --render-device "Playback 1/2" --shared --outputs 1 --inputs 1,2\"\"\""""
DOC_NEW = """'Playback 1/2', 'Playback 3/4', 'Playback 5/6' for render) and accepts exclusive mode only at the rate set in its
control panel, and the engine opens one capture device, so name the two devices, give that rate (or --shared) and
stay within two channels, for the analog loop for example (Section 70.5)
    --capture-device "Analog 1/2" --render-device "Playback 1/2" --rate 192000 --outputs 1 --inputs 1,2\"\"\""""


def once(text, old, what):
    n = text.count(old)
    if n != 1:
        sys.exit(f"{what}: anchor found {n} times")


p = plan.read_text(encoding="utf-8")
r = readme.read_text(encoding="utf-8")
t = test.read_text(encoding="utf-8")
once(p, PLAN_OLD_HEAD, "Section 70.5 heading")
once(p, PLAN_OLD_END, "Section 70.5 end")
once(r, README_OLD, "README")
once(t, DOC_OLD, "docstring")
p = p.replace(PLAN_OLD_HEAD, PLAN_NEW_HEAD).replace(PLAN_OLD_END, PLAN_NEW_END)
r = r.replace(README_OLD, README_NEW)
t = t.replace(DOC_OLD, DOC_NEW)
plan.write_text(p, encoding="utf-8", newline="\n")
readme.write_text(r, encoding="utf-8", newline="\n")
test.write_text(t, encoding="utf-8", newline="\n")
print("Section 70.5, README and docstring corrected")
