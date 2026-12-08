import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "frontend" / "checks"))
from end_to_end_check import engine_bin
from scm_client import layout as L
from scm_client.engine import Engine, EngineGone
from scm_client.reader import StreamReader

out = Path(tempfile.mkdtemp(prefix="scm-fra-sweep-audit-"))
print(f"Sweep audit artifacts in {out}")
sample_rate = 48000
sample_count = 3 * sample_rate


def connect(proc):
    deadline = time.monotonic() + 8
    while proc.poll() is None and time.monotonic() < deadline:
        try:
            e = Engine("temporary-sweep-test").connect()
        except EngineGone:
            time.sleep(0.08)
            continue
        if e.pid == proc.pid:
            return e
        e.close()
        raise RuntimeError("another engine owns the directory")
    raise RuntimeError("engine did not start")


def wait_for_counts(streams, points):
    deadline = time.monotonic() + 6
    while any(s.write_count() < start + sample_count for s, start in zip(streams, points)):
        if time.monotonic() >= deadline:
            raise TimeoutError("audio did not reach the requested index")
        time.sleep(0.04)


def trial(e, streams, name):
    time.sleep(0.3)
    points = [s.write_count() for s in streams]
    time.sleep(0.20)
    cmd = e.command(L.CMD_SOURCE_SET, target=0,
                    iargs=(L.SOURCE_KINDS["sweep"] | (1 << 8), 3),
                    args=(150., 10 ** (-24 / 20), 0., 9000., 1.8, 0.025, 0.))
    if cmd["result_code"]:
        raise RuntimeError(cmd)
    wait_for_counts(streams, points)
    status = e.command(L.CMD_SOURCE_STATUS)
    assert int(status["results"][0]) == 0, status
    names = ("output", "input")
    files = []
    for s, start, role in zip(streams, points, names):
        reader = StreamReader(s, sample_count)
        reader.start_at(start)
        copy = reader.poll()
        assert copy.first_index == start and not copy.missed and len(copy.data) == sample_count
        assert copy.pieces == [(start, sample_count, False)], copy.pieces
        data = np.ascontiguousarray(copy.data[:, 0], dtype="<f4")
        assert np.all(np.isfinite(data))
        file = out / f"{name}-{role}.f32"
        data.tofile(file)
        files.append(file)
        print(f"{name} {role}: continuous {sample_count} frames at {start}, peak {np.max(abs(data)):.7g} FS")
    print(f"{name}: received source command {cmd['reply']}, actual duration {cmd['results'][2]:.6f} s")
    subprocess.run([sys.argv[1], str(sample_count), *map(str, files),
                    str(out / f"{name}-response.csv")], check=True)


def run(mode, names):
    with (out / f"live-sweep-{mode}-engine.txt").open("w", encoding="utf-8") as log:
        p = subprocess.Popen([str(engine_bin() / "engine.exe"), "--capture-shared", "--processing", mode,
                              "--render-shared"], stdout=log, stderr=subprocess.STDOUT)
        e = None
        streams = []
        try:
            e = connect(p)
            state = e.state()
            slots = {int(s["direction"]): i for i, s in enumerate(state["streams"]) if s["in_use"]}
            for key in (1, 0):
                streams.append(e.stream(slots[key]))
            assert all(s.rate == sample_rate for s in streams)
            for name in names:
                trial(e, streams, name)
        finally:
            for s in streams:
                s.close()
            if e is not None:
                try:
                    e.command(L.CMD_SHUTDOWN)
                finally:
                    e.close()
            else:
                p.terminate()
            try:
                p.wait(5)
            except subprocess.TimeoutExpired:
                p.terminate()
                p.wait(5)


if len(sys.argv) != 2:
    raise SystemExit("Usage: live_sweep_audit.py <absolute path to fra_audit.exe>")

run("raw", ("live-raw-a", "live-raw-b"))
run("default", ("live-default",))

def response(name):
    return np.genfromtxt(out / f"{name}-response.csv", delimiter=",", names=True)


raw_a, raw_b, default = (response(n) for n in ("live-raw-a", "live-raw-b", "live-default"))
band = (raw_a["frequency_hz"] >= 250) & (raw_a["frequency_hz"] <= 8000)
a, b, d = (r["gain_db"][band] for r in (raw_a, raw_b, default))
print(f"250 Hz to 8 kHz raw magnitude repeat difference |dB| p50/p90: "
      f"{np.median(abs(a-b)):.3f}/{np.percentile(abs(a-b),90):.3f}")
print(f"250 Hz to 8 kHz shared default minus shared raw mean traces (dB) p10/p50/p90: "
      f"{np.percentile(d-(a+b)/2,[10,50,90])}")
