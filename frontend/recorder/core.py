"""The recorder of one stream: a copy step that reads the stream's ring and block records as a reader the engine does
not wait for, a queue in RAM, and a writer thread that writes three files (notes/framework/recording.md, Sections 3.3
and 5):

- `<base>.f32`: the interleaved 32-bit float frames, little-endian; frame k of the file is engine index first + k;
- `<base>.blocks`: the stream's 32-byte block records (framework_plan.md, Section 5) whose frames overlap the span;
- `<base>.json`: the sidecar: stream, device, format, the first index and its time, the frames missed and filled with
  zeros, the events of the span, and at the end the last index and how the recording ended.

Frames the reader could not copy in time (overwritten in the ring) are written as zeros, and their index range is
listed in the sidecar, so the file's time line never shifts. The copy step never waits for the disk: when the queue
holds more than its limit it copies nothing until the writer has caught up, and the ring's own slack then applies."""
import json
import queue
import threading
import time
from pathlib import Path

import numpy as np

from scm_client import layout as L
from scm_client.reader import StreamReader


def _block_bytes(recs):
    return np.ascontiguousarray(recs, dtype=L.BLOCK_RECORD).tobytes()


class StreamRecorder:
    """Record one stream from `first_index` (inclusive) to `stop_index` (exclusive; None: until stop())."""

    def __init__(self, stream, base, first_index, stop_index=None, queue_seconds=60.0, info=None,
                 max_poll_frames=None):
        self.s = stream
        self.base = Path(base)
        self.first_index = int(first_index)
        self.stop_index = None if stop_index is None else int(stop_index)
        self.info = dict(info or {})
        self.frame_bytes = stream.channels * 4
        self.queue_limit = int(queue_seconds * stream.rate) * self.frame_bytes
        self.reader = StreamReader(stream, max_poll_frames or stream.rate)
        self.reader.start_at(self.first_index)
        self.next_index = self.first_index  # the next frame the file expects
        self.missed = []  # [first index, frames] filled with zeros
        self.events = []
        self.block_seq = None  # the next block record to copy
        self.blocks_lost = 0
        self.q = queue.Queue()
        self.queued_bytes = 0
        self.written_frames = 0
        self.lock = threading.Lock()
        self.ended = None  # how the recording ended, once it has
        self.error = None
        self.writer = None
        self.started_utc = None

    def path(self, ext):
        """The file of this recording with extension `ext` (the base name may itself contain dots)."""
        return self.base.with_name(self.base.name + ext)

    # ---- the copy step (called by the recording process's copy thread) ------------------------------------------

    def start(self):
        self.base.parent.mkdir(parents=True, exist_ok=True)
        self.started_utc = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        self.block_seq = self._first_block_seq()
        self._write_sidecar("recording")
        self.writer = threading.Thread(target=self._write_loop, daemon=True)
        self.writer.start()

    def _first_block_seq(self):
        """The sequence number of the newest block record that starts at or before the first index, as far back as
        the block ring still holds."""
        c = self.s.block_count()
        oldest = c + 1 - self.s.block_capacity if c + 1 > self.s.block_capacity else 0
        seq = c
        while seq > oldest:
            rec = self.s.blocks[(seq - 1) % self.s.block_capacity]
            seq -= 1
            if int(rec["first_index"]) <= self.first_index:
                break
        return seq

    def _copy_blocks(self):
        c = self.s.block_count()
        oldest = c + 1 - self.s.block_capacity if c + 1 > self.s.block_capacity else 0
        if self.block_seq < oldest:
            self.blocks_lost += oldest - self.block_seq
            self.block_seq = oldest
        if c <= self.block_seq:
            return
        idx = np.arange(self.block_seq, c, dtype=np.int64) % self.s.block_capacity
        recs = self.s.blocks[idx].copy()
        c2 = self.s.block_count()
        oldest2 = c2 + 1 - self.s.block_capacity if c2 + 1 > self.s.block_capacity else 0
        if self.block_seq < oldest2:  # overwritten during the copy: drop those
            drop = oldest2 - self.block_seq
            self.blocks_lost += drop
            recs = recs[drop:]
        self.block_seq = c
        # Keep the records whose frames overlap the span, and the records of no frames (a dropped repeat or stale
        # packet) inside it.
        fi = recs["first_index"].astype(np.int64)
        fr = recs["frames"].astype(np.int64)
        keep = np.where(fr > 0, fi + fr > self.first_index, fi >= self.first_index)
        if self.stop_index is not None:
            keep &= fi < self.stop_index
        recs = recs[keep]
        if len(recs):
            self._put(("blocks", _block_bytes(recs)))

    def _put(self, item):
        n = len(item[1])
        with self.lock:
            self.queued_bytes += n
        self.q.put(item)

    def poll(self):
        """Copy what is new; returns True while the recording goes on."""
        if self.ended:
            return False
        with self.lock:
            full = self.queued_bytes > self.queue_limit
        if full:
            return True  # the writer is behind: copy nothing now, the ring holds the frames meanwhile
        while True:
            r = self.reader.poll()
            if r.first_index > self.next_index:  # frames overwritten before they could be copied
                self._zeros(self.next_index, r.first_index - self.next_index)
            data = r.data
            first = r.first_index
            if len(data):
                if self.stop_index is not None and first + len(data) > self.stop_index:
                    data = data[:max(0, self.stop_index - first)]
                if len(data):
                    self._put(("frames", np.ascontiguousarray(data, dtype="<f4").tobytes()))
                    self.next_index = first + len(data)
            if len(r.data) < self.reader.max_frames:
                break
        self._copy_blocks()
        if self.stop_index is not None and self.next_index >= self.stop_index:
            self.finish("complete")
            return False
        return True

    def _zeros(self, first, frames):
        if self.stop_index is not None:
            frames = min(frames, self.stop_index - first)
        if frames <= 0:
            return
        self.missed.append([int(first), int(frames)])
        self._put(("frames", bytes(frames * self.frame_bytes)))
        self.next_index = first + frames

    def add_events(self, events):
        self.events.extend(events)

    def finish(self, how):
        """End the recording: the writer drains the queue, closes the files and completes the sidecar."""
        if self.ended:
            return
        self.ended = how
        self.q.put(("end", b""))

    # ---- the writer thread -----------------------------------------------------------------------------------------

    def _write_loop(self):
        try:
            with open(self.path(".f32"), "wb") as fs, open(self.path(".blocks"), "wb") as fb:
                while True:
                    kind, data = self.q.get()
                    if kind == "end":
                        break
                    if kind == "frames":
                        fs.write(data)
                        self.written_frames += len(data) // self.frame_bytes
                    else:
                        fb.write(data)
                    with self.lock:
                        self.queued_bytes -= len(data)
            self._write_sidecar("ended")
        except Exception as e:  # a failing disk: the copy step sees it through status()
            self.error = f"{type(e).__name__}: {e}"
            self.ended = self.ended or "write error"
            try:
                self._write_sidecar("ended")
            except OSError:
                pass

    def wait(self, timeout=None):
        if self.writer is not None:
            self.writer.join(timeout)

    # ---- sidecar and status ------------------------------------------------------------------------------------------

    def _write_sidecar(self, phase):
        side = {
            "phase": phase,
            "started_utc": self.started_utc,
            "stream": self.info,
            "sample_rate": self.s.rate,
            "channels": self.s.channels,
            "sample_format": "float32 little-endian, interleaved, full scale = 1",
            "first_index": self.first_index,
            "stop_index": self.stop_index,
            "files": {"samples": self.path(".f32").name, "blocks": self.path(".blocks").name},
            "block_record": "32 bytes: first_index u64, device_position u64, qpc_100ns u64, frames u32, flags u32",
        }
        if phase == "ended":
            side.update(ended=self.ended, frames=self.written_frames, last_index=self.first_index + self.written_frames,
                        frames_missed=int(sum(f for _, f in self.missed)), missed=self.missed,
                        block_records_lost=self.blocks_lost, events=self.events, error=self.error)
        tmp = self.path(".json.tmp")
        tmp.write_text(json.dumps(side, indent=1), encoding="utf-8")
        tmp.replace(self.path(".json"))

    def status(self):
        with self.lock:
            q = self.queued_bytes
        return {"file": self.base.name, "frames": self.written_frames, "next_index": self.next_index,
                "frames_missed": int(sum(f for _, f in self.missed)), "queue_seconds": q / self.frame_bytes / self.s.rate,
                "ended": self.ended, "error": self.error}
