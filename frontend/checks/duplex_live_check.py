"""Live check of the duplex mode (notes/framework/framework_plan.md, Sections 110.11 and 110.12): with --duplex, an
exclusive, event-driven input and output of one device are served in one thread, the render thread, which waits for
either stream and takes the input first when both are ready.

The engine is started on this computer's default endpoints, or on --capture-device and --render-device, in exclusive
event-driven mode with --duplex, and plays nothing. The check then reads the engine's log and its status:

- the engine says the input is served in the output's thread; if it says the input keeps a thread of its own, it
  prints why (another device, another rate, another mode) and the duplex checks are skipped;
- both streams run at their rate (the rings' write counts over --seconds, within 2 %), with no gap or underrun after
  the first second;
- the phase line appears, with a mean from zero to one period;
- the input reopened in exclusive mode (code 60) joins the output's thread again and runs;
- the output reopened in exclusive mode (code 64) hands the input to a thread of its own while it reopens and takes it
  back, and both run;
- SHUTDOWN stops the engine with exit code 0.

No signal has to reach the input, so no cable is needed; no other engine may run. Each check prints value, reference,
error and tolerance. With --no-duplex the same run is made with the input and the output in a thread each, as the
baseline for the streams' warnings (gaps, repeated packets, time mismatches), which the engine logs once a second and
the check prints at the end.

    python frontend/checks/duplex_live_check.py [--seconds 3] [--capture-device D] [--render-device D] [--no-duplex]
"""
import argparse
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402

FAILED = []
DIR_CAPTURE, DIR_RENDER = 0, 1  # engine/src/shm_layout.h, StreamDirection
SERVED = "duplex: the input is served in the output's thread"
KEEPS = "duplex: the input keeps a thread of its own: "
PHASE = re.compile(r"duplex: from an input period's event to the next output period's: mean ([0-9.]+) ms, min "
                   r"([0-9.]+) ms, max ([0-9.]+) ms")


def check(name, value, reference, tolerance):
    error = abs(value - reference)
    ok = error <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, error {error:.3g}, "
          f"tolerance {tolerance:.3g}")
    return ok


def check_true(name, ok, detail=""):
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {1 if ok else 0}, reference 1, error {0 if ok else 1}, "
          f"tolerance 0{(' (' + detail + ')') if detail else ''}")
    return ok


def log_text(path):
    return Path(path).read_text(errors="replace")


def wait_log(path, cond, timeout):
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        text = log_text(path)
        if cond(text):
            return text
        time.sleep(0.1)
    return log_text(path)


def stream(eng, direction):
    st = eng.state()
    if st is None:
        return None
    for s in st["streams"]:
        if int(s["in_use"]) and int(s["direction"]) == direction:
            return s
    return None


def run_both(eng, seconds, label):
    """Both streams advance at their rate over `seconds`, after a settling second, with no gap or underrun."""
    time.sleep(1.0)
    a = {d: stream(eng, d) for d in (DIR_CAPTURE, DIR_RENDER)}
    t0 = time.monotonic()
    time.sleep(seconds)
    b = {d: stream(eng, d) for d in (DIR_CAPTURE, DIR_RENDER)}
    dt = time.monotonic() - t0
    for d, what in ((DIR_CAPTURE, "input"), (DIR_RENDER, "output")):
        if a[d] is None or b[d] is None:
            check_true(f"{label}: the {what} stream is open", False)
            continue
        rate = float(b[d]["sample_rate"])
        frames = float(int(b[d]["write_count"]) - int(a[d]["write_count"]))
        check(f"{label}: the {what}'s ring advances at its rate (frames per second)", frames / dt, rate, 0.02 * rate)
        # this computer's exclusive capture (Surface) repeats about 40 packets a second and leaves a gap or two
        # around a start in either mode (framework_plan.md, Section 110.14): two are allowed in the window
        check(f"{label}: the {what}'s gaps (input) or underruns (output) after the first second",
              float(int(b[d]["gap_events"]) - int(a[d]["gap_events"])), 0.0, 2.0)
        check_true(f"{label}: the {what} stream is running", L.STREAM_STATES.get(int(b[d]["stream_state"])) == "running",
                   L.STREAM_STATES.get(int(b[d]["stream_state"]), "?"))
    return b


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--seconds", type=float, default=3.0)
    ap.add_argument("--capture-device", default=None)
    ap.add_argument("--render-device", default=None)
    ap.add_argument("--no-duplex", action="store_true", help="the baseline: a thread each, the same run")
    args = ap.parse_args()
    logs = Path(tempfile.mkdtemp(prefix="duplex-check-"))
    log = logs / "engine.log"
    cmd = [str(programs.engine_dir() / programs.ENGINE), "--event"] + ([] if args.no_duplex else ["--duplex"]) + \
        ["--capture-exclusive", "--render-exclusive"]
    if args.capture_device:
        cmd += ["--capture-device", args.capture_device]
    if args.render_device:
        cmd += ["--render-device", args.render_device]
    print("engine:", " ".join(cmd))
    print("log:", log)
    elog = open(log, "w")
    eng_proc = subprocess.Popen(cmd, stdout=elog, stderr=subprocess.STDOUT)
    eng = None
    try:
        text = wait_log(log, lambda t: SERVED in t or KEEPS in t or "stopped" in t or
                        (args.no_duplex and "running;" in t), 15.0)
        if KEEPS in text and SERVED not in text:
            why = text.split(KEEPS, 1)[1].splitlines()[0]
            print(f"  the duplex mode was not tried: the input keeps a thread of its own ({why})")
        if not args.no_duplex:
            check_true("the engine says the input is served in the output's thread", SERVED in text)
        eng = Engine("duplex-check")
        for _ in range(50):
            try:
                eng.connect()
                break
            except (EngineGone, FileNotFoundError, OSError):
                time.sleep(0.1)
        check_true("the check reaches the engine it started", eng.pid == eng_proc.pid)
        if args.no_duplex and eng.pid == eng_proc.pid:
            run_both(eng, args.seconds, "a thread each")
            r = eng.command(L.CMD_INPUT_REOPEN, iargs=[L.INPUT_EXCLUSIVE], timeout=10.0)
            check_true("code 60 reopens the input in exclusive mode", r["result_code"] == 0, r.get("reply", ""))
            run_both(eng, args.seconds, "after the input's reopening")
            r = eng.command(L.CMD_OUTPUT_REOPEN, iargs=[L.OUTPUT_EXCLUSIVE], timeout=10.0)
            check_true("code 64 reopens the output in exclusive mode", r["result_code"] == 0, r.get("reply", ""))
            run_both(eng, args.seconds, "after the output's reopening")
        if SERVED in text and eng.pid == eng_proc.pid:
            out = run_both(eng, args.seconds, "duplex")
            text = wait_log(log, lambda t: PHASE.search(t) is not None, 5.0)
            m = PHASE.search(text)
            check_true("the engine reports the phase between the input's and the output's events", m is not None)
            if m and out[DIR_RENDER] is not None:
                period_ms = int(out[DIR_RENDER]["period_100ns"]) / 1e4
                mean = float(m.group(1))
                print(f"  phase: mean {m.group(1)} ms, min {m.group(2)} ms, max {m.group(3)} ms; period {period_ms} ms")
                check("the phase's mean lies within one period (ms, from the period's middle)", mean,
                      period_ms / 2, period_ms / 2)
            # the input reopened: it joins the output's thread again
            served = log_text(log).count(SERVED)
            r = eng.command(L.CMD_INPUT_REOPEN, iargs=[L.INPUT_EXCLUSIVE], timeout=10.0)
            check_true("code 60 reopens the input in exclusive mode", r["result_code"] == 0, r.get("reply", ""))
            text = wait_log(log, lambda t: t.count(SERVED) > served, 5.0)
            check_true("the reopened input joins the output's thread again", text.count(SERVED) > served)
            run_both(eng, args.seconds, "after the input's reopening")
            # the output reopened: the input goes to a thread of its own meanwhile and comes back
            served = log_text(log).count(SERVED)
            r = eng.command(L.CMD_OUTPUT_REOPEN, iargs=[L.OUTPUT_EXCLUSIVE], timeout=10.0)
            check_true("code 64 reopens the output in exclusive mode", r["result_code"] == 0, r.get("reply", ""))
            text = wait_log(log, lambda t: t.count(SERVED) > served, 5.0)
            check_true("after the output's reopening the input joins the output's thread again",
                       text.count(SERVED) > served)
            run_both(eng, args.seconds, "after the output's reopening")
    except Exception as e:  # noqa: BLE001 - a run that stops early counts as a failed check
        FAILED.append(f"run stopped: {e!r}")
        print(f"  FAIL run stopped: {e!r}")
    finally:
        try:
            if eng is not None and eng.pid == eng_proc.pid:  # SHUTDOWN only to the engine this check started
                eng.command(L.CMD_SHUTDOWN)
            if eng is not None:
                eng.close()
        except (EngineGone, FileNotFoundError, ValueError, OSError, TimeoutError):
            pass
        try:
            code = eng_proc.wait(15)
        except subprocess.TimeoutExpired:
            eng_proc.kill()
            code = -1
        elog.close()
        check("the engine's exit code after SHUTDOWN", float(code), 0.0, 0.0)
        check_true("the engine says it stopped", "stopped" in log_text(log))
    print("\nlog of the engine:\n" + "\n".join("  " + ln for ln in log_text(log).splitlines()
                                              if "duplex" in ln or "warnings" in ln or "cmd " in ln))
    print(f"\n{len(FAILED)} failed" + (": " + "; ".join(FAILED) if FAILED else ""))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
