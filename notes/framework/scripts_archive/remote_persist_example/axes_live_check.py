"""Checks the persistence picture's axes on a running engine and gateway (interfaces.md, Section 24.7): a picture of one
trace, counted once per trace, is drawn again from that trace's own samples by the rule Section 24.6 writes down, and
the two are compared pixel by pixel.

It starts an engine (both streams in shared mode) and a gateway on its own port, and over the REST routes (with
frontend/examples/rest_persist_example.py's Gateway and decode_picture): stops the scope, switches the persistence on
(once per trace, infinite length, W x H pixels, the same level range on every channel), arms Single, and takes the
picture once it holds one trace and the scope's trace of that trigger (its samples, the span's first frame's index in
Message-First-Index, x0 the span's first frame's time from the trigger). The picture's pre-trigger frames p and span S
come from its x0 = -p / fs and dx = S / (W fs). Each span sample k lies at column coordinate (x0_trace fs + k + p) W / S
and row coordinate (y_max - v) H / (y_max - y_min), y_min and y_max rounded to 32-bit floats as the engine keeps them;
each column is lit from the lowest to the highest row the straight lines between the samples cross in it, clipped to
the rows (engine/src/persistence.cpp, add_per_record). With one trace every lit pixel holds the brightest hit count,
so it is 255 and every other 0. Run three times: a range of 1.25 times the largest sample of half a second of traces
rounded up (the trace inside), 0.3 times the first trace's largest sample (the trace clipped at the top and bottom
rows; the check asks that some samples lie outside), and the first range with a span of 1 ms
(48 frames at 48 kHz over 800 columns, 16.7 columns a sample: the trigger's fraction moves the samples by up to 16
columns, and the columns before the first sample and after the last stay dark), set with Run before the Stop: a span
sent while the scope is stopped is only kept, and Single would then send it and start the picture again after the
engine may have taken the single trace (framework_plan.md, Section 50.13). Whatever the input hears serves as the
signal; the scope's span is set back to what it was.

Before the cases, on the engine it has just started, it sends a setting whose channels have different ranges and
checks that it is taken: the gateway sends one command per distinct range, each setting only its own channels, and the
engine starts every channel's kept range at -1 to 1 FS (engine/apps/engine_main.cpp, persist_keep), so the first
command, which leaves the other channels as kept, is not refused.

    python axes_live_check.py <repository root> [--port 8798] [--width 800] [--height 400]
"""
import argparse
import math
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("root")
ap.add_argument("--port", type=int, default=8798)
ap.add_argument("--width", type=int, default=800)
ap.add_argument("--height", type=int, default=400)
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


def check(name, ok, detail=""):
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}{': ' + str(detail) if detail else ''}")


def per_record(xs, ys, W, H):
    """engine/src/persistence.cpp, add_per_record, for one trace of weight 1: the rows each column's straight lines
    cross, from floor of the lowest to floor of the highest level where the lines enter and leave the column, clipped
    to the rows; a column whose lines lie wholly above or below the rows stays dark."""
    lo, hi = [None] * W, [None] * W

    def mark(c, y1, y2):
        if c < 0 or c >= W:
            return
        r1, r2 = math.floor(min(y1, y2)), math.floor(max(y1, y2))
        lo[c] = r1 if lo[c] is None else min(lo[c], r1)
        hi[c] = r2 if hi[c] is None else max(hi[c], r2)

    n = len(xs)
    if n == 1:
        mark(math.floor(xs[0]), ys[0], ys[0])
    for j in range(1, n):
        xa, ya, xb, yb = xs[j - 1], ys[j - 1], xs[j], ys[j]
        ca, cb = math.floor(xa), math.floor(xb)
        if cb < 0 or ca >= W:
            continue
        for c in range(max(ca, 0), min(cb, W - 1) + 1):
            xl = xa if xa > c else float(c)
            xr = xb if xb < c + 1 else float(c + 1)
            dx = xb - xa
            yl = ya + (yb - ya) * (xl - xa) / dx if dx > 0.0 else ya
            yr = ya + (yb - ya) * (xr - xa) / dx if dx > 0.0 else yb
            mark(c, yl, yr)
    pic = np.zeros((H, W), dtype=np.uint8)
    for c in range(W):
        if lo[c] is None or lo[c] > hi[c] or hi[c] < 0 or lo[c] > H - 1:
            continue
        pic[max(lo[c], 0):min(hi[c], H - 1) + 1, c] = 255
    return pic


def one_trace(gw, fs, channels, full, seq):
    """The scope stopped, the persistence set, Single armed: the picture of its one trace and that trace."""
    answer = gw.message(type="scope", action="stop")
    # a trace in flight at the Stop may still come: the newest after half a second of none is the last before Single
    after_scope = answer["sequences"].get("scope", 0)
    while True:
        g = gw.trace("scope", after=after_scope, wait=0.5)
        if g is None:
            break
        after_scope = g[0]
    answer = gw.message(type="persist", on=True, count="record", length_by="infinite", width=args.width,
                        height=args.height, ranges=[[-full, full]] * channels, seq=seq)
    after_pic = answer["sequences"].get("persist", 0)
    # the single trace may be kept before this message's answer is built: it is the first after the Stop's last
    gw.message(type="scope", action="single")
    got = gw.trace("scope", after=after_scope, wait=10)
    if got is None:
        raise RuntimeError("no single trace within 10 s")
    _, headers, frame = got
    picture, deadline = None, time.monotonic() + 10
    while time.monotonic() < deadline:
        g = gw.trace("persist", after=after_pic, wait=1)
        if g is None:
            continue
        after_pic = g[0]
        p = ex.decode_picture(g[2])
        if p["seq"] == seq and p["counted"] >= 1:
            picture = p
            break
    if picture is None:
        raise RuntimeError("no picture of the single trace within 10 s")
    return picture, headers, frame


def compare(name, picture, headers, frame, fs, full):
    kind, chs, points, flags, x0t, dxt = ex.HEADER.unpack_from(frame, 0)
    values = np.frombuffer(frame, dtype="<f4", count=chs * points, offset=32).reshape(chs, points)
    m = (flags >> 24) & 0xFF if flags & (1 << 20) else 0
    check(f"{name}: the scope trace as samples (not minimum-maximum pairs)", not flags & 1, flags)
    W, H = picture["width"], picture["height"]
    p = round(-picture["x0"] * fs)
    S = round(picture["dx"] * W * fs)
    span = values[:, m:points - m]
    check(f"{name}: the picture's x0 = -p/fs and dx = S/(W fs) with whole p and S",
          math.isclose(-p / fs, picture["x0"], rel_tol=1e-12, abs_tol=1e-15)
          and math.isclose(S / (W * fs), picture["dx"], rel_tol=1e-12), f"p {p}, S {S}")
    check(f"{name}: the trace holds the span's S frames", span.shape[1] == S, f"{span.shape[1]} frames, S {S}")
    check(f"{name}: one trace counted", picture["counted"] == 1, picture["counted"])
    phi = 1.0 - (x0t * fs + p)  # the trigger's fraction: the first span frame lies (1 - phi) frames after -p/fs
    print(f"  {name}: fs {fs:g} Hz, S {S}, p {p}, W {W}, H {H}, range +-{full:g} FS, trigger fraction {phi:.4f}, "
          f"first frame index {headers.get('Message-First-Index')}")
    check(f"{name}: the trigger's fraction within [0, 1)", -1e-9 <= phi < 1.0 + 1e-9, phi)
    outside = int(np.count_nonzero(np.abs(span[:picture["channels"]]) >= full))
    if name == "clipped":
        check(f"{name}: some samples lie outside the range", outside > 0, outside)
    print(f"  {name}: {outside} of the samples lie outside the range; the first sample at column coordinate "
          f"{(x0t * fs + p) * W / S:.3f} (expected (1 - phi) W / S = {(1 - phi) * W / S:.3f}), the last at "
          f"{(x0t * fs + p + S - 1) * W / S:.3f} (expected (S - phi) W / S = {(S - phi) * W / S:.3f})")
    top = float(np.float32(full))
    bottom = float(np.float32(-full))
    rows_per_level = H / (top - bottom)
    xscale = W / S
    a = (x0t * fs + p) * xscale  # the first span frame's column coordinate
    xs = [a + k * xscale for k in range(S)]
    for c in range(min(chs, picture["channels"])):
        ys = [(top - float(v)) * rows_per_level for v in span[c]]
        want = per_record(xs, ys, W, H)
        got = picture["pictures"][c]
        diff = int(np.count_nonzero(want != got))
        lit = int(np.count_nonzero(got))
        levels = sorted(set(np.unique(got).tolist()))
        check(f"{name}: channel {c + 1}, the picture drawn again from the trace's samples, pixel for pixel",
              diff == 0, f"{diff} pixels differ of {W * H}; {lit} lit; byte values {levels}")
    return float(np.max(np.abs(span[:picture["channels"]])))


def run():
    url = f"http://127.0.0.1:{args.port}"
    gw = ex.Gateway(url)
    t0 = time.monotonic()
    while True:
        try:
            state = gw.state()
            if state.get("input") is not None:
                break
        except OSError:
            pass
        if time.monotonic() - t0 > 20:
            raise RuntimeError("the gateway gave no state with an input within 20 s")
        time.sleep(0.3)
    fs = float(state["input"]["rate"])
    channels = min(8, int(state["input"]["channels"]))
    scope = state["scope"]
    print(f"{gateway_name()}; input {channels} channels at {fs:g} Hz; scope span {scope['span']} s, position "
          f"{scope['position']}, trigger {scope['slope']} at {scope['level']} FS on channel {scope['channel'] + 1}, "
          f"mode {scope['mode']}")
    gw.message(type="views", scope=True, persist=True, spectrum=False, spectrogram=False, readout=False)
    try:
        if channels >= 2:  # different ranges per channel on an engine that has had no setting
            answer = gw.message(type="persist", on=True, count="record", length_by="infinite", width=args.width,
                                height=args.height, ranges=[[-1.0 / (c + 1), 1.0 / (c + 1)] for c in range(channels)],
                                seq=1.4e9)
            check("different ranges per channel, the engine's first setting: taken",
                  answer["replies"].get("persist.message") == "persistence set", answer["replies"])
        # the level range from half a second of traces, as the example takes it
        after, peak, until = 0, 0.0, time.monotonic() + 0.5
        while time.monotonic() < until:
            got = gw.trace("scope", after=after, wait=0.5)
            if got is not None:
                after = got[0]
                peak = max(peak, float(np.max(np.abs(ex.decode_scope(got[2])[:channels]))))
        if not peak > 0:
            raise RuntimeError("the input is silent")
        full = ex.nice_ceil(1.25 * peak)
        first_peak = None
        for name, seq, span_s in (("inside", 1.5e9, None), ("clipped", 1.5e9 + 1, None), ("1 ms span", 1.5e9 + 2, 0.001)):
            rng = 0.3 * first_peak if name == "clipped" else full
            if span_s is not None:
                gw.message(type="scope", span=span_s, action="run")
            picture, headers, frame = one_trace(gw, fs, channels, rng, seq)
            trace_peak = compare(name, picture, headers, frame, fs, rng)
            if first_peak is None:
                first_peak = trace_peak
            g = picture["pictures"][0]
            cols = np.nonzero(g.max(axis=0))[0]
            if cols.size:
                print(f"  {name}: channel 1's lit columns {cols[0]} to {cols[-1]} of 0 to {picture['width'] - 1}")
    finally:
        for msg in (dict(type="persist", on=False), dict(type="scope", span=scope["span"]),
                    dict(type="scope", action="run"), dict(ex.NO_VIEWS)):
            ex.quietly(gw, **msg)


def main():
    if programs.engines_running():
        print("an engine runs already: this check starts its own, and a gateway attaches to any engine; stop it first")
        sys.exit(2)
    bindir = programs.engine_dir()
    logdir = Path(tempfile.mkdtemp(prefix="scm-axes-"))
    print(f"engine {bindir / programs.ENGINE}; logs in {logdir}")
    elog, glog = open(logdir / "engine.txt", "w"), open(logdir / "gateway.txt", "w")
    eng = subprocess.Popen([str(bindir / programs.ENGINE), "--capture-shared", "--render-shared"], stdout=elog,
                           stderr=subprocess.STDOUT)
    gw = None
    try:
        t0 = time.monotonic()
        while True:  # the engine is up once its directory names it
            pid = None
            try:
                probe = Engine("axes-probe").connect()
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
        except Exception as e:  # a failed check; the cleanup below still runs
            FAILED.append(f"the run stopped: {e!r}")
            print(f"  FAIL the run stopped early: {e!r}")
    finally:
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("axes-stop").connect()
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
