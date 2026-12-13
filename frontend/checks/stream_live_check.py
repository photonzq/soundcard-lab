"""Live check of file playback from disk (SRC_STREAM, plan Section 48.2; interfaces.md, Section 12.1) through the engine
and the gateway, with the engine's output ring compared frame by frame against the files played.

The check starts its own engine and gateway, writes test WAV files (float32, so that every frame can be compared
exactly) into a data folder of its own, and plays them as the Generator page does, with the gateway's "source" and
"stream" messages. The output ring holds what the engine rendered (after the level limit), so a frame there is either
silence, a frame of the file (exactly), or a frame inside a ramp (a pause, a seek, the end).

Default run (about 40 s):
  A. a two-channel file started from its first channel with its second on a new row: every frame of both outputs is
     the file's; a pause holds the position and leaves silence; play resumes where it stopped; a seek plays from the
     new position; a gain of -6.02 dB halves the frames; the end of the file ends both rows;
  B. two one-channel files on two rows that play together: frame k of each on the same output frame;
  C. a 1 s file looped: the frames repeat the file exactly;
  D. a 44.1 kHz file resampled to the output's rate: the tone's frequency and level;
  E. a file sent with the upload route plays.

--pure --minutes M: a single two-channel tone file of M minutes (the "minimarathon" with M = 10) played without
interruption, every frame compared, and a record each second of the position, the read-ahead, the underruns, the
compared and mismatched frames, the frames the reader missed, and the engine's and gateway's processor and memory use
(--report writes them as JSON).

Run:
    python frontend/checks/stream_live_check.py [--engine PATH] [--gateway PATH] [--port 8786]
    python frontend/checks/stream_live_check.py --pure --minutes 10 --level-dbfs -15 --report mini.json
"""
import argparse
import asyncio
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from aiohttp import ClientSession, WSMsgType

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from end_to_end_check import FAILED, check, engine_bin  # noqa: E402
from scm_client import programs  # noqa: E402
from gateway_cmd import gateway_command  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client import reader as R  # noqa: E402
from scm_client.engine import Engine  # noqa: E402

try:
    import psutil
except ImportError:  # the record then has no processor figures
    psutil = None


# ---- test files -------------------------------------------------------------------------------------------------------

def write_float_wav(path: Path, fs: int, channels: int, frames: int, make, chunk=1 << 18):
    """A float32 WAV file of `frames` frames, written in chunks: make(first, n) gives n x channels float32 frames."""
    data_bytes = frames * channels * 4
    with open(path, "wb") as f:
        f.write(b"RIFF" + struct.pack("<I", 36 + data_bytes) + b"WAVE")
        f.write(b"fmt " + struct.pack("<IHHIIHH", 16, 3, channels, fs, fs * channels * 4, channels * 4, 32))
        f.write(b"data" + struct.pack("<I", data_bytes))
        for first in range(0, frames, chunk):
            n = min(chunk, frames - first)
            f.write(np.ascontiguousarray(make(first, n), dtype=np.float32).tobytes())


def tones(freqs, phases, amp, fs):
    def make(first, n):
        t = (first + np.arange(n, dtype=np.float64)) / fs
        return np.stack([amp * np.sin(2.0 * math.pi * f * t + p) for f, p in zip(freqs, phases)], axis=1)
    return make


def wav_frames(path: Path, channels: int):
    """The float32 frames of a file written by write_float_wav, memory-mapped (frames x channels)."""
    return np.memmap(path, dtype=np.float32, mode="r", offset=44).reshape(-1, channels)


class Locator:
    """Where a frame of the output lies in a file of distinct frames: the frames as 64-bit keys (two float32 bit
    patterns, or one), sorted once."""

    def __init__(self, frames: np.ndarray):
        u = np.ascontiguousarray(frames).view(np.uint32)
        keys = (u[:, 0].astype(np.uint64) << np.uint64(32)) | (u[:, 1].astype(np.uint64) if u.shape[1] > 1 else 0)
        self.order = np.argsort(keys, kind="stable")
        self.keys = keys[self.order]

    def find(self, frame) -> int:
        u = np.ascontiguousarray(frame, dtype=np.float32).view(np.uint32)
        key = (np.uint64(u[0]) << np.uint64(32)) | (np.uint64(u[1]) if len(u) > 1 else np.uint64(0))
        i = np.searchsorted(self.keys, key)
        return int(self.order[i]) if i < len(self.keys) and self.keys[i] == key else -1


# ---- the page's side ------------------------------------------------------------------------------------------------

class Page:
    def __init__(self, ws):
        self.ws = ws
        self.state = None
        self._ev = asyncio.Event()
        self._task = asyncio.create_task(self._pump())

    async def _pump(self):
        async for msg in self.ws:
            if msg.type == WSMsgType.TEXT:
                m = json.loads(msg.data)
                if m.get("type") == "state":
                    self.state = m
                    self._ev.set()

    async def send(self, obj):
        await self.ws.send_json(obj)

    async def wait_for(self, pred, timeout=8.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                if pred():
                    return True
            except (KeyError, TypeError, IndexError, AttributeError):
                pass
            self._ev.clear()
            try:
                await asyncio.wait_for(self._ev.wait(), timeout=0.25)
            except asyncio.TimeoutError:
                pass
        try:
            return bool(pred())
        except (KeyError, TypeError, IndexError, AttributeError):
            return False

    def row(self, k):
        return self.state["sources"][k]

    async def close(self):
        await self.ws.close()
        self._task.cancel()
        try:
            await self._task
        except asyncio.CancelledError:
            pass


class OutputTap:
    """The engine's output ring, read as a client that the engine does not wait for (scm_client.reader)."""

    def __init__(self, engine, slot):
        self.stream = engine.stream(slot)
        self.reader = R.StreamReader(self.stream, max_frames=1 << 22)
        self.reader.poll()

    def poll(self):
        r = self.reader.poll()
        return r.first_index, r.data, r.missed

    async def take(self, seconds, fs, settle=0.4):
        """The output's frames for `seconds`, after `settle` seconds whose frames are dropped: the output is rendered
        ahead of the device by up to its buffer (200 ms in shared mode), so frames read just after a command may have
        been rendered before it."""
        await asyncio.sleep(settle)
        self.poll()
        parts, first, missed = [], None, 0
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            await asyncio.sleep(0.02)
            fi, d, m = self.poll()
            missed += m
            if len(d):
                if first is None:
                    first = fi
                parts.append(d)
        data = np.concatenate(parts) if parts else np.zeros((0, self.stream.channels), np.float32)
        return first, data, missed


def classify(data, frames, loc, cols=(0, 1)):
    """Each output frame (the columns `cols`) as silence, a file frame (and which) or neither (a ramp). Returns the
    counts, the file index of each matched frame (-1 elsewhere), and whether every match follows the one before it."""
    out = np.ascontiguousarray(data[:, list(cols)])
    idx = np.full(len(out), -1, dtype=np.int64)
    silent = np.all(out == 0.0, axis=1)
    i = 0
    n = len(out)
    while i < n:
        if silent[i]:
            i += 1
            continue
        k = loc.find(out[i])
        if k < 0:
            i += 1
            continue
        m = min(n - i, len(frames) - k)  # the run of frames that follow the file from k
        eq = np.all(out[i:i + m] == frames[k:k + m], axis=1)
        run = m if eq.all() else int(np.argmin(eq))
        idx[i:i + run] = np.arange(k, k + run)
        i += max(run, 1)
    matched = idx >= 0
    return int(silent.sum()), int(matched.sum()), int(n - silent.sum() - matched.sum()), idx


# ---- the run ------------------------------------------------------------------------------------------------------------

async def start_processes(tmp, engine_path, gateway_path, port):
    eng_log = open(tmp / "engine.log", "wb")
    gw_log = open(tmp / "gateway.log", "wb")
    eng = subprocess.Popen([engine_path, "--capture-shared", "--render-shared"], stdout=eng_log, stderr=subprocess.STDOUT)
    e = None
    deadline = time.monotonic() + 12.0
    while time.monotonic() < deadline:
        try:
            e = Engine("stream-live-check").connect()
            if e.pid == eng.pid:
                break
            e.close()
            e = None
        except Exception:
            await asyncio.sleep(0.15)
    if e is None:
        raise RuntimeError("the engine did not start: " + (tmp / "engine.log").read_text(errors="replace"))
    gw_cmd = [gateway_path] + gateway_command()[1:] + ["--port", str(port)]
    gw = subprocess.Popen(gw_cmd, stdout=gw_log, stderr=subprocess.STDOUT)
    return e, eng, gw, (eng_log, gw_log)


def stop_processes(e, eng, gw, logs):
    if gw is not None and gw.poll() is None:
        gw.terminate()
        try:
            gw.wait(timeout=4.0)
        except subprocess.TimeoutExpired:
            gw.kill()
    if eng is not None and eng.poll() is None:
        try:
            if e is not None:
                e.command(L.CMD_SHUTDOWN)
        except Exception:
            pass
        try:
            eng.wait(timeout=5.0)
        except subprocess.TimeoutExpired:
            eng.kill()
    if e is not None:
        try:
            e.close()
        except Exception:
            pass
    for f in logs:
        f.close()


async def connect_page(sess, base):
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        try:
            async with sess.get(f"{base}/generator") as r:
                if r.status == 200:
                    break
        except Exception:
            pass
        await asyncio.sleep(0.15)
    page = Page(await sess.ws_connect(f"{base}/ws"))
    await page.send({"type": "views", "scope": False, "spectrum": False, "spectrogram": False, "out_scope": False,
                     "out_spectrum": False, "readout": False})
    ok = await page.wait_for(lambda: page.state.get("output") is not None and page.state["output"].get("rate"), 10.0)
    check("the gateway serves the page and sees the engine's output (1 = yes)", 1 if ok else 0, 1, 0)
    return page


def stream_row(**kw):
    m = {"type": "source", "kind": "stream", "stream_channel": "1", "stream_with": -1, "gain_db": 0.0, "ramp_ms": 0.0,
         "stream_rate_mode": "resample"}
    m.update(kw)
    return m


async def set_folder(page, folder):
    await page.send({"type": "record", "dir": str(folder)})
    await page.wait_for(lambda: page.state.get("record", {}).get("dir") == str(folder), 4.0)


async def run_pure(args, page, tap, fs, data_dir, report):
    """The minimarathon: one two-channel tone file played through, every frame compared, a record each second."""
    frames = int(round(args.minutes * 60 * fs))
    amp = 10.0 ** (args.level_dbfs / 20.0)
    path = data_dir / "minimarathon.wav"
    t0 = time.monotonic()
    write_float_wav(path, fs, 2, frames, tones([997.0, 1499.0], [0.3, 0.7], amp, fs))
    print(f"wrote {path.name}: {frames} frames ({args.minutes} min) of 997 Hz and 1499 Hz at {args.level_dbfs} dBFS peak "
          f"in {time.monotonic() - t0:.1f} s")
    ref = wav_frames(path, 2)
    await page.send(stream_row(slot=0, stream_file=path.name, stream_pair=True, channels=1, on=True))
    started = await page.wait_for(lambda: page.row(0)["on"] and page.row(0).get("stream_state") in ("playing", "starting"),
                                  10.0)
    check("the minimarathon file plays (1 = yes)", 1 if started else 0, 1, 0)
    pair = [k for k, s in enumerate(page.state["sources"]) if s.get("kind") == "stream" and s.get("stream_with") == 0]
    check("its second channel has a row of its own (count)", len(pair), 1, 0)
    procs = {}
    if psutil:
        for name, pid in (("engine", args.engine_pid), ("gateway", args.gateway_pid)):
            try:
                procs[name] = psutil.Process(pid)
                procs[name].cpu_percent(None)
            except Exception:
                pass
    n0 = None  # the output index of file frame 0
    compared = mismatched = missed = 0
    last_tick = time.monotonic()
    seconds = []
    end_by = time.monotonic() + args.minutes * 60 + 30
    ended = False
    while time.monotonic() < end_by:
        await asyncio.sleep(0.02)
        fi, d, m = tap.poll()
        missed += m
        if len(d):
            if n0 is None:
                nz = np.nonzero(np.any(d[:, :2] != 0.0, axis=1))[0]
                if len(nz):
                    n0 = fi + int(nz[0])
            if n0 is not None:
                k0 = fi - n0
                a, b = max(0, -k0), min(len(d), frames - k0)
                if b > a:
                    got = d[a:b, :2]
                    want = ref[k0 + a:k0 + b]
                    bad = np.any(got != want, axis=1)
                    compared += b - a
                    mismatched += int(bad.sum())
                tail = d[max(b, a):]  # after the file's end: silence
                if k0 + len(d) > frames and len(tail):
                    mismatched += int(np.any(tail[:, :2] != 0.0, axis=1).sum())
        now = time.monotonic()
        if now - last_tick >= 1.0:
            last_tick = now
            s = page.row(0)
            rec = {"t": round(now - t0, 3), "position_s": s.get("stream_position_s"), "fill_s": s.get("stream_fill_s"),
                   "underruns": s.get("stream_underruns"), "starved_frames": s.get("stream_starved_frames"),
                   "state": s.get("stream_state"), "compared": compared, "mismatched": mismatched, "missed": missed}
            for name, p in procs.items():
                try:
                    rec[name + "_cpu"] = p.cpu_percent(None)
                    rec[name + "_rss_mb"] = p.memory_info().rss / 2 ** 20
                except Exception:
                    pass
            seconds.append(rec)
            if len(seconds) % 30 == 0:
                print(f"  {rec['t']:7.1f} s: position {rec['position_s']}, read ahead {rec['fill_s']}, compared "
                      f"{compared}, mismatched {mismatched}, missed {missed}, underruns {rec['underruns']}")
            if not s["on"] and s.get("message") == "ended":
                ended = True
                break
    s = page.row(0)
    check("the minimarathon ends by itself at the file's end (1 = yes)", 1 if ended else 0, 1, 0)
    check("frames compared: every frame of the file", compared, frames, 0)
    check("frames that differ from the file (both outputs)", mismatched, 0, 0)
    check("frames the reader missed (0: the comparison saw them all)", missed, 0, 0)
    last = seconds[-1] if seconds else {}
    under = max((r.get("underruns") or 0) for r in seconds) if seconds else -1
    check("underruns during the run", under, 0, 0)
    check("frames played as gaps (starved)", max((r.get("starved_frames") or 0) for r in seconds) if seconds else -1, 0, 0)
    fills = [r["fill_s"] for r in seconds if r.get("fill_s") is not None and r.get("state") == "playing"]
    if fills:
        print(f"read ahead while playing: least {min(fills):.2f} s, mean {sum(fills) / len(fills):.2f} s")
    if report:
        Path(report).write_text(json.dumps({"fs": fs, "frames": frames, "minutes": args.minutes,
                                            "level_dbfs": args.level_dbfs, "seconds": seconds,
                                            "compared": compared, "mismatched": mismatched, "missed": missed,
                                            "ended": ended}, indent=1), encoding="utf-8")
        print(f"record written to {report}")
    del ref


async def run_features(page, tap, fs, data_dir, sess, base):
    amp = 10.0 ** (-15.0 / 20.0)
    # A: a two-channel file of 30 s, its second channel on a new row
    a_frames = 30 * fs
    a_path = data_dir / "two_channels.wav"
    # frequencies whose frames never repeat within the file (997 and 1499 Hz would repeat every second at 48 kHz),
    # so that a frame of the output names one place in the file
    write_float_wav(a_path, fs, 2, a_frames, tones([997.0137, 1499.0293], [0.3, 0.7], amp, fs))
    a = wav_frames(a_path, 2)
    loc = Locator(a)
    await page.send(stream_row(slot=0, stream_file=a_path.name, stream_pair=True, channels=1, on=True))
    ok = await page.wait_for(lambda: page.row(0)["on"], 8.0)
    pair = [k for k, s in enumerate(page.state["sources"]) if s.get("kind") == "stream" and s.get("stream_with") == 0]
    check("A: the two-channel file plays, with its second channel on a new row (1 = yes)",
          1 if ok and len(pair) == 1 and page.row(pair[0])["stream_channel"] == "2" and page.row(pair[0])["on"] else 0, 1, 0)
    first, d, missed = await tap.take(3.0, fs)
    sil, hit, other, idx = classify(d, a, loc)
    check("A: 3 s of output: frames that are the file's, in order (share)", hit / max(1, hit + other), 1.0, 0.0)
    nz = idx[idx >= 0]
    check("A: they follow one another without a gap or a repeat (1 = yes)",
          1 if len(nz) > 1 and np.all(np.diff(nz) == 1) else 0, 1, 0)
    check("A: output 1 plays channel 1 and output 2 channel 2 (1 = yes; a swap would not match)", 1 if hit > 0 else 0, 1, 0)
    # pause: silence after the ramp, the position holds
    await page.send({"type": "stream", "slot": 0, "action": "pause"})
    await asyncio.sleep(1.2)  # the state (once a second) after the ramp
    p0 = page.row(0).get("stream_position_s")
    _, d, _ = await tap.take(1.2, fs, settle=0.0)
    p1 = page.row(0).get("stream_position_s")
    check("A: paused: the output is silent (peak)", float(np.max(np.abs(d[:, :2]))) if len(d) else -1.0, 0.0, 0.0)
    check("A: paused: the position holds (s)", (p1 or 0) - (p0 or 0), 0.0, 1e-9)
    await page.send({"type": "stream", "slot": 0, "action": "play"})
    _, d, _ = await tap.take(1.0, fs)
    sil, hit, other, idx = classify(d, a, loc)
    k_resume = int(idx[idx >= 0][0]) if np.any(idx >= 0) else -1
    check("A: play again: frames that are the file's after the ramp in (share)", hit / max(1, hit + other), 1.0, 0.01)
    # the first frame read lies the settle (0.4 s) and the render-ahead (up to 0.2 s) past the paused position
    check("A: ... and it resumes where it stopped: the first frame read, less the paused position (s)",
          k_resume / fs - (p1 or 0.0), 0.45, 0.25)
    # seek
    await page.send({"type": "stream", "slot": 0, "action": "seek", "position_s": 20.0})
    await asyncio.sleep(0.5)
    _, d, _ = await tap.take(0.5, fs)
    sil, hit, other, idx = classify(d, a, loc)
    ks = idx[idx >= 0]
    check("A: a seek to 20 s: the frames played lie after 20 s (1 = yes)", 1 if len(ks) and ks[0] >= 20 * fs else 0, 1, 0)
    check("A: ... and are the file's (share)", hit / max(1, hit + other), 1.0, 0.0)
    # gain -6.02 dB on the first row: its frames halve (exact in float: a power of two)
    await page.send(stream_row(slot=0, stream_file=a_path.name, channels=1, gain_db=20.0 * math.log10(0.5)))
    await asyncio.sleep(0.3)
    _, d, _ = await tap.take(0.3, fs)
    half = d.copy()
    half[:, 0] *= 2.0
    sil, hit, other, idx = classify(half, a, loc)
    check("A: gain -6.02 dB: output 1 is half the file's channel 1 (share of frames)", hit / max(1, hit + other), 1.0, 0.0)
    # the end: let the file run out from 28 s
    await page.send({"type": "stream", "slot": 0, "action": "seek", "position_s": 28.0})
    ended = await page.wait_for(lambda: not page.row(0)["on"] and page.row(0).get("message") == "ended", 8.0)
    check("A: the end of the file ends the row with 'ended' (1 = yes)", 1 if ended else 0, 1, 0)
    check("A: ... and its second row (1 = off)", 0 if page.row(pair[0])["on"] else 1, 1, 0)
    for k in pair:  # the second row back to a plain row for the next part
        await page.send({"type": "source", "slot": k, "kind": "wave", "on": False})
    # B: two one-channel files playing together
    b1, b2 = data_dir / "left.wav", data_dir / "right.wav"
    write_float_wav(b1, fs, 1, 5 * fs, tones([700.0071], [0.2], amp, fs))
    write_float_wav(b2, fs, 1, 5 * fs, tones([1100.0113], [0.9], amp, fs))
    f1, f2 = wav_frames(b1, 1), wav_frames(b2, 1)
    await page.send(stream_row(slot=0, stream_file=b1.name, channels=1))
    await page.send(stream_row(slot=2, stream_file=b2.name, stream_with=0, channels=2))
    await page.send(stream_row(slot=0, stream_file=b1.name, channels=1, on=True))
    ok = await page.wait_for(lambda: page.row(0)["on"] and page.row(2)["on"], 8.0)
    check("B: two one-channel files on two rows play together (1 = yes)", 1 if ok else 0, 1, 0)
    _, d, _ = await tap.take(2.0, fs)
    l1, l2 = Locator(f1), Locator(f2)
    _, h1, o1, i1 = classify(d, f1, l1, cols=(0,))
    _, h2, o2, i2 = classify(d, f2, l2, cols=(1,))
    both = (i1 >= 0) & (i2 >= 0)
    check("B: output 1 is the first file, output 2 the second (share of frames)", (h1 + h2) / max(1, h1 + h2 + o1 + o2), 1.0,
          0.0)
    check("B: on every output frame both files are at the same frame (1 = yes)",
          1 if both.sum() > fs and np.all(i1[both] == i2[both]) else 0, 1, 0)
    await page.send({"type": "source", "slot": 0, "on": False})
    await page.wait_for(lambda: not page.row(0)["on"], 4.0)
    await page.send({"type": "source", "slot": 2, "kind": "wave", "on": False})
    # C: a 1 s file looped
    c = data_dir / "loop.wav"
    write_float_wav(c, fs, 2, fs, tones([500.0071, 1000.0137], [0.4, 0.1], amp, fs))
    cf = wav_frames(c, 2)
    await page.send(stream_row(slot=0, stream_file=c.name, channels=1, stream_loop=True, on=True))
    await page.send({"type": "stream", "slot": 0, "action": "loop", "loop": True})
    await page.wait_for(lambda: page.row(0)["on"], 8.0)
    _, d, _ = await tap.take(3.5, fs)
    out1 = np.ascontiguousarray(d[:, :1])
    sil, hit, other, idx = classify(np.concatenate([out1, out1], axis=1), np.ascontiguousarray(cf[:, :1].repeat(2, axis=1)),
                                    Locator(np.ascontiguousarray(cf[:, :1].repeat(2, axis=1))))
    ks = idx[idx >= 0]
    wraps = int(np.sum(np.diff(ks) < 0)) if len(ks) > 1 else 0
    check("C: looped: output 1 is the file's channel 1 (share of frames)", hit / max(1, hit + other), 1.0, 0.0)
    check("C: 3.5 s of a 1 s file wrap at least 2 times (count)", min(wraps, 2), 2, 0)
    check("C: each wrap goes from the file's last frame to its first (1 = yes)",
          1 if all(ks[i] == fs - 1 and ks[i + 1] == 0 for i in np.nonzero(np.diff(ks) < 0)[0]) else 0, 1, 0)
    await page.send({"type": "source", "slot": 0, "on": False})
    await page.wait_for(lambda: not page.row(0)["on"], 4.0)
    # D: a 44.1 kHz file resampled
    other_fs = 44100 if fs != 44100 else 48000
    dpath = data_dir / "rate.wav"
    write_float_wav(dpath, other_fs, 1, 3 * other_fs, tones([997.0], [0.0], amp, other_fs))
    await page.send(stream_row(slot=0, stream_file=dpath.name, channels=1, on=True))
    await page.wait_for(lambda: page.row(0)["on"], 8.0)
    await asyncio.sleep(0.5)
    _, d, _ = await tap.take(1.2, fs)
    # one whole second (997 Hz on a bin of 1 Hz), Hann window, the peak by Gaussian interpolation (a parabola through
    # the log magnitudes, whose bias for a Hann window is far below the 0.05 Hz asked for); a frame count that is not a
    # whole number of seconds put the tone between bins, where a plain parabola erred by up to 0.05 Hz
    x = d[:fs, 0].astype(np.float64)
    n = len(x)
    w = np.hanning(n)
    spec = np.abs(np.fft.rfft(x * w))
    k = int(np.argmax(spec[1:])) + 1
    la, lb, lc = np.log(spec[k - 1]), np.log(spec[k]), np.log(spec[k + 1])
    kf = k + 0.5 * (la - lc) / (la - 2 * lb + lc)
    check(f"D: a {other_fs} Hz file resampled to {fs} Hz: the tone's frequency (Hz)", kf * fs / n, 997.0, 0.05)
    check("D: ... its peak level (dBFS)", 20.0 * math.log10(math.sqrt(2.0) * float(np.sqrt(np.mean(x * x)))), -15.0, 0.02)
    check("D: the row says it was resampled (1 = yes)", 1 if "resampled" in page.row(0).get("stream_note", "") else 0, 1, 0)
    await page.send({"type": "source", "slot": 0, "on": False})
    await page.wait_for(lambda: not page.row(0)["on"], 4.0)
    # E: a file sent with the upload route
    epath = data_dir.parent / "sent take.wav"
    write_float_wav(epath, fs, 1, 2 * fs, tones([1234.0], [0.5], amp, fs))
    async with sess.post(f"{base}/api/generator/stream_upload?name=sent%20take.wav", data=epath.read_bytes()) as r:
        up = await r.json()
    check("E: the upload route takes a WAV file (1 = yes)", 1 if r.status == 200 and up.get("ok") else 0, 1, 0)
    await page.send(stream_row(slot=0, stream_file=up.get("file", ""), channels=1, on=True))
    await page.wait_for(lambda: page.row(0)["on"], 8.0)
    _, d, _ = await tap.take(1.0, fs)
    ef = wav_frames(epath, 1)
    sil, hit, other, _ = classify(np.ascontiguousarray(d[:, :1]), ef, Locator(ef), cols=(0,))
    check("E: the sent file plays frame for frame (share)", hit / max(1, hit + other), 1.0, 0.0)
    await page.send({"type": "source", "slot": 0, "on": False})


async def main_async(args):
    tmp = Path(tempfile.mkdtemp(prefix="scm-stream-live-"))
    data_dir = tmp / "data"
    data_dir.mkdir()
    e = eng = gw = None
    logs = ()
    try:
        e, eng, gw, logs = await start_processes(tmp, args.engine, args.gateway, args.port)
        args.engine_pid, args.gateway_pid = eng.pid, gw.pid
        base = f"http://127.0.0.1:{args.port}"
        async with ClientSession() as sess:
            page = await connect_page(sess, base)
            out = page.state["output"]
            fs = int(out["rate"])
            print(f"output: {out.get('device')} at {fs} Hz, {out.get('channels')} channels")
            tap = OutputTap(e, int(out["slot"]))
            await set_folder(page, data_dir)
            if args.pure:
                await run_pure(args, page, tap, fs, data_dir, args.report)
            else:
                await run_features(page, tap, fs, data_dir, sess, base)
            await page.close()
    finally:
        stop_processes(e, eng, gw, logs)
        if args.keep:
            print(f"kept {tmp}")
        else:
            shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8786)
    ap.add_argument("--engine", default=os.environ.get("SCM_ENGINE_BIN", ""))
    ap.add_argument("--gateway", default=os.environ.get("SCM_GATEWAY_BIN", ""))
    ap.add_argument("--pure", action="store_true", help="one file played through (the minimarathon)")
    ap.add_argument("--minutes", type=float, default=10.0)
    ap.add_argument("--level-dbfs", type=float, default=-15.0)
    ap.add_argument("--report", default="")
    ap.add_argument("--keep", action="store_true", help="keep the temporary folder (logs, files)")
    args = ap.parse_args()
    # SCM_ENGINE_BIN and engine_bin() name the engine's folder, as for every other check; --engine may name either
    eng = Path(args.engine or engine_bin())
    args.engine = str(eng / programs.ENGINE if eng.is_dir() else eng)
    args.gateway = args.gateway or str(gateway_command()[0])
    asyncio.run(main_async(args))
    print("all checks passed" if not FAILED else f"FAILED: {FAILED}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
