"""One-off, run twice from standard input in the clone while the duplex live check was tried
(frontend/checks/duplex_live_check.py; framework_plan.md, Section 110.14), kept as run: the first patch added
--no-duplex, the baseline with a thread each, and printed the engine's warnings; the second allowed two gaps in each
window, after the baseline showed this computer's capture leaving a gap or two around a start in either mode. Both are
in the check now; running this again refuses, since its anchors are gone.

    python patch_duplex_check.py   (from the repository's root)"""
from pathlib import Path

p = Path("frontend/checks/duplex_live_check.py")

# first patch
s = p.read_text(encoding="utf-8")
reps = [
("""No signal has to reach the input, so no cable is needed; no other engine may run. Each check prints value, reference,
error and tolerance.

    python frontend/checks/duplex_live_check.py [--seconds 3] [--capture-device D] [--render-device D]
""",
"""No signal has to reach the input, so no cable is needed; no other engine may run. Each check prints value, reference,
error and tolerance. With --no-duplex the same run is made with the input and the output in a thread each, as the
baseline for the streams' warnings (gaps, repeated packets, time mismatches), which the engine logs once a second and
the check prints at the end.

    python frontend/checks/duplex_live_check.py [--seconds 3] [--capture-device D] [--render-device D] [--no-duplex]
"""),
("""    ap.add_argument("--render-device", default=None)
    args = ap.parse_args()""",
"""    ap.add_argument("--render-device", default=None)
    ap.add_argument("--no-duplex", action="store_true", help="the baseline: a thread each, the same run")
    args = ap.parse_args()"""),
("""    cmd = [str(programs.engine_dir() / programs.ENGINE), "--event", "--duplex", "--capture-exclusive",
           "--render-exclusive"]""",
"""    cmd = [str(programs.engine_dir() / programs.ENGINE), "--event"] + ([] if args.no_duplex else ["--duplex"]) + \\
        ["--capture-exclusive", "--render-exclusive"]"""),
("""        text = wait_log(log, lambda t: SERVED in t or KEEPS in t or "stopped" in t, 15.0)""",
"""        text = wait_log(log, lambda t: SERVED in t or KEEPS in t or "stopped" in t or
                        (args.no_duplex and "running;" in t), 15.0)"""),
("""        check_true("the engine says the input is served in the output's thread", SERVED in text)""",
"""        if not args.no_duplex:
            check_true("the engine says the input is served in the output's thread", SERVED in text)"""),
("""        if SERVED in text and eng.pid == eng_proc.pid:
            out = run_both(eng, args.seconds, "duplex")""",
"""        if args.no_duplex and eng.pid == eng_proc.pid:
            run_both(eng, args.seconds, "a thread each")
            r = eng.command(L.CMD_INPUT_REOPEN, iargs=[L.INPUT_EXCLUSIVE], timeout=10.0)
            check_true("code 60 reopens the input in exclusive mode", r["result_code"] == 0, r.get("reply", ""))
            run_both(eng, args.seconds, "after the input's reopening")
            r = eng.command(L.CMD_OUTPUT_REOPEN, iargs=[L.OUTPUT_EXCLUSIVE], timeout=10.0)
            check_true("code 64 reopens the output in exclusive mode", r["result_code"] == 0, r.get("reply", ""))
            run_both(eng, args.seconds, "after the output's reopening")
        if SERVED in text and eng.pid == eng_proc.pid:
            out = run_both(eng, args.seconds, "duplex")"""),
("""    print("\\nlog of the engine:\\n" + "\\n".join("  " + ln for ln in log_text(log).splitlines() if "duplex" in ln))""",
"""    print("\\nlog of the engine:\\n" + "\\n".join("  " + ln for ln in log_text(log).splitlines()
                                              if "duplex" in ln or "warnings" in ln or "cmd " in ln))"""),
]
for a, b in reps:
    n = s.count(a)
    if n != 1:
        raise SystemExit(f"anchor found {n} times: {a[:70]!r}")
    s = s.replace(a, b)
p.write_text(s, encoding="utf-8")
print("patched")

# second patch
s = p.read_text(encoding="utf-8")
a = """        check(f"{label}: the {what}'s gaps (input) or underruns (output) after the first second",
              float(int(b[d]["gap_events"]) - int(a[d]["gap_events"])), 0.0, 0.0)"""
b = """        # this computer's exclusive capture (Surface) repeats about 40 packets a second and leaves a gap or two
        # around a start in either mode (framework_plan.md, Section 110.14): two are allowed in the window
        check(f"{label}: the {what}'s gaps (input) or underruns (output) after the first second",
              float(int(b[d]["gap_events"]) - int(a[d]["gap_events"])), 0.0, 2.0)"""
assert s.count(a) == 1
p.write_text(s.replace(a, b), encoding="utf-8")
print("patched")
