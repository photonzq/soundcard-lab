"""Measures how often a Single trace is lost from the persistence picture when the scope's settings were changed while
it was stopped (framework_plan.md, Section 50.13, the defect found while checking the picture's axes).

The main page's flow, repeated over the REST routes on an engine and a gateway of its own: the persistence on (once per
trace, infinite length), the scope stopped, its span changed while stopped (the gateway only keeps it), then Single.
The gateway sends the scope's command for Single, and only after the engine's answer finds that the settings differ
from those the picture was started under and sends the persistence's settings again, which clear the picture
(scope_set in gateway/src/main_page.cpp). A trial counts as lost when the single trace came on the scope but the
newest picture 1.5 s after Single does not hold it: one trace counted after a change (the picture started again), the
count before Single plus one without. The span alternates between two values so that every trial changes it; the
control trials arm Single with no change, which sends no second command.

    python single_race_probe.py <repository root> [--port 8799] [--trials 15]

Whatever the input hears serves as the signal (the trigger is the scope's, rising through 0 FS by default).
"""
import argparse
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("root")
ap.add_argument("--port", type=int, default=8799)
ap.add_argument("--trials", type=int, default=15)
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


def drain(gw, name, after):
    """The newest sequence number under a name after half a second with none newer, and its message (or None)."""
    last = None
    while True:
        g = gw.trace(name, after=after, wait=0.5)
        if g is None:
            return after, last
        after, last = g[0], g[2]


def trial(gw, span_s, seq):
    """Stop, the span set while stopped (None: left), Single: (the trace came, the newest picture holds it)."""
    answer = gw.message(type="scope", action="stop")
    after_scope, _ = drain(gw, "scope", answer["sequences"].get("scope", 0))
    if span_s is not None:
        gw.message(type="scope", span=span_s)  # kept only: the scope is stopped
    drain(gw, "persist", answer["sequences"].get("persist", 0))  # a picture in flight at the Stop
    newest = gw.trace("persist")  # the newest picture whatever its number: what the picture held before Single
    after_pic = newest[0] if newest else 0
    before = ex.decode_picture(newest[2])["counted"] if newest else 0
    gw.message(type="scope", action="single")
    came = gw.trace("scope", after=after_scope, wait=3) is not None
    counted, deadline = None, time.monotonic() + 1.5
    while time.monotonic() < deadline:  # the newest picture of these settings at the end
        g = gw.trace("persist", after=after_pic, wait=0.3)
        if g is None:
            continue
        after_pic = g[0]
        p = ex.decode_picture(g[2])
        if p["seq"] == seq:
            counted = p["counted"]
    if counted is None:  # no new picture: the one before Single is still the newest
        counted = before
    return came, counted == (1 if span_s is not None else before + 1)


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
    span0 = state["scope"]["span"]
    print(f"{gateway_name()}; input {channels} channels at {state['input']['rate']:g} Hz; trigger "
          f"{state['scope']['slope']} at {state['scope']['level']} FS on channel {state['scope']['channel'] + 1}, "
          f"position {state['scope']['position']}")
    gw.message(type="views", scope=True, persist=True, spectrum=False, spectrogram=False, readout=False)
    seq = 1.6e9
    gw.message(type="persist", on=True, count="record", length_by="infinite", width=800, height=400,
               ranges=[[-1.0, 1.0]] * channels, seq=seq)
    rows = []
    try:
        for label, spans in (("1 ms span, changed while stopped", (0.001, 0.0012)),
                             ("10 ms span, changed while stopped", (0.010, 0.012)),
                             ("1 ms span, no change (control)", None)):
            if spans is None:  # the control: the span set and applied once, then left
                gw.message(type="scope", span=0.001, action="run")
                time.sleep(0.3)
            lost = came = 0
            for k in range(args.trials):
                c, pictured = trial(gw, None if spans is None else spans[k % 2], seq)
                came += c
                lost += c and not pictured
            rows.append((label, args.trials, came, lost))
            print(f"  {label}: {args.trials} trials, the single trace came in {came}, lost from the picture in {lost}")
    finally:
        for msg in (dict(type="persist", on=False), dict(type="scope", span=span0, action="run"), dict(ex.NO_VIEWS)):
            ex.quietly(gw, **msg)
    return rows


def main():
    if programs.engines_running():
        print("an engine runs already: this probe starts its own, and a gateway attaches to any engine; stop it first")
        sys.exit(2)
    bindir = programs.engine_dir()
    logdir = Path(tempfile.mkdtemp(prefix="scm-single-"))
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
                probe = Engine("single-probe").connect()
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
        run()
    finally:
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("single-stop").connect()
            print(f"engine: {e.command(L.CMD_SHUTDOWN)['reply']}")
            e.close()
            eng.wait(10)
        except Exception as ex_:
            print(f"engine did not stop by command ({ex_}); terminating it")
            eng.terminate()
        elog.close()
        glog.close()


if __name__ == "__main__":
    main()
