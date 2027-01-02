"""Live check of the recorder and the Files page through a gateway (notes/framework/interfaces.md, Sections 8.2 and
15.5; framework_plan.md, Section 36.8, Table 76, "Recorder and Files page"). It starts the engine (both streams in
shared mode, so other programs keep their devices) and a gateway on its own port, and then does what the Record panel
and the Files page do:

- starts a recording of the input of a few seconds with the Record panel's `record` message, follows it in the
  state's `record` field (the running list, then the finished list) until it ends;
- lists it with GET /api/files (its name, files and streams), downloads each of its raw files with /api/download/...,
  its WAV with /api/wav/SIDECAR (the header's rate and channels against the sidecar, the samples against the raw
  file), its HDF5 file with /api/h5/SIDECAR (or records the 501 answer of a gateway built without HDF5), and the zip
  of all its files with /api/zip/recording/NAME (read back with zipfile, the member sizes against the listing);
- takes a snapshot with POST /api/snapshot, finds it in the listing, downloads each of its files with
  /api/download/snapshots/NAME/FILE and its zip with /api/zip/snapshot/NAME;
- downloads the trace CSVs /api/trace/KEY.csv for the keys the Files page offers (the `available` field of the state's
  `files` record), each answering with its comment lines, a header and rows, and the keys it does not offer answering
  404;
- deletes the recording and the snapshot with the Files page's Delete messages (their replies on the data folder's
  line, the state's `files.folder_message` and `folder_level`), removes whatever else of this run is left, and checks
  that the data folder holds the same files as before the run.

No tone is played: the recording holds whatever the microphone hears. The recording's name begins with
`files-live-check-`; a snapshot's name is chosen by the gateway (`snap-` and the time), so the check removes only the
snapshots that its own gateway's history lists as saved.

    python frontend/checks/files_live_check.py [--port 8782] [--seconds 3]

The gateway is the one gateway_cmd.py finds (SCM_GATEWAY_BIN, or the preset build)."""
import argparse
import asyncio
import csv
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import traceback
import zipfile
from pathlib import Path

import numpy as np
from aiohttp import ClientSession, WSMsgType

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from gateway_cmd import gateway_command, gateway_data_dir, gateway_name  # noqa: E402

try:
    import h5py
except ImportError:  # the HDF5 files are then only checked for their HTTP answer
    h5py = None

FAILED = []
# The keys the Files page names (frontend/web/files.js, TRACE_NAMES); it offers those of them that the state's
# `available` lists, and any other key listed there.
PAGE_TRACES = ("scope", "spectrum", "measurements", "out_scope", "out_spectrum", "fra", "fra_impulse", "fra_gated",
               "lockin", "lockin_stream", "meters")
RAW_KINDS = (".f32", ".blocks", ".json")  # the recorder's raw files of a stream (interfaces.md, Section 15.5)


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


def check_at_least(name, value, minimum):
    ok = value >= minimum
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, at least {minimum:.6g}")


def check_text(name, value, reference):
    """A check of a text or a list: equal or not, with no tolerance."""
    ok = value == reference
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value!r}, reference {reference!r}, "
          f"error {'none' if ok else 'differs'}, tolerance exact")


def check_yes(name, cond, detail=""):
    """A check of a condition, as 1 = yes against the reference 1."""
    check(name + (f" ({detail})" if detail else "") + " (1 = yes)", float(bool(cond)), 1.0, 0)


def engine_bin():
    return programs.engine_dir()


def tree(folder):
    """The data folder's contents as {path relative to it: size in bytes, or None for a folder}; None when the folder
    does not exist."""
    folder = Path(folder)
    if not folder.is_dir():
        return None
    out = {}
    for p in folder.rglob("*"):
        try:
            out[p.relative_to(folder).as_posix()] = None if p.is_dir() else p.stat().st_size
        except OSError:
            pass
    return out


def registry_names():
    """The names of the recordings that the recorder's status folder lists as running (interfaces.md, Section 15.5)."""
    reg = programs.recorder_registry()
    names = set()
    for p in reg.glob("*.json") if reg.is_dir() else []:
        try:
            names.add(json.loads(p.read_text(encoding="utf-8")).get("name", ""))
        except (OSError, ValueError):
            pass
    return names


def parse_csv(text):
    """A trace CSV of Section 8.2: (comment lines without their '#', header fields, rows of fields)."""
    lines = text.splitlines()
    comments = [ln[1:].strip() for ln in lines if ln.startswith("#")]
    rest = [ln for ln in lines if not ln.startswith("#") and ln.strip()]
    if not rest:
        return comments, [], []
    header = next(csv.reader([rest[0]]))
    rows = list(csv.reader(rest[1:]))
    return comments, header, rows


def parse_wav(data):
    """The header of a WAV or RF64 file: (kind, format tag, channels, rate, bits, data offset, data bytes)."""
    kind = data[:4].decode("ascii", "replace")
    if kind not in ("RIFF", "RF64") or data[8:12] != b"WAVE":
        raise ValueError(f"not a WAV file (starts with {data[:12]!r})")
    pos, fmt, ds64_data, off, size = 12, None, None, None, None
    while pos + 8 <= len(data):
        cid, n = data[pos:pos + 4], struct.unpack_from("<I", data, pos + 4)[0]
        body = pos + 8
        if cid == b"ds64":
            ds64_data = struct.unpack_from("<Q", data, body + 8)[0]
        elif cid == b"fmt ":
            tag, ch, rate, _, _, bits = struct.unpack_from("<HHIIHH", data, body)
            if tag == 0xFFFE and n >= 40:  # WAVE_FORMAT_EXTENSIBLE: the sub-format's first two bytes are the tag
                tag = struct.unpack_from("<H", data, body + 24)[0]
            fmt = (tag, ch, rate, bits)
        elif cid == b"data":
            off = body
            size = ds64_data if (kind == "RF64" and n == 0xFFFFFFFF and ds64_data is not None) else n
            break
        pos = body + n + (n & 1)
    if fmt is None or off is None:
        raise ValueError("no fmt or data chunk")
    return (kind,) + fmt + (off, size)


class Page:
    """The pages' side of the WebSocket: keeps the newest state and counts the scope and spectrum frames."""

    def __init__(self, ws):
        self.ws = ws
        self.state = None
        self.states = 0
        self.frames = {1: 0, 2: 0}
        self.points = {1: 0, 2: 0}  # the values per channel of the newest scope and spectrum frames
        self.messages = []  # every record message seen, in order (the Record panel shows each)
        self.running_seen = []  # every running record of the watched recording

    async def send(self, **m):
        await self.ws.send_str(json.dumps(m))

    async def pump(self, watch=lambda: None):
        async for msg in self.ws:
            if msg.type == WSMsgType.TEXT:
                m = json.loads(msg.data)
                if m.get("type") == "state":
                    self.state = m
                    self.states += 1
                    rec = m.get("record") or {}
                    if rec.get("message") and (not self.messages or self.messages[-1] != rec["message"]):
                        self.messages.append(rec["message"])
                    name = watch()
                    if name:
                        self.running_seen += [r for r in rec.get("running", []) if r.get("name") == name]
            elif msg.type == WSMsgType.BINARY:
                kind, _, pts = struct.unpack_from("<III", msg.data, 0)
                if kind in self.frames:
                    self.frames[kind] += 1
                    self.points[kind] = pts

    async def wait(self, cond, timeout, what):
        t0 = time.monotonic()
        while not cond():
            if time.monotonic() - t0 > timeout:
                raise TimeoutError(what)
            await asyncio.sleep(0.05)

    async def fresh_state(self, timeout=5):
        n = self.states
        await self.wait(lambda: self.states > n, timeout, "a new state message")
        return self.state


class Run:
    """What the run created, for the cleanup: the recording's name and the snapshots its gateway saved."""

    def __init__(self, name):
        self.name = name
        self.snapshots = set()
        self.folder = None
        self.recorder_pid = None


async def get(http, url):
    async with http.get(url) as r:
        return r.status, r.headers.get("Content-Type", ""), r.headers.get("Content-Disposition", ""), await r.read()


async def run(args, run_state):
    url = f"http://127.0.0.1:{args.port}"
    name = run_state.name
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                ws = await http.ws_connect(url + "/ws")
                break
            except OSError:
                if time.monotonic() - t0 > 15:
                    raise
                await asyncio.sleep(0.2)
        page = Page(ws)
        watching = {"name": None}
        task = asyncio.create_task(page.pump(lambda: watching["name"]))
        print(f"{gateway_name()} and the Files page")
        await page.wait(lambda: page.state is not None and page.state.get("input") is not None and
                        "record" in page.state and "files" in page.state, 15, "state with input, record and files")
        inp = page.state["input"]
        rec = page.state["record"]
        folder = Path(rec["settings"]["dir"])
        run_state.folder = folder
        rate, chans = int(inp["rate"]), int(inp["channels"])
        print(f"  input: {inp['device']}, {rate} Hz, {chans} channels; data folder {folder}")
        print(f"  record: hdf5 {rec.get('hdf5')}, default_dir {rec.get('default_dir')}; files: formats "
              f"{page.state['files'].get('formats')}, autosave {page.state['files'].get('autosave')}")
        check_text("record: the folder is the default data folder (Section 15.5)", str(folder), rec.get("default_dir"))

        # ---- a recording started as the Record panel starts one (record.js, Section 15.5) -------------------------
        print(f"recording {name}: {args.seconds:g} s of the input from the Record panel's message")
        watching["name"] = name
        await page.send(type="record", streams="input", seconds=args.seconds, pre=0, dir=str(folder), limit_gb=None,
                        export="none", action="start", name=name)
        try:
            await page.wait(lambda: any(r.get("alive") and r["streams"] and (r["streams"][0].get("frames") or 0) > 0
                                        for r in page.running_seen), 10, "the recording in the running list")
        except TimeoutError:
            pass
        alive = [r for r in page.running_seen if r.get("alive")]
        check_yes("running list: the recording is listed with a live recorder", alive)
        if alive:
            r0 = alive[-1]
            run_state.recorder_pid = int(r0["pid"])
            s0 = r0["streams"][0] if r0["streams"] else {}
            check_text("running list: the stream's file", s0.get("file"), f"{name}_input")
            check_text("running list: the stream has not ended", s0.get("ended"), None)
            check_at_least("running list: frames so far", max((r["streams"][0].get("frames") or 0)
                                                               for r in alive if r["streams"]), 1)
            check_at_least("running list: seconds so far (s)", max((r["streams"][0].get("seconds") or 0.0)
                                                                    for r in alive if r["streams"]), 1.0 / rate)
            check_text("running list: the folder", r0.get("dir"), str(folder))
        want_msg = f"Recording {name} (process {run_state.recorder_pid}) to {folder}."
        check_yes("record message: the recorder registered", any(m == want_msg for m in page.messages),
                  f"{want_msg!r} among {page.messages!r}")

        def finished_entry():
            return next((f for f in (page.state.get("record") or {}).get("finished", [])
                         if f.get("file") == f"{name}_input.json"), None)

        t_end = time.monotonic()
        try:
            await page.wait(lambda: finished_entry() is not None and not any(
                r.get("name") == name for r in page.state["record"].get("running", [])), args.seconds + 15,
                "the recording's end")
        except TimeoutError:
            pass
        print(f"  ended {time.monotonic() - t_end:.1f} s after it was seen running")
        watching["name"] = None
        fin = finished_entry()
        check_yes("running list: the recording is gone at its end",
                  not any(r.get("name") == name for r in page.state["record"].get("running", [])))
        check_yes("finished list: the recording is listed", fin is not None)
        frames_expected = int(round(args.seconds * rate))
        if fin:
            check_text("finished list: name", fin.get("name"), name)
            check_text("finished list: stream", fin.get("stream"), "input")
            check_text("finished list: ended", fin.get("ended"), "complete")
            check("finished list: sample rate (Hz)", fin.get("sample_rate") or 0, rate, 0)
            check("finished list: channels", fin.get("channels") or 0, chans, 0)
            check("finished list: frames (the length set times the rate)", fin.get("frames") or 0, frames_expected, 0)
            check("finished list: frames missed", fin.get("frames_missed") or 0, 0, 0)
        check_yes("recorder status folder: no status of the recording left", name not in registry_names())

        # ---- the listing and the raw files (Section 8.2) ------------------------------------------------------------
        print("the listing and the raw files")
        st, ctype, _, body = await get(http, url + "/api/files")
        check("GET /api/files (HTTP status)", st, 200, 0)
        listing = json.loads(body)
        check_text("listing: dir", listing.get("dir"), str(folder))
        recs = [r for r in listing.get("recordings", []) if r.get("name") == name]
        check("listing: the recording listed once (count)", len(recs), 1, 0)
        if not recs:
            raise RuntimeError("the recording is not in the listing; the rest cannot run")
        lr = recs[0]
        files = {f["file"]: f["bytes"] for f in lr.get("files", [])}
        print(f"  files: {sorted(files)}; keys of a recording: {sorted(lr)}")
        for ext in RAW_KINDS:
            check_yes(f"listing: {name}_input{ext} listed", f"{name}_input{ext}" in files)
        check_yes(f"listing: {name}.log listed", f"{name}.log" in files)
        check_text("listing: running", lr.get("running"), False)
        check("listing: bytes (sum of the files)", lr.get("bytes", -1), sum(files.values()), 0)
        streams = lr.get("streams", [])
        check("listing: streams (count)", len(streams), 1, 0)
        ls = streams[0] if streams else {}
        print(f"  keys of a stream: {sorted(ls)}")
        check_text("listing stream: stream", ls.get("stream"), "input")
        check_text("listing stream: sidecar", ls.get("sidecar"), f"{name}_input.json")
        check_text("listing stream: phase", ls.get("phase"), "ended")
        check_text("listing stream: ended", ls.get("ended"), "complete")
        check("listing stream: sample rate (Hz)", ls.get("sample_rate") or 0, rate, 0)
        check("listing stream: channels", ls.get("channels") or 0, chans, 0)
        check("listing stream: frames", ls.get("frames") or 0, frames_expected, 0)
        check("listing stream: seconds", ls.get("seconds") or 0.0, frames_expected / rate, 1e-9)
        check_text("listing stream: wav (no export yet)", ls.get("wav"), False)
        check_text("listing stream: wav_done (no export yet)", ls.get("wav_done"), None)
        check_text("listing stream: h5 (no export yet)", ls.get("h5"), False)
        check_text("listing stream: device", ls.get("device"), inp["device"])

        raw = {}
        for f, nbytes in sorted(files.items()):
            st, ctype, disp, body = await get(http, url + f"/api/download/{f}")
            raw[f] = body
            same = (folder / f).is_file() and (folder / f).read_bytes() == body
            check(f"download {f}: HTTP status", st, 200, 0)
            check(f"download {f}: bytes against the listing", len(body), nbytes, 0)
            check_yes(f"download {f}: the same bytes as the file and an attachment", same and "attachment" in disp)
        side = json.loads(raw.get(f"{name}_input.json", b"{}") or b"{}")
        f32 = raw.get(f"{name}_input.f32", b"")
        check("raw samples: bytes = frames x channels x 4", len(f32), frames_expected * chans * 4, 0)
        check("block records: bytes a multiple of 32 (remainder)", len(raw.get(f"{name}_input.blocks", b"")) % 32, 0, 0)
        check("sidecar: stop_index - first_index = frames", (side.get("stop_index") or 0) - (side.get("first_index") or 0),
              side.get("frames") or -1, 0)
        check_text("sidecar: files.samples", (side.get("files") or {}).get("samples"), f"{name}_input.f32")
        samples = np.frombuffer(f32, dtype="<f4").reshape(-1, chans) if len(f32) % (4 * chans) == 0 else None
        if samples is not None and samples.size:
            print(f"  recorded rms per channel: {[f'{20 * np.log10(max(float(np.sqrt(np.mean(c.astype(np.float64) ** 2))), 1e-12)):.1f} dBFS' for c in samples.T]}")
        st, _, _, _ = await get(http, url + f"/api/download/{name}-not-there_input.f32")
        check("download of a file that is not there (HTTP status)", st, 404, 0)
        st, _, _, _ = await get(http, url + f"/api/zip/recording/{name}-not-there")
        check("zip of a recording that is not there (HTTP status)", st, 404, 0)

        # ---- the WAV export (Section 15.5) ------------------------------------------------------------------------
        print("the WAV export")
        st, ctype, disp, body = await get(http, url + f"/api/wav/{name}_input.json")
        check("GET /api/wav (HTTP status)", st, 200, 0)
        print(f"  content type {ctype!r}, {len(body)} bytes, {disp!r}")
        try:
            kind, tag, wch, wrate, bits, off, size = parse_wav(body)
            print(f"  {kind}, format tag {tag}, header {off} bytes")
            check("WAV: format tag (3 = IEEE float)", tag, 3, 0)
            check("WAV: bits per sample", bits, 32, 0)
            check("WAV: sample rate against the sidecar (Hz)", wrate, side.get("sample_rate") or 0, 0)
            check("WAV: channels against the sidecar", wch, side.get("channels") or 0, 0)
            check("WAV: frames against the sidecar's frames", size // (4 * max(wch, 1)), side.get("frames") or 0, 0)
            check_yes("WAV: the samples are the raw file's bytes", body[off:off + size] == f32)
            check("WAV: header length (bytes; 58 for the recorder's export)", off, 58, 0)
        except (ValueError, struct.error) as e:
            check_yes(f"WAV: a valid header ({e})", False)
        if (folder / f"{name}_input.wav").is_file():
            check("WAV: the file in the data folder has the bytes sent", (folder / f"{name}_input.wav").stat().st_size,
                  len(body), 0)

        # ---- the HDF5 export --------------------------------------------------------------------------------------
        print("the HDF5 export")
        st, ctype, disp, body = await get(http, url + f"/api/h5/{name}_input.json")
        hdf5 = bool(listing.get("hdf5"))
        print(f"  listing's hdf5 {hdf5}; answer {st}, content type {ctype!r}, {len(body)} bytes")
        check("GET /api/h5 (HTTP status: 200 with HDF5, 501 without)", st, 200 if hdf5 else 501, 0)
        if st == 200 and h5py is not None:
            with h5py.File(io.BytesIO(body), "r") as h:
                d = h["samples"]
                check("HDF5: samples' frames", d.shape[0], side.get("frames") or 0, 0)
                check("HDF5: samples' channels", d.shape[1], chans, 0)
                check("HDF5: sample_rate attribute (Hz)", float(d.attrs["sample_rate"]), side.get("sample_rate") or 0, 0)
                check("HDF5: first_index attribute", int(d.attrs["first_index"]), side.get("first_index") or 0, 0)
                check_yes("HDF5: the samples are the raw file's", samples is not None and
                          np.array_equal(d[...], samples))
                check("HDF5: block records", h["blocks"].shape[0], len(raw.get(f"{name}_input.blocks", b"")) // 32, 0)
                hs = json.loads(h.attrs["sidecar_json"])
                check_text("HDF5: sidecar_json's phase", hs.get("phase"), "ended")
        elif st == 200:
            print("  h5py is not installed where the check runs; the file's content is not read")

        # ---- the listing after the exports, and the zip of the recording ------------------------------------------
        print("the listing after the exports, and the zip of the recording")
        st, _, _, body = await get(http, url + "/api/files")
        listing = json.loads(body)
        lr = next((r for r in listing.get("recordings", []) if r.get("name") == name), {"files": [], "streams": [{}]})
        files = {f["file"]: f["bytes"] for f in lr.get("files", [])}
        ls = (lr.get("streams") or [{}])[0]
        check_text("listing after the WAV: wav", ls.get("wav"), True)
        check("listing after the WAV: wav_done", ls.get("wav_done") if ls.get("wav_done") is not None else -1, 1.0, 0)
        check_yes(f"listing after the WAV: {name}_input.wav listed", f"{name}_input.wav" in files)
        if hdf5:
            check_text("listing after the HDF5: h5", ls.get("h5"), True)
            check_yes(f"listing after the HDF5: {name}_input.h5 listed", f"{name}_input.h5" in files)
        st, ctype, disp, body = await get(http, url + f"/api/zip/recording/{name}")
        check("GET /api/zip/recording (HTTP status)", st, 200, 0)
        print(f"  content type {ctype!r}, {len(body)} bytes, {disp!r}")
        try:
            with zipfile.ZipFile(io.BytesIO(body)) as z:
                check_text("zip of the recording: no damaged member", z.testzip(), None)
                members = {i.filename: i.file_size for i in z.infolist()}
                check_text("zip of the recording: members are the listed files", sorted(members), sorted(files))
                check("zip of the recording: members whose size differs from the listing (count)",
                      sum(members.get(f) != b for f, b in files.items()), 0, 0)
                check("zip of the recording: members stored without compression (count compressed)",
                      sum(i.compress_type != zipfile.ZIP_STORED for i in z.infolist()), 0, 0)
                check_yes("zip of the recording: the raw samples are the downloaded ones",
                          z.read(f"{name}_input.f32") == f32)
        except zipfile.BadZipFile as e:
            check_yes(f"zip of the recording: a valid zip ({e})", False)

        # ---- a snapshot (Section 8.2) -----------------------------------------------------------------------------
        print("a snapshot of the results")
        await page.send(type="scope", span=0.01, mode="free", pixels=1000)
        await page.send(type="spectrum", nfft=8192, window="hann", average="linear", length_by="unbounded")
        # Frames of the new settings (480 values in 10 ms at 48 kHz, 4097 bins), then a state sent after them: before
        # the new settings take effect, the spectrum of the old ones is offered and then withdrawn at the restart.
        # Those sizes are also the defaults, so the frames cannot tell the old settings from the new: a second first,
        # in which the restart (within two hops, under 0.2 s) is over (performance_review.md).
        await asyncio.sleep(1.0)
        try:
            await page.wait(lambda: page.points[1] == round(0.01 * rate) and page.points[2] == 8192 // 2 + 1, 15,
                            "scope and spectrum frames of the new settings")
            await page.fresh_state()
            await page.wait(lambda: {"scope", "spectrum"} <= set(page.state["files"].get("available", [])), 10,
                            "scope and spectrum results offered")
        except TimeoutError:
            pass
        available = list(page.state["files"].get("available", []))
        print(f"  available traces: {available}")
        check_yes("files state: scope and spectrum available", {"scope", "spectrum"} <= set(available))
        before = {s["name"] for s in listing.get("snapshots", [])}
        async with http.post(url + "/api/snapshot") as r:
            st, answer = r.status, await r.json(content_type=None)
        check("POST /api/snapshot (HTTP status)", st, 200, 0)
        print(f"  answer: {answer}")
        check_yes("snapshot answer: a message", isinstance(answer.get("message"), str) and answer["message"])
        check_text("snapshot answer: level", answer.get("level"), "ok")
        try:  # the first state that lists the snapshot named in the answer
            await page.wait(lambda: any(it.get("name") and it["name"] in (answer.get("message") or "")
                                        for it in page.state["files"].get("items", [])), 5, "the snapshot in the state")
        except TimeoutError:
            pass
        st = page.state
        items = st["files"].get("items", [])
        newest = items[0] if items else {}
        if newest and not newest.get("saved"):  # without autosave, Save writes it (Section 8.2)
            await page.send(type="files", action="save", id=newest["id"])
            await asyncio.sleep(0.5)
            st = await page.fresh_state()
            items = st["files"].get("items", [])
            newest = items[0] if items else {}
        run_state.snapshots |= {it["name"] for it in items if it.get("saved")}
        snap = newest.get("name", "")
        check_yes("files state: the snapshot is the newest in the history and saved", snap and newest.get("saved"),
                  snap)
        check_yes("snapshot answer: names the snapshot", snap and snap in (answer.get("message") or ""))
        st_, _, _, body = await get(http, url + "/api/files")
        listing = json.loads(body)
        new = {s["name"] for s in listing.get("snapshots", [])} - before
        check_text("listing: the new snapshots", sorted(new), [snap])
        ls = next((s for s in listing.get("snapshots", []) if s["name"] == snap), None)
        if ls is None:
            raise RuntimeError("the snapshot is not in the listing; the rest cannot run")
        print(f"  keys of a snapshot: {sorted(ls)}")
        sfiles = {f["file"]: f["bytes"] for f in ls.get("files", [])}
        traces = list(ls.get("traces", []))
        hist_traces = sorted(t["key"] for t in newest.get("traces", []))
        print(f"  {snap}: traces {traces}; files {sorted(sfiles)}")
        check_text("listing: the snapshot's traces against the history's", sorted(traces), hist_traces)
        check_yes("snapshot: holds the scope and the spectrum", {"scope", "spectrum"} <= set(traces))
        check_text("listing: the snapshot's time_utc against the history's", ls.get("time_utc"), newest.get("time_utc"))
        formats = st["files"].get("formats", [])
        # every saved snapshot holds its own preset.json (interfaces.md, Presets)
        want = {"settings.json", "preset.json"} | ({f"{k}.csv" for k in traces} if "csv" in formats else set()) | \
               ({"snapshot.h5"} if "hdf5" in formats and listing.get("hdf5") else set())
        check_text("listing: the snapshot's files (settings.json, preset.json, a CSV per trace, snapshot.h5 with HDF5)",
                   sorted(sfiles), sorted(want))
        sbytes = {}
        for f, nbytes in sorted(sfiles.items()):
            st_, ctype, disp, body = await get(http, url + f"/api/download/snapshots/{snap}/{f}")
            sbytes[f] = body
            same = (folder / "snapshots" / snap / f).read_bytes() == body if st_ == 200 else False
            check(f"download snapshots/{snap}/{f}: HTTP status", st_, 200, 0)
            check(f"download snapshots/{snap}/{f}: bytes against the listing", len(body), nbytes, 0)
            check_yes(f"download snapshots/{snap}/{f}: the same bytes as the file", same)
        meta = json.loads(sbytes.get("settings.json", b"{}") or b"{}")
        check_text("snapshot settings.json: name", meta.get("name"), snap)
        check_text("snapshot settings.json: traces", sorted(meta.get("traces", [])), sorted(traces))
        check_yes("snapshot settings.json: the settings hold the state's input",
                  ((meta.get("settings") or {}).get("input") or {}).get("rate") == rate)
        bad = []
        for k in traces:
            if f"{k}.csv" not in sbytes:
                continue
            com, head, rows = parse_csv(sbytes[f"{k}.csv"].decode("utf-8"))
            wrong = [r for r in rows if len(r) != len(head)]
            if len(com) < 3 or not head or not rows or wrong:
                bad.append(k)
                if wrong:
                    print(f"  {k}.csv: {len(wrong)} rows not {len(head)} fields wide, the first: {','.join(wrong[0])}")
        check_text("snapshot CSVs: comment lines, a header and rows of its width (traces that fail)", bad, [])
        if "snapshot.h5" in sbytes and h5py is not None:
            with h5py.File(io.BytesIO(sbytes["snapshot.h5"]), "r") as h:
                check_text("snapshot.h5: name attribute", str(h.attrs["name"]), snap)
                check_text("snapshot.h5: one group per trace", sorted(h.keys()), sorted(traces))
                check_yes("snapshot.h5: settings_json parses", isinstance(json.loads(h.attrs["settings_json"]), dict))
        st_, ctype, disp, body = await get(http, url + f"/api/zip/snapshot/{snap}")
        check("GET /api/zip/snapshot (HTTP status)", st_, 200, 0)
        print(f"  content type {ctype!r}, {len(body)} bytes, {disp!r}")
        try:
            with zipfile.ZipFile(io.BytesIO(body)) as z:
                check_text("zip of the snapshot: no damaged member", z.testzip(), None)
                members = {i.filename: i.file_size for i in z.infolist()}
                check_text("zip of the snapshot: members are SNAPSHOT/FILE of the listed files", sorted(members),
                           sorted(f"{snap}/{f}" for f in sfiles))
                check("zip of the snapshot: members whose size differs from the listing (count)",
                      sum(members.get(f"{snap}/{f}") != b for f, b in sfiles.items()), 0, 0)
        except zipfile.BadZipFile as e:
            check_yes(f"zip of the snapshot: a valid zip ({e})", False)
        st_, _, _, _ = await get(http, url + f"/api/zip/snapshot/{snap}-not-there")
        check("zip of a snapshot that is not there (HTTP status)", st_, 404, 0)

        # ---- the trace CSVs the Files page offers (files.js) ------------------------------------------------------
        print("the trace CSVs")
        st = await page.fresh_state()
        available = list(st["files"].get("available", []))
        print(f"  offered: {available}")
        for k in available:
            st_, ctype, disp, body = await get(http, url + f"/api/trace/{k}.csv")
            com, head, rows = parse_csv(body.decode("utf-8", "replace")) if st_ == 200 else ([], [], [])
            try:
                info_ok = isinstance(json.loads(next(c for c in com if c.startswith("info:"))[5:]), dict)
            except (StopIteration, ValueError):
                info_ok = False
            widths = {len(r) for r in rows}
            print(f"  {k}: {st_}, {ctype!r}, {len(com)} comment lines, header {head[:4]}{'...' if len(head) > 4 else ''}"
                  f", {len(rows)} rows")
            check(f"trace {k}.csv: HTTP status", st_, 200, 0)
            check_yes(f"trace {k}.csv: text/csv as an attachment", ctype.startswith("text/csv") and "attachment" in disp)
            check_yes(f"trace {k}.csv: title, unit and info lines (info as JSON)",
                      len(com) >= 3 and com[1].startswith("unit:") and info_ok)
            check_at_least(f"trace {k}.csv: header fields", len(head), 1)
            check_at_least(f"trace {k}.csv: rows", len(rows), 1)
            check_text(f"trace {k}.csv: every row as wide as the header (widths)", sorted(widths), [len(head)])
            wrong = [r for r in rows if len(r) != len(head)]
            if wrong:
                print(f"  {k}.csv: {len(wrong)} rows not {len(head)} fields wide, the first: {','.join(wrong[0])}")
        for k in [k for k in PAGE_TRACES if k not in available]:
            st_, _, _, _ = await get(http, url + f"/api/trace/{k}.csv")
            check(f"trace {k}.csv, not offered: HTTP status", st_, 404, 0)
        st_, _, _, _ = await get(http, url + "/api/trace/no_such_trace.csv")
        check("trace no_such_trace.csv: HTTP status", st_, 404, 0)

        # ---- Delete, as the Files page's Delete buttons send it ------------------------------------------------------
        print("delete the recording and the snapshot with the Files page's messages")
        for action, what in (("delete_snapshot", snap), ("delete_recording", name)):
            # the data folder's reply line, apart from the Snapshots panel's files.message (ui_audit.md, FIL-10):
            # "Deleted snapshot NAME." and "Deleted recording NAME (N files)."
            said = f"Deleted {action.split('_')[1]} {what}"

            def deleted():
                return (page.state["files"].get("folder_message") or "").startswith(said)

            await page.send(type="files", action=action, name=what)
            try:
                await page.wait(deleted, 10, f"{action} message")
            except TimeoutError:
                pass
            print(f"  {action}: {page.state['files'].get('folder_message')!r} "
                  f"({page.state['files'].get('folder_level')})")
            check_yes(f"{action}: the folder's reply says it was deleted, level ok",
                      deleted() and page.state["files"].get("folder_level") == "ok", f"begins {said!r}")
        await asyncio.sleep(0.5)
        st_, _, _, body = await get(http, url + "/api/files")
        listing = json.loads(body)
        check_yes("listing after Delete: neither the recording nor the snapshot",
                  not any(r["name"] == name for r in listing.get("recordings", [])) and
                  not any(s["name"] == snap for s in listing.get("snapshots", [])))
        task.cancel()
        await ws.close()


def cleanup(run_state, before, existed):
    """Remove whatever of this run is left in the data folder: files and folders that were not there before and that
    belong to the recording (its name) or to a snapshot that this run's gateway saved; then the snapshots folder and
    the data folder if this run made them and they are empty. Returns the paths removed."""
    folder = run_state.folder
    if folder is None or not folder.is_dir():
        return []
    now = tree(folder) or {}
    old = before or {}
    mine = []
    for rel in now:
        if rel in old:
            continue
        top = rel.split("/")
        if (len(top) == 1 and (rel.startswith(run_state.name + "_") or rel.startswith(run_state.name + "."))) or \
                (len(top) >= 2 and top[0] == "snapshots" and top[1] in run_state.snapshots):
            mine.append(rel)
    removed = []
    for rel in sorted(mine, key=lambda r: r.count("/"), reverse=True):
        p = folder / rel
        try:
            if p.is_dir():
                p.rmdir()
            else:
                p.unlink()
            removed.append(rel)
        except OSError as e:
            print(f"  could not remove {rel}: {e}")
    if "snapshots" not in old and (folder / "snapshots").is_dir() and not any((folder / "snapshots").iterdir()):
        (folder / "snapshots").rmdir()
        removed.append("snapshots")
    if not existed and not any(folder.iterdir()):
        folder.rmdir()
        removed.append(".")
    return removed


def stop_recorder(run_state):
    """A recording of this run that still runs (the check stopped early) is stopped with its stop file (Section 15.5)."""
    folder = run_state.folder
    if folder is None or run_state.name not in registry_names():
        return
    print(f"  the recording {run_state.name} still runs; asking it to stop with {run_state.name}.stop")
    (folder / f"{run_state.name}.stop").write_text("", encoding="utf-8")
    t0 = time.monotonic()
    while run_state.name in registry_names() and time.monotonic() - t0 < 10:
        time.sleep(0.2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8782)
    ap.add_argument("--seconds", type=float, default=3.0, help="the recording's length")
    args = ap.parse_args()
    bindir = engine_bin()
    logdir = Path(tempfile.mkdtemp(prefix="scm-files-"))
    print(f"engine {bindir / programs.ENGINE}; gateway {gateway_name()}; logs in {logdir}")
    run_state = Run(time.strftime("files-live-check-%Y%m%d-%H%M%S"))
    # The data folder as it was before the run: this check's own, which its gateway takes as its default (--data-dir,
    # gateway_cmd.gateway_data_dir; framework_plan.md, Section 185.18), never the user's.
    run_state.folder = gateway_data_dir()
    before = tree(run_state.folder)
    existed = before is not None
    default_folder = run_state.folder
    elog = open(logdir / "engine.txt", "w")
    glog = open(logdir / "gateway.txt", "w")
    eng = subprocess.Popen([str(bindir / programs.ENGINE), "--capture-shared", "--render-shared"], stdout=elog,
                           stderr=subprocess.STDOUT)
    gw = None
    try:
        t0 = time.monotonic()
        while True:  # the engine is up once its directory names it
            pid = None
            try:
                probe = Engine("files-probe").connect()
                pid = probe.pid
                probe.close()
            except EngineGone:
                pass
            if pid == eng.pid:
                break
            if eng.poll() is not None or time.monotonic() - t0 > 10:
                other = f" (the directory names another engine, process {pid})" if pid else ""
                raise RuntimeError(f"the engine did not start{other}; see {logdir / 'engine.txt'}")
            time.sleep(0.2)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog, stderr=subprocess.STDOUT)
        try:
            asyncio.run(run(args, run_state))
        except Exception as e:  # a failed check, and the cleanup below still runs
            FAILED.append(f"the run stopped: {e!r}")
            print(f"  FAIL the run stopped early: {e!r}")
            traceback.print_exc()
        if run_state.folder != default_folder:  # the gateway uses another folder: compare with that one
            print(f"  the gateway's folder {run_state.folder} is not the default {default_folder}")
    finally:
        stop_recorder(run_state)
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("files-stop").connect()
            r = e.command(L.CMD_SHUTDOWN)
            print(f"engine: {r['reply']}")
            e.close()
            eng.wait(10)
        except Exception as ex:
            print(f"engine did not stop by command ({ex}); terminating it")
            eng.terminate()
        elog.close()
        glog.close()
        print("the data folder after the run")
        if run_state.folder == default_folder:
            removed = cleanup(run_state, before, existed)
            # The data folder and its snapshots folder, made by the gateway when they did not exist, stay after
            # Delete by design; they are removed when empty but are not files the run left.
            left = [r for r in removed if r not in (".", "snapshots")]
            check("cleanup: files and folders of this run left after Delete, removed by the check (count)",
                  len(left), 0, 0)
            if removed:
                print(f"  removed: {removed}")
            after = tree(run_state.folder)
            added = sorted(set(after or {}) - set(before or {}))
            lost = sorted(set(before or {}) - set(after or {}))
            changed = sorted(k for k in set(after or {}) & set(before or {}) if after[k] != before[k])
            print(f"  before: {len(before or {})} entries; after: {len(after or {})}; added {added}, missing {lost}, "
                  f"changed {changed}")
            check("data folder as before the run: entries added, missing or changed (count)",
                  len(added) + len(lost) + len(changed), 0, 0)
            print(f"  this run's recording {run_state.name} and snapshots {sorted(run_state.snapshots)} are removed")
    if not FAILED:
        shutil.rmtree(logdir, ignore_errors=True)
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}; logs in {logdir}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
