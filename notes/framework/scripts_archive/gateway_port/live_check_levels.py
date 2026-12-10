"""Tone levels as options for the live checks (framework_plan.md, Section 36.8): with the built-in speaker and
microphone at Windows' output volume of 28 %, the checks' default tones (-36 to -20 dBFS) arrived only 3 to 9 dB over
the room, while a tone at -16 dBFS rose 36 dB. So:

1. engine_results_check.py: --gain-db scales every level it plays (tone, square, multitone, pink noise, sweep, MLS).
2. tone_bin_lock_check.py: --dbfs for its tone (default -30, as before).
3. calibration_end_to_end_check.py: --dbfs for the reading tone of step 2 (default -20, as before).
4. gateway/tools/live_suite.py: --dbfs passes one tone level to every check that takes --dbfs; the feedback check
   takes at most -22 dBFS, because its +6 dB setpoint step must stay under its controller's -14 dBFS limit.

Argument: the repository root.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def patch(rel, edits):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    for old, new, count in edits:
        n = s.count(old)
        if n != count:
            sys.exit(f"{rel}: expected {count} matches, found {n}: {old[:60]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print(f"{rel}: {len(edits)} edits")


patch("frontend/checks/engine_results_check.py", [
    ("TONE_HZ = 1500.0\n",
     "TONE_HZ = 1500.0\nGAIN = 1.0  # every level played, times 10^(gain_db/20) (--gain-db; the room may need more)\n", 1),
    ("args=(TONE_HZ, 0.1)", "args=(TONE_HZ, 0.1 * GAIN)", 1),
    ('args=(500.0, 0.1, 0.5)', 'args=(500.0, 0.1 * GAIN, 0.5)', 2),
    ('text="700 0.1 2100 0.1"', 'text=f"700 {0.1 * GAIN:.6g} 2100 {0.1 * GAIN:.6g}"', 1),
    ('source(0, "pink", args=(0.0, 0.07), i2=3)', 'source(0, "pink", args=(0.0, 0.07 * GAIN), i2=3)', 1),
    ('args=(200.0, 0.1, 0.0, 5000.0, 0.5, 0.01, 0.0)', 'args=(200.0, 0.1 * GAIN, 0.0, 5000.0, 0.5, 0.01, 0.0)', 1),
    ('source(2, "mls", i2=14, args=(0.0, 0.05))', 'source(2, "mls", i2=14, args=(0.0, 0.05 * GAIN))', 1),
    ('    silent = "--silent" in sys.argv[1:]\n',
     '    global GAIN\n'
     '    silent = "--silent" in sys.argv[1:]\n'
     '    if "--gain-db" in sys.argv[1:]:  # e.g. --gain-db 12: every level 12 dB louder (at most 0.45 FS per tone)\n'
     '        GAIN = min(10 ** (float(sys.argv[sys.argv.index("--gain-db") + 1]) / 20), 4.5)\n', 1),
])

patch("frontend/checks/tone_bin_lock_check.py", [
    ("dbfs=-30.0, channels=0, lock_fft_bin=False)", "dbfs=DBFS, channels=0, lock_fft_bin=False)", 1),
    ("dbfs=-30.0, channels=0, lock_fft_bin=True)", "dbfs=DBFS, channels=0, lock_fft_bin=True)", 1),
    ('    ap.add_argument("--port", type=int, default=8773)\n    PORT = ap.parse_args().port\n',
     '    ap.add_argument("--port", type=int, default=8773)\n'
     '    ap.add_argument("--dbfs", type=float, default=-30.0, help="the tone\'s level (dBFS peak)")\n'
     '    a = ap.parse_args()\n'
     '    PORT, DBFS = a.port, a.dbfs\n', 1),
])

# tone_bin_lock_check sets PORT as a module global in main(); DBFS joins it there
s = (root / "frontend/checks/tone_bin_lock_check.py").read_text(encoding="utf-8")
if "global PORT, DBFS" not in s:
    if s.count("    global PORT\n") != 1:
        sys.exit("tone_bin_lock_check.py: 'global PORT' not found once")
    s = s.replace("    global PORT\n", "    global PORT, DBFS\n")
    if "\nDBFS = " not in s:
        s = s.replace("\nFAILED = ", "\nDBFS = -30.0  # the tone's level (dBFS peak), --dbfs\nFAILED = ", 1)
    (root / "frontend/checks/tone_bin_lock_check.py").write_text(s, encoding="utf-8", newline="")
    print("frontend/checks/tone_bin_lock_check.py: DBFS global")

patch("frontend/checks/calibration_end_to_end_check.py", [
    ('on=True, freq_hz=1000.0, dbfs=-20.0)', 'on=True, freq_hz=1000.0, dbfs=args.dbfs)', 1),
    ('    ap.add_argument("--out", default=None)\n',
     '    ap.add_argument("--out", default=None)\n'
     '    ap.add_argument("--dbfs", type=float, default=-20.0, help="the reading tone\'s level (dBFS peak), step 2")\n', 1),
])

patch("gateway/tools/live_suite.py", [
    ('    ap.add_argument("--timeout", type=float, default=420.0)\n',
     '    ap.add_argument("--timeout", type=float, default=420.0)\n'
     '    ap.add_argument("--dbfs", type=float, default=None,\n'
     '                    help="the tone level for every check that takes --dbfs (the feedback check at most -22)")\n', 1),
    ('            r = subprocess.run([sys.executable, str(ROOT / "frontend" / "checks" / name)], cwd=ROOT, env=env,',
     '            cmd = [sys.executable, str(ROOT / "frontend" / "checks" / name)]\n'
     '            if a.dbfs is not None and \'"--dbfs"\' in (ROOT / "frontend" / "checks" / name).read_text(encoding="utf-8"):\n'
     '                # the feedback check steps its setpoint up 6 dB under its controller\'s -14 dBFS limit\n'
     '                cmd += ["--dbfs", str(min(a.dbfs, -22.0) if name.startswith("feedback") else a.dbfs)]\n'
     '            r = subprocess.run(cmd, cwd=ROOT, env=env,', 1),
])
