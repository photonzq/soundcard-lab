"""The data folder (notes/framework/interfaces.md, Section 8.2): what the Files page lists, downloads and deletes; the
measurement results as traces; snapshots of them, kept in a history and written as CSV with JSON settings and as HDF5.

The data folder is the recorder's folder (scm_client.recordings). Recordings lie at its top level as the recorder
writes them (NAME_input.f32, .blocks, .json, the WAV export, NAME.log, NAME.status.json); snapshots lie in
`snapshots/NAME/`. Nothing outside the data folder is listed, read or deleted: every name the page sends is checked
against these patterns and resolved inside the folder.

A trace is a dictionary: `kind` (`time`, `frequency` or `table`), `title`, `unit`; for time and frequency traces `x0`
and `dx` (s or Hz), `columns` (the names of the rows of `values`) and `values` (rows x points, float); for a table
`columns` and `rows` (lists of values); and `info` (a dictionary of what the trace was made with). A time trace
whose points are not evenly spaced (a history with gaps) carries its axis as `x` instead of `x0` and `dx`."""
import io
import json
import queue
import re
import shutil
import threading
import time
import zipfile
from collections import deque
from pathlib import Path

import numpy as np

try:
    import h5py
except ImportError:  # HDF5 is offered only where h5py is installed
    h5py = None

NAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,80}$")
STREAM_RE = re.compile(r"^(?P<name>[A-Za-z0-9._-]+)_(?P<stream>input|output)\.(?P<ext>f32|blocks|json|wav|h5)$")
SIDE_RE = re.compile(r"^(?P<name>[A-Za-z0-9._-]+)\.(?P<ext>log|status\.json|stop)$")
HISTORY = 20  # snapshots kept in memory
# The lock-in history kept for download: a length in seconds that the lock-in page sets (proposed by its owner; the
# user has not chosen them), and a cap in frames so that a high output rate cannot exhaust memory (4 000 000 frames of
# 16 float32 values and an index: 288 MB).
LOCKIN_HISTORY_S = 600.0
LOCKIN_HISTORY_RANGE_S = (10.0, 3600.0)
LOCKIN_HISTORY_MAX_FRAMES = 4_000_000
FORMATS = ("csv", "hdf5")


def inside(folder, rel):
    """The path of `rel` (a name or names joined by '/') inside `folder`, or None if it would lie outside it."""
    if not isinstance(rel, str) or not rel or "\\" in rel or ":" in rel:
        return None
    parts = rel.split("/")
    if any(not NAME_RE.match(p) or p in (".", "..") for p in parts):
        return None
    base = Path(folder).resolve()
    p = (base / Path(*parts)).resolve()
    return p if p.is_relative_to(base) and p != base else None


# ---- the folder's contents ------------------------------------------------------------------------------------------

def _read_json(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def listing(folder, running_names=()):
    """Recordings (grouped by name) and snapshots of the data folder, newest first."""
    folder = Path(folder)
    recs, snaps = {}, []
    if folder.is_dir():
        for p in folder.iterdir():
            if not p.is_file():
                continue
            m = STREAM_RE.match(p.name) or SIDE_RE.match(p.name)
            if not m:
                continue
            r = recs.setdefault(m["name"], {"name": m["name"], "files": [], "streams": {}, "mtime": 0.0})
            st = p.stat()
            r["files"].append({"file": p.name, "bytes": st.st_size})
            r["mtime"] = max(r["mtime"], st.st_mtime)
            if "stream" in m.groupdict() and m["ext"] == "json":
                side = _read_json(p) or {}
                rate = int(side.get("sample_rate") or 0)
                frames = side.get("frames")
                # The WAV export (recorder/export.py) writes its file as it goes: the samples after a header of at least
                # 58 bytes. A WAV newer than the sidecar and that long is complete; a shorter one is being written, and
                # its length against the samples' gives the fraction done. An older one belongs to an earlier recording
                # of the same name, and the WAV link exports again.
                samples = p.with_name((side.get("files") or {}).get("samples") or p.name)
                wav = samples.with_suffix(".wav")
                n_samples = samples.stat().st_size if samples.is_file() else 0
                wst = wav.stat() if wav.is_file() else None
                current = wst is not None and wst.st_mtime >= st.st_mtime
                h5 = samples.with_suffix(".h5")  # written under another name and renamed when complete
                r["streams"][m["stream"]] = {
                    "h5": h5.is_file() and h5.stat().st_mtime >= st.st_mtime,
                    "wav": current and wst.st_size >= n_samples + 58,
                    "wav_done": min(wst.st_size / n_samples, 1.0) if current and n_samples else None,
                    "stream": m["stream"], "sidecar": p.name, "phase": side.get("phase"),
                    "sample_rate": rate, "channels": side.get("channels"), "frames": frames,
                    "seconds": frames / rate if frames is not None and rate else None,
                    "frames_missed": side.get("frames_missed"), "ended": side.get("ended"),
                    "device": (side.get("stream") or {}).get("device", ""), "started_utc": side.get("started_utc", "")}
        snap_dir = folder / "snapshots"
        if snap_dir.is_dir():
            for d in snap_dir.iterdir():
                if not d.is_dir() or not NAME_RE.match(d.name):
                    continue
                files = [{"file": f.name, "bytes": f.stat().st_size} for f in sorted(d.iterdir()) if f.is_file()]
                meta = _read_json(d / "settings.json") or {}
                snaps.append({"name": d.name, "time_utc": meta.get("time_utc", ""), "files": files,
                              "traces": meta.get("traces", []), "mtime": d.stat().st_mtime})
    out_recs = []
    for r in recs.values():
        r["streams"] = [r["streams"][k] for k in ("input", "output") if k in r["streams"]]
        r["running"] = r["name"] in running_names
        r["bytes"] = sum(f["bytes"] for f in r["files"])
        r["files"].sort(key=lambda f: f["file"])
        out_recs.append(r)
    out_recs.sort(key=lambda r: r["mtime"], reverse=True)
    snaps.sort(key=lambda s: s["mtime"], reverse=True)
    return {"dir": str(folder), "recordings": out_recs, "snapshots": snaps, "hdf5": h5py is not None}


def recording_files(folder, name):
    """The files of recording `name` (raw samples, block logs, sidecars, exports, log and status)."""
    if not NAME_RE.match(name or ""):
        return []
    out = []
    for p in sorted(Path(folder).glob(f"{name}*")):
        m = STREAM_RE.match(p.name) or SIDE_RE.match(p.name)
        if m and m["name"] == name and p.is_file():
            out.append(p)
    return out


def delete_recording(folder, name, running_names=()):
    if name in running_names:
        raise ValueError(f"{name} is still recording; stop it first.")
    files = recording_files(folder, name)
    if not files:
        raise ValueError(f"No recording {name} in the data folder.")
    for p in files:
        p.unlink()
    return len(files)


def delete_snapshot(folder, name):
    d = inside(folder, f"snapshots/{name}")
    if d is None or not d.is_dir():
        raise ValueError(f"No snapshot {name} in the data folder.")
    shutil.rmtree(d)


# ---- a zip written while it is sent ----------------------------------------------------------------------------------

class _ChunkWriter(io.RawIOBase):
    """A file that the zip writer (in a thread) writes to and the sender (in the event loop) reads from, in chunks,
    with at most `depth` chunks waiting, so that a large recording is never held in memory or copied on disk."""

    def __init__(self, depth=8, chunk=1 << 20):
        self.q = queue.Queue(maxsize=depth)
        self.buf = bytearray()
        self.chunk = chunk
        self.written = 0

    def writable(self):
        return True

    def write(self, b):
        self.buf += b
        self.written += len(b)
        while len(self.buf) >= self.chunk:
            self.q.put(bytes(self.buf[:self.chunk]))
            del self.buf[:self.chunk]
        return len(b)

    def tell(self):  # the zip writer asks for its position; the stream cannot seek
        return self.written

    def finish(self, error=None):
        if self.buf:
            self.q.put(bytes(self.buf))
            self.buf = bytearray()
        self.q.put(error if error is not None else None)


def zip_chunks(paths_and_names, loop):
    """Start writing a stored (uncompressed) zip of [(path, name in the zip)] in a thread; returns an async
    generator of its chunks. Sample data hardly compress, and storing keeps the download as fast as the disk."""
    w = _ChunkWriter()

    def run():
        try:
            with zipfile.ZipFile(w, "w", compression=zipfile.ZIP_STORED, allowZip64=True) as z:
                for path, arc in paths_and_names:
                    z.write(path, arc)
            w.finish()
        except Exception as e:  # the sender ends the download and reports it
            w.finish(e)

    threading.Thread(target=run, daemon=True).start()

    async def chunks():
        while True:
            item = await loop.run_in_executor(None, w.q.get)
            if item is None:
                return
            if isinstance(item, Exception):
                raise item
            yield item

    return chunks()


# ---- traces as files --------------------------------------------------------------------------------------------------

def _num(v):
    if v is None:
        return ""
    f = float(v)
    return repr(f) if np.isfinite(f) else ""


def _field(v):
    """A text field of a CSV line, quoted as the csv module does (QUOTE_MINIMAL): only when it holds a comma, a
    double quote, CR or LF, its double quotes doubled."""
    s = str(v)
    return '"' + s.replace('"', '""') + '"' if any(c in s for c in ',"\r\n') else s


def trace_csv(t):
    """A trace as CSV text: comment lines starting with '#' (title, unit, info as JSON), one header line, then one
    line per point (time or frequency, then one column per row of values) or per table row. Text fields are quoted
    when they hold a comma (a meters quantity does), so that every line has the header's width."""
    out = io.StringIO()
    out.write(f"# {t['title']}\n")
    out.write(f"# unit: {t.get('unit', '')}\n")
    out.write("# info: " + json.dumps(t.get("info", {}), allow_nan=False, default=str) + "\n")
    if t["kind"] == "table":
        out.write(",".join(_field(c) for c in t["columns"]) + "\n")
        for row in t["rows"]:
            out.write(",".join(_num(v) if isinstance(v, (int, float)) or v is None else _field(v) for v in row) + "\n")
        return out.getvalue()
    xname = "time_s" if t["kind"] == "time" else "frequency_hz"
    out.write(",".join([xname] + [_field(c) for c in t["columns"]]) + "\n")
    v = np.asarray(t["values"], dtype=np.float64)
    x = np.asarray(t["x"], dtype=np.float64) if "x" in t else t["x0"] + np.arange(v.shape[1]) * t["dx"]
    for i in range(v.shape[1]):
        out.write(",".join([repr(float(x[i]))] + [_num(v[c, i]) for c in range(v.shape[0])]) + "\n")
    return out.getvalue()


def write_hdf5(path, snap):
    """One HDF5 file: the settings and the time as attributes of the root, one group per trace with `x` and `values`
    (rows x points, the rows named by the attribute `columns`), or `rows` as text for a table."""
    with h5py.File(path, "w") as f:
        f.attrs["name"] = snap["name"]
        f.attrs["time_utc"] = snap["time_utc"]
        f.attrs["settings_json"] = json.dumps(snap["settings"], default=str)
        for key, t in snap["traces"].items():
            g = f.create_group(key)
            g.attrs["title"] = t["title"]
            g.attrs["unit"] = t.get("unit", "")
            g.attrs["info_json"] = json.dumps(t.get("info", {}), default=str)
            g.attrs["columns"] = json.dumps(list(t["columns"]))
            if t["kind"] == "table":
                g.create_dataset("rows", data=json.dumps(t["rows"], default=str))
                continue
            v = np.asarray(t["values"])
            g.create_dataset("values", data=v, compression="gzip", compression_opts=4)
            x = np.asarray(t["x"], dtype=np.float64) if "x" in t else t["x0"] + np.arange(v.shape[1]) * t["dx"]
            g.create_dataset("x", data=x, compression="gzip", compression_opts=4)
            g.attrs["x_unit"] = "s" if t["kind"] == "time" else "Hz"


def write_snapshot(folder, snap, formats=("csv", "hdf5")):
    """Write a snapshot into `snapshots/NAME/` of the data folder: settings.json and, as asked, one CSV per trace and
    snapshot.h5. Returns the folder written."""
    d = Path(folder) / "snapshots" / snap["name"]
    d.mkdir(parents=True, exist_ok=False)
    meta = {"name": snap["name"], "time_utc": snap["time_utc"], "traces": sorted(snap["traces"]),
            "formats": list(formats), "settings": snap["settings"]}
    (d / "settings.json").write_text(json.dumps(meta, indent=1, default=str), encoding="utf-8")
    if "csv" in formats:
        for key, t in snap["traces"].items():
            (d / f"{key}.csv").write_text(trace_csv(t), encoding="utf-8")
    if "hdf5" in formats and h5py is not None:
        write_hdf5(d / "snapshot.h5", snap)
    return d


# ---- a recording as HDF5 --------------------------------------------------------------------------------------------

# The recorder's block record (32 bytes; interfaces.md, Section 2), as the sidecar's `block_record` gives it.
BLOCK_DTYPE = np.dtype([("first_index", "<u8"), ("device_position", "<u8"), ("qpc_100ns", "<u8"), ("frames", "<u4"),
                        ("flags", "<u4")])


def export_hdf5(sidecar, out=None, chunk_frames=1 << 20):
    """A recording's stream as one HDF5 file beside its samples (NAME_STREAM.h5): the samples as the dataset `samples`
    (frames x channels, float32, full scale = 1, chunked; copied a megaframe at a time, so a long recording never sits
    in memory) with `sample_rate` and `first_index` as its attributes, the block records as `blocks`, the spans that
    were filled with zeros as `missed` (first index, frames), and the whole sidecar as the root's attribute
    `sidecar_json`. Written under a temporary name and renamed when complete. Returns (path, "h5", frames)."""
    side = json.loads(Path(sidecar).read_text(encoding="utf-8"))
    raw = Path(sidecar).with_name(side["files"]["samples"])
    blocks = Path(sidecar).with_name(side["files"]["blocks"])
    ch, rate = int(side["channels"]), float(side["sample_rate"])
    frames = raw.stat().st_size // (4 * ch)
    out = Path(out) if out else raw.with_suffix(".h5")
    tmp = out.with_name(out.name + ".tmp")
    with h5py.File(tmp, "w") as f:
        f.attrs["sidecar_json"] = json.dumps(side)
        d = f.create_dataset("samples", shape=(frames, ch), dtype="<f4",
                             chunks=(min(frames, 65536), ch) if frames else None)
        d.attrs["sample_rate"] = rate
        d.attrs["first_index"] = int(side.get("first_index", 0))
        d.attrs["unit"] = "full scale = 1"
        with open(raw, "rb") as src:
            k = 0
            while k < frames:
                n = min(chunk_frames, frames - k)
                d[k:k + n] = np.frombuffer(src.read(n * ch * 4), dtype="<f4").reshape(n, ch)
                k += n
        recs = np.fromfile(blocks, dtype=BLOCK_DTYPE) if blocks.is_file() else np.zeros(0, dtype=BLOCK_DTYPE)
        f.create_dataset("blocks", data=recs)
        f.create_dataset("missed", data=np.array(side.get("missed") or [], dtype=np.int64).reshape(-1, 2))
    tmp.replace(out)
    return out, "h5", frames


# ---- the newest frames of a stream ----------------------------------------------------------------------------------

class StreamHistory:
    """The newest frames of a stream with their indices, in a ring, for a download of what a strip chart shows. Its
    length is set in seconds; the ring holds round(seconds x rate) frames, at most `max_frames`, and is made when the
    stream's rate is known. Frames that the reader missed leave a gap in the indices, so the times of a download keep
    it. A new stream (another rate, or a first index below the last one kept) starts the history again; a new length
    keeps the newest frames that fit."""

    def __init__(self, seconds, channels, max_frames):
        self.seconds, self.channels, self.max_frames = float(seconds), int(channels), int(max_frames)
        self.capacity = 0
        self.values = np.zeros((0, self.channels), dtype=np.float32)
        self.index = np.zeros(0, dtype=np.int64)
        self.clear()

    def clear(self):
        self.n, self.head, self.rate, self.end = 0, 0, None, None

    def frames_for(self, rate):
        return int(min(self.max_frames, max(1, round(self.seconds * rate))))

    def _resize(self, capacity):
        idx, v = self.frames()
        keep = min(len(idx), capacity)
        self.values = np.zeros((capacity, self.channels), dtype=np.float32)
        self.index = np.zeros(capacity, dtype=np.int64)
        self.values[:keep] = v[len(v) - keep:]
        self.index[:keep] = idx[len(idx) - keep:]
        self.capacity, self.n, self.head = capacity, keep, keep % capacity

    def set_seconds(self, seconds):
        """A new length; the newest frames that fit are kept."""
        self.seconds = float(seconds)
        if self.rate:
            self._resize(self.frames_for(self.rate))

    def add(self, first, rate, data):
        data = np.asarray(data, dtype=np.float32)
        first, m = int(first), len(data)
        if self.rate != rate or (self.end is not None and first < self.end):
            self.clear()
            self.rate = rate
            self._resize(self.frames_for(rate))
        self.end = first + m  # the index after the newest frame, kept or not
        if m > self.capacity:  # only the newest frames of a batch longer than the ring
            first, data, m = first + m - self.capacity, data[-self.capacity:], self.capacity
        pos = (self.head + np.arange(m)) % self.capacity
        self.values[pos] = data
        self.index[pos] = first + np.arange(m, dtype=np.int64)
        self.head = (self.head + m) % self.capacity
        self.n = min(self.capacity, self.n + m)

    def frames(self):
        """(indices, values frames x channels), the oldest first."""
        if self.n == 0:
            return self.index[:0], self.values[:0]
        order = (self.head - self.n + np.arange(self.n)) % self.capacity
        return self.index[order], self.values[order]


# ---- the history of snapshots -----------------------------------------------------------------------------------------

class History:
    """The newest snapshots in memory, as LabOne's history list: each can be saved to the data folder later or
    discarded. With `autosave`, a snapshot is saved as soon as it is taken."""

    def __init__(self):
        self.items = deque(maxlen=HISTORY)
        self.next_id = 1
        self.autosave = True
        self.formats = ["csv", "hdf5"] if h5py is not None else ["csv"]

    def add(self, settings, traces):
        t = time.time()
        name = time.strftime("snap-%Y%m%d-%H%M%S", time.localtime(t))
        taken = {s["snap"]["name"] for s in self.items}
        k, base = 2, name
        while name in taken:
            name, k = f"{base}-{k}", k + 1
        item = {"id": self.next_id, "saved": None, "snap": {
            "name": name, "time_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t)),
            "settings": settings, "traces": traces}}
        self.next_id += 1
        self.items.append(item)
        return item

    def find(self, ident):
        return next((s for s in self.items if s["id"] == int(ident)), None)

    def save(self, folder, item):
        if item["saved"]:
            return item["saved"]
        name, k = item["snap"]["name"], 2
        while (Path(folder) / "snapshots" / item["snap"]["name"]).exists():
            item["snap"]["name"], k = f"{name}-{k}", k + 1
        d = write_snapshot(folder, item["snap"], self.formats)
        item["saved"] = str(d)
        return item["saved"]

    def discard(self, ident):
        item = self.find(ident)
        if item is not None:
            self.items.remove(item)
        return item is not None

    def state(self):
        out = []
        for s in reversed(self.items):
            sn = s["snap"]
            out.append({"id": s["id"], "name": sn["name"], "time_utc": sn["time_utc"], "saved": s["saved"],
                        "traces": [{"key": k, "title": t["title"],
                                    "points": (np.asarray(t["values"]).shape[1] if t["kind"] != "table"
                                               else len(t["rows"]))}
                                   for k, t in sorted(sn["traces"].items())]})
        return {"items": out, "autosave": self.autosave, "formats": list(self.formats), "hdf5": h5py is not None}
