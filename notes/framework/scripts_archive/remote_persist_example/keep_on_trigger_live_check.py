"""Checks the user's rule for starting the persistence picture again (framework_plan.md, Section 50.13; interfaces.md,
Section 24.5) on an engine and a gateway of its own: a change of the span or the trigger position starts the picture
again (the engine, within the scope's command), a change of the trigger or the trigger mode keeps it, and Single
trace, Run and Stop keep it, so that a single trace after a change made while stopped is no longer lost.

Over the REST routes (frontend/examples/rest_persist_example.py's Gateway and decode_picture), with the persistence on
once per trace with an infinite length, each trial stops the scope, changes one setting while it is stopped (or none),
arms Single, and reads the newest picture 1.5 s later: its traces counted must be 1 after a span change (the picture
started again, then the single trace) and the count before plus 1 otherwise. Then, with the scope running, a change of
the trigger level must leave the count rising: no picture after the change counts fewer traces than the last one
before it. The engine also keeps the picture's numbering (the generation, which every start counts) through a trigger
change.

    python keep_on_trigger_live_check.py <repository root> [--port 8799] [--trials 6]

The engine and the gateway are the ones SCM_ENGINE_BIN and SCM_GATEWAY_BIN name (frontend/checks/gateway_cmd.py).
Whatever the input hears serves as the signal (the trigger rising through the level, 0 FS by default).
"""
import argparse
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("root")
ap.add_argument("--port", type=int, default=8799)
ap.add_argument("--trials", type=int, default=6)
args = ap.parse_args()
ROOT = Path(args.root).resolve()
sys.path.insert(0, str(ROOT / "frontend"))
sys.path.insert(0, str(ROOT / "frontend" / "checks"))
sys.path.insert(0, str(ROOT / "frontend" / "examples"))
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from gateway_cmd import gateway_command, gateway_name  # noqa: E402
import rest_persist_example as ex  # noqa: E402

FAILED = []
SEQ = 1.7e9


def check(name, ok, detail=""):
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}{': ' + str(detail) if detail else ''}")


def drain(gw, name, after):
    while True:
        g = gw.trace(name, after=after, wait=0.5)
        if g is None:
            return after
        after = g[0]


def newest_picture(gw):
    g = gw.trace("persist")
    return (g[0], ex.decode_picture(g[2])) if g else (0, None)


def single_after(gw, change):
    """Stop, `change` (a scope message's fields, or None) while stopped, Single: (the trace came, the count before,
    the count of the newest picture 1.5 s later, the generations before and after)."""
    answer = gw.message(type="scope", action="stop")
    after_scope = drain(gw, "scope", answer["sequences"].get("scope", 0))
    drain(gw, "persist", answer["sequences"].get("persist", 0))
    if change:
        gw.message(type="scope", **change)  # kept only: the scope is stopped
    after_pic, pic = newest_picture(gw)
    before = pic["counted"] if pic else 0
    gen_before = pic["generation"] if pic else None
    gw.message(type="scope", action="single")
    came = gw.trace("scope", after=after_scope, wait=3) is not None
    counted, gen_after, deadline = before, gen_before, time.monotonic() + 1.5
    while time.monotonic() < deadline:
        g = gw.trace("persist", after=after_pic, wait=0.3)
        if g is None:
            continue
        after_pic = g[0]
        p = ex.decode_picture(g[2])
        if p["seq"] == SEQ:
            counted, gen_after = p["counted"], p["generation"]
    return came, before, counted, gen_before, gen_after


def run():
    gw = ex.Gateway(f"http://127.0.0.1:{args.port}")
    t0 = time.monotonic()
    while True:
        try:
            state = gw.state()
            if state.get("input") is not None:
                break
        except OSError:
            pass
        if time.monotonic() - t0 > 20:
            raise RuntimeError("no state with an input within 20 s")
        time.sleep(0.3)
    channels = min(8, int(state["input"]["channels"]))
    sc0 = state["scope"]
    print(f"{gateway_name()}; input {channels} channels at {state['input']['rate']:g} Hz; scope span {sc0['span']} s, "
          f"position {sc0['position']}, trigger {sc0['slope']} at {sc0['level']} FS, mode {sc0['mode']}")
    gw.message(type="views", scope=True, persist=True, spectrum=False, spectrogram=False, readout=False)
    gw.message(type="scope", span=0.001, level=0.0, mode="auto", action="run")
    answer = gw.message(type="persist", on=True, count="record", length_by="infinite", width=800, height=400,
                        ranges=[[-1.0, 1.0]] * channels, seq=SEQ)
    print(f"  persistence: {answer['replies']}")
    try:
        cases = [
            ("the span changed while stopped", lambda k: {"span": (0.0012, 0.001)[k % 2]}, "restart"),
            ("the trigger level changed while stopped", lambda k: {"level": (0.001, 0.0)[k % 2]}, "keep"),
            ("the trigger mode changed while stopped", lambda k: {"mode": ("normal", "auto")[k % 2]}, "keep"),
            ("no change (control)", lambda k: None, "keep"),
        ]
        for label, change, rule in cases:
            ok_n = came_n = 0
            details = []
            for k in range(args.trials):
                came, before, counted, gb, ga = single_after(gw, change(k))
                came_n += came
                want = 1 if rule == "restart" else before + 1
                ok_n += came and counted == want
                details.append(f"{before:g}->{counted:g} (gen {gb}->{ga})")
            check(f"{label}, then Single: the single trace in the picture "
                  f"({'started again' if rule == 'restart' else 'kept'}), {args.trials} trials",
                  ok_n == args.trials and came_n == args.trials, f"{ok_n} of {args.trials}; " + ", ".join(details))
        # running: a trigger level change keeps the picture
        gw.message(type="scope", action="run")
        time.sleep(1.0)
        after_pic, pic = newest_picture(gw)
        before, gen_before = pic["counted"], pic["generation"]
        gw.message(type="scope", level=0.001)
        low, last, gens, deadline = None, before, set(), time.monotonic() + 1.5
        while time.monotonic() < deadline:
            g = gw.trace("persist", after=after_pic, wait=0.3)
            if g is None:
                continue
            after_pic = g[0]
            p = ex.decode_picture(g[2])
            if p["seq"] == SEQ:
                low = p["counted"] if low is None else min(low, p["counted"])
                last = p["counted"]
                gens.add(p["generation"])
        check("running, the trigger level changed: no picture after it counts fewer traces than before it",
              low is not None and low >= before and last > before,
              f"before {before:g}, lowest after {low}, last {last:g}; generation {gen_before} -> {sorted(gens)}")
        check("running, the trigger level changed: the picture's generation unchanged (not started again)",
              gens == {gen_before}, f"{gen_before} -> {sorted(gens)}")
    finally:
        for msg in (dict(type="persist", on=False),
                    dict(type="scope", span=sc0["span"], level=sc0["level"], mode=sc0["mode"], action="run"),
                    dict(ex.NO_VIEWS)):
            ex.quietly(gw, **msg)


def main():
    if programs.engines_running():
        print("an engine runs already: this check starts its own, and a gateway attaches to any engine; stop it first")
        sys.exit(2)
    bindir = programs.engine_dir()
    logdir = Path(tempfile.mkdtemp(prefix="scm-keep-"))
    print(f"engine {bindir / programs.ENGINE}; logs in {logdir}")
    elog, glog = open(logdir / "engine.txt", "w"), open(logdir / "gateway.txt", "w")
    eng = subprocess.Popen([str(bindir / programs.ENGINE), "--capture-shared", "--render-shared"], stdout=elog,
                           stderr=subprocess.STDOUT)
    gw = None
    try:
        t0 = time.monotonic()
        while True:
            pid = None
            try:
                probe = Engine("keep-probe").connect()
                pid = probe.pid
                probe.close()
            except EngineGone:
                pass
            if pid == eng.pid:
                break
            if eng.poll() is not None or time.monotonic() - t0 > 10:
                raise RuntimeError(f"the engine did not start; see {logdir / 'engine.txt'}")
            time.sleep(0.2)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog, stderr=subprocess.STDOUT)
        try:
            run()
        except Exception as e:
            FAILED.append(f"the run stopped: {e!r}")
            print(f"  FAIL the run stopped early: {e!r}")
    finally:
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("keep-stop").connect()
            print(f"engine: {e.command(L.CMD_SHUTDOWN)['reply']}")
            e.close()
            eng.wait(10)
        except Exception as ex_:
            print(f"engine did not stop by command ({ex_}); terminating it")
            eng.terminate()
        elog.close()
        glog.close()
    print(f"{len(FAILED)} failed" if FAILED else "all checks passed")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
