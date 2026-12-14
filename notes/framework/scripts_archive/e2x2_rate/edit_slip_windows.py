"""The slip test's changes for Windows (plan Section 70.5), applied to frontend/checks/loopback_slip_test.py as it was
at be98866f: --capture-device and --render-device name the two devices when the driver splits the interface,
--shared opens both streams in shared mode, a failed start reports the engine's exit code and its last lines, a
missing stream names the streams that did open, and a channel mismatch names both devices and their channel counts.
Each opening also records the device names asked for and whether it ran in shared mode.

    python edit_slip_windows.py frontend/checks/loopback_slip_test.py

Each anchor must occur exactly once; the script stops without writing anything otherwise."""
import sys
from pathlib import Path

p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")


def rep(old, new):
    global s
    if s.count(old) != 1:
        sys.exit(f"anchor found {s.count(old)} times: {old[:60]!r}")
    s = s.replace(old, new)


rep('''"outputs": a.outputs, "inputs": a.inputs, "device": a.device,
           "system": platform.system()}''',
    '''"outputs": a.outputs, "inputs": a.inputs, "device": a.device,
           "capture_name": a.capture_device, "render_name": a.render_device, "shared": a.shared,
           "system": platform.system()}''')
rep('''    eng = subprocess.Popen([str(engine_path), "--capture-device", a.device, "--render-device", a.device, "--rate",
                            str(a.rate)], stdout=elog, stderr=subprocess.STDOUT)''',
    '''    eng = subprocess.Popen([str(engine_path), "--capture-device", a.capture_device, "--render-device",
                            a.render_device, "--rate", str(a.rate)]
                           + (["--capture-shared", "--render-shared"] if a.shared else []),
                           stdout=elog, stderr=subprocess.STDOUT)''')
rep('''        if e is None:
            rec["failed"] = "the engine did not start"
            return rec''',
    '''        if e is None:
            code = eng.poll()
            elog.flush()
            elog.seek(0)
            said = " | ".join(ln.strip() for ln in elog.read().splitlines()[-6:] if ln.strip())
            rec["failed"] = ("the engine did not start" + (f" (it exited with {code})" if code is not None else "")
                             + (f"; it said: {said}" if said else ""))
            return rec''')
rep('''        if len(slots) < 2:
            rec["failed"] = "the engine did not open both streams on the device"
            return rec''',
    '''        if len(slots) < 2:
            names = {nm: bytes(st["streams"][k]["device_name"]).rstrip(b"\\x00").decode(errors="replace")
                     for nm, k in slots.items()}
            rec["failed"] = ("the engine did not open both streams (opened: "
                             + (", ".join(f"{nm} '{v}'" for nm, v in names.items()) or "none") + ")")
            return rec''')
rep('''            rec["failed"] = f"the device has {cap.channels} inputs and {ren.channels} outputs"''',
    '''            rec["failed"] = (f"the capture device '{rec['capture_device']}' has {cap.channels} inputs and the "
                             f"render device '{rec['render_device']}' {ren.channels} outputs; choose --inputs and "
                             f"--outputs within them (on Windows the E2x2's driver offers stereo devices only)")''')
rep('''    ap.add_argument("--device", default="E2x2", help="a word of the interface's name")''',
    '''    ap.add_argument("--device", default="E2x2", help="a word of the interface's name")
    ap.add_argument("--capture-device", help="part of the input device's name, if it differs from --device "
                    "(on Windows the E2x2's driver names them 'Analog 1/2', 'Loopback 1/2', ...)")
    ap.add_argument("--render-device", help="part of the output device's name, if it differs from --device "
                    "(on Windows 'Playback 1/2', ...)")''')
rep('''    ap.add_argument("--rate", type=int, default=192000)''',
    '''    ap.add_argument("--rate", type=int, default=192000)
    ap.add_argument("--shared", action="store_true", help="open both streams in shared mode, for drivers that "
                    "refuse exclusive mode; the streams then run at the rate the device runs at")''')
rep('''    a = ap.parse_args()
    if a.summary:''',
    '''    a = ap.parse_args()
    a.capture_device = a.capture_device or a.device
    a.render_device = a.render_device or a.device
    if a.summary:''')
rep('''    print(f"Slip test: {a.openings} openings of {a.seconds:g} s each at {a.rate} Hz on '{a.device}', {a.freq} Hz at "''',
    '''    where_dev = (f"'{a.device}'" if a.capture_device == a.render_device == a.device else
                 f"capture '{a.capture_device}' and render '{a.render_device}'")
    print(f"Slip test: {a.openings} openings of {a.seconds:g} s each at {a.rate} Hz on {where_dev}, {a.freq} Hz at "''')
rep('''    python frontend/checks/loopback_slip_test.py [--device E2x2] [--rate 192000] [--openings 30] [--seconds 100]
        [--outputs 1,3] [--inputs 1,2,3] [--freq 1000] [--dbfs -10] [--label NAME] [--results FILE] [--pause 3]''',
    '''    python frontend/checks/loopback_slip_test.py [--device E2x2] [--capture-device NAME] [--render-device NAME]
        [--rate 192000] [--openings 30] [--seconds 100] [--outputs 1,3] [--inputs 1,2,3] [--freq 1000] [--dbfs -10]
        [--label NAME] [--results FILE] [--pause 3]''')
rep('''power messages during each opening are kept with it."""''',
    '''power messages during each opening are kept with it.

On Windows the E2x2's driver offers stereo devices only ('Analog 1/2', 'Loopback 1/2', 'Loopback 3/4' for capture,
'Playback 1/2', 'Playback 3/4', 'Playback 5/6' for render), and the engine opens one capture device, so name the two
devices and stay within two channels, for the analog loop for example
    --capture-device "Analog 1/2" --render-device "Playback 1/2" --outputs 1 --inputs 1,2"""''')
p.write_text(s, encoding="utf-8", newline="\n")
print("applied; notes_slip_windows.py then extends the Windows paragraph of the docstring")
