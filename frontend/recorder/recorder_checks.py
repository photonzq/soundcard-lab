"""Offline checks of the recorder (recorder/core.py) and its export (recorder/export.py), against an in-process stand-in
for a stream mapping. Each check prints its value, the reference, the error and the tolerance.

    python frontend/recorder/recorder_checks.py"""
import json
import struct
import sys
import tempfile
import threading
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recorder import export as X  # noqa: E402
from recorder.core import StreamRecorder  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client import reader as R  # noqa: E402

R.atomics.fence = lambda: None  # no shared memory here
FAILS = []


def check(name, value, reference, tolerance):
    err = abs(float(value) - float(reference))
    ok = err <= tolerance
    if not ok:
        FAILS.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {float(value):.6g}, reference {float(reference):.6g}, "
          f"error {err:.3g}, tolerance {tolerance:.3g}")


class FakeStream:
    """An in-process stand-in for StreamMapping with the attributes and methods the reader and recorder use."""

    def __init__(self, capacity=1024, channels=2, largest_write=64, block_capacity=64, rate=1000):
        self.capacity, self.channels, self.largest_write = capacity, channels, largest_write
        self.block_capacity, self.rate = block_capacity, rate
        self.samples = np.zeros((capacity, channels), dtype=np.float32)
        self.blocks = np.zeros(block_capacity, dtype=L.BLOCK_RECORD)
        self.w = 0
        self.nb = 0

    def write(self, n, flags=0):
        frames = ramp(self.w, n, self.channels)
        i = np.arange(self.w, self.w + n) % self.capacity
        self.samples[i] = frames
        r = self.blocks[self.nb % self.block_capacity]
        r["first_index"], r["frames"], r["flags"], r["qpc_100ns"] = self.w, n, flags, 1000 * self.nb
        self.blocks[self.nb % self.block_capacity] = r
        self.nb += 1
        self.w += n

    def write_count(self):
        return self.w

    def block_count(self):
        return self.nb


def ramp(a, n, channels):
    """Frame k holds k in channel 0 and -k in channel 1, so every frame names its own index."""
    return np.stack([np.arange(a, a + n), -np.arange(a, a + n)][:channels], axis=1).astype(np.float32)


def read_f32(rec):
    return np.fromfile(rec.path(".f32"), dtype="<f4").reshape(-1, rec.s.channels)


def check_pre_trigger_across_wrap(tmp):
    print("pre-trigger across the ring's wrap, stop at a frame count")
    s = FakeStream()
    for _ in range(60):
        s.write(50)  # 3000 frames: the ring of 1024 has wrapped twice
    first = s.w - 500  # within the slack C - K = 960
    rec = StreamRecorder(s, tmp / "pre", first, first + 1500, queue_seconds=10, max_poll_frames=256)
    rec.start()
    while rec.poll():
        s.write(50)
    rec.wait(5)
    d = read_f32(rec)
    side = json.loads(rec.path(".json").read_text(encoding="utf-8"))
    check("frames in the file", len(d), 1500, 0)
    check("largest difference from the ramp", np.abs(d - ramp(first, 1500, 2)).max(), 0, 0)
    check("frames missed", side["frames_missed"], 0, 0)
    check("sidecar last index - first index", side["last_index"] - side["first_index"], 1500, 0)
    b = np.fromfile(rec.path(".blocks"), dtype=L.BLOCK_RECORD)
    fi = b["first_index"].astype(np.int64)
    fr = b["frames"].astype(np.int64)
    check("first block record starts at or before the first frame (0: yes)", int(fi[0] > first), 0, 0)
    check("last block record ends at or after the stop (0: yes)", int(fi[-1] + fr[-1] < first + 1500), 0, 0)
    check("block records follow one another without a hole (largest step - packet)", np.abs(np.diff(fi) - 50).max(),
          0, 0)
    return rec


def check_missed_frames_become_zeros(tmp):
    print("frames overwritten before the copy become zeros, with their range in the sidecar")
    s = FakeStream()
    s.write(100)
    rec = StreamRecorder(s, tmp / "gap", s.w, None, queue_seconds=10, max_poll_frames=4096)
    rec.start()
    for _ in range(10):
        s.write(50)
    rec.poll()  # 500 frames copied
    for _ in range(40):
        s.write(50)  # 2000 frames, more than the ring holds: the reader lags
    w_lag = s.w
    rec.poll()
    for _ in range(4):
        s.write(50)
    rec.poll()
    rec.finish("stopped")
    rec.wait(5)
    d = read_f32(rec)
    side = json.loads(rec.path(".json").read_text(encoding="utf-8"))
    expect_valid = w_lag + s.largest_write - s.capacity  # the oldest frame still valid at the lagging poll (Eq. 7)
    expect_missed = expect_valid - (100 + 500)
    check("frames missed", side["frames_missed"], expect_missed, 0)
    check("gap entries", len(side["missed"]), 1, 0)
    check("first missed index", side["missed"][0][0], 600, 0)
    check("frames in the file = all frames of the span", len(d), s.w - 100, 0)
    k = np.arange(len(d)) + 100
    gap = (k >= 600) & (k < expect_valid)
    check("largest sample in the gap", np.abs(d[gap]).max(), 0, 0)
    check("largest difference from the ramp outside the gap", np.abs(d[~gap] - ramp(100, len(d), 2)[~gap]).max(), 0, 0)
    check("sidecar records how it ended (stopped: 0)", int(side["ended"] != "stopped"), 0, 0)


def check_queue_limit(tmp):
    print("a full queue stops the copy; the ring's slack then applies")
    s = FakeStream()
    rec = StreamRecorder(s, tmp / "queue", 0, None, queue_seconds=0.3, max_poll_frames=4096)  # 300 frames
    gate = threading.Event()
    run = rec._write_loop

    def slow_writer():
        gate.wait(10)  # a disk that stalls
        run()

    rec._write_loop = slow_writer
    rec.start()
    for _ in range(8):
        s.write(50)
    rec.poll()  # 400 frames queued: over the limit
    check("frames queued while the disk stalls", rec.next_index, 400, 0)
    for _ in range(4):
        s.write(50)
    rec.poll()
    check("frames copied while the queue is full", rec.next_index, 400, 0)
    for _ in range(30):
        s.write(50)  # the stall lasts longer than the ring's slack
    gate.set()
    t0 = time.monotonic()
    while rec.queued_bytes and time.monotonic() - t0 < 5:
        time.sleep(0.01)
    rec.poll()
    rec.finish("stopped")
    rec.wait(5)
    side = json.loads(rec.path(".json").read_text(encoding="utf-8"))
    expect_missed = (s.w + s.largest_write - s.capacity) - 400
    check("frames missed after the stall", side["frames_missed"], expect_missed, 0)
    check("frames in the file", len(read_f32(rec)), s.w, 0)


def check_export(tmp, rec):
    print("export to WAV (read back with scipy) and RF64 (read back field by field)")
    d = read_f32(rec)
    out, fmt, frames = X.export(rec.path(".json"), tmp / "pre.wav", "wav")
    try:
        from scipy.io import wavfile
        rate, w = wavfile.read(out)
        check("WAV sample rate", rate, rec.s.rate, 0)
        check("WAV largest difference", np.abs(w - d).max(), 0, 0)
    except ImportError:
        print("  (scipy not available; WAV read-back skipped)")
    out, fmt, frames = X.export(rec.path(".json"), tmp / "pre.rf64.wav", "rf64")
    b = out.read_bytes()
    check("RF64 tag (1: RF64)", int(b[:4] == b"RF64"), 1, 0)
    check("RF64 RIFF size field (0xFFFFFFFF)", struct.unpack_from("<I", b, 4)[0], 0xFFFFFFFF, 0)
    riff, data, count = struct.unpack_from("<QQQ", b, 20)
    check("ds64 riffSize = file size - 8", riff, len(b) - 8, 0)
    check("ds64 dataSize", data, d.nbytes, 0)
    check("ds64 sampleCount (frames)", count, len(d), 0)
    fmt_at = b.index(b"fmt ")
    tag, ch, rate = struct.unpack_from("<HHI", b, fmt_at + 8)
    check("format tag (3: IEEE float)", tag, 3, 0)
    check("channels", ch, 2, 0)
    check("sample rate", rate, rec.s.rate, 0)
    data_at = b.index(b"data", fmt_at)
    check("data chunk size field (0xFFFFFFFF)", struct.unpack_from("<I", b, data_at + 4)[0], 0xFFFFFFFF, 0)
    r = np.frombuffer(b[data_at + 8:data_at + 8 + data], dtype="<f4").reshape(-1, 2)
    check("RF64 largest difference", np.abs(r - d).max(), 0, 0)


def main():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        rec = check_pre_trigger_across_wrap(tmp)
        check_missed_frames_become_zeros(tmp)
        check_queue_limit(tmp)
        check_export(tmp, rec)
    print(f"{len(FAILS)} failed" + (": " + ", ".join(FAILS) if FAILS else ""))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
