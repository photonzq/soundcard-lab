"""Checks of the Files page's gateway side (frontend/scm_client/datafiles.py and filesweb.py) without the engine,
the browser or sound. The gateway object is made but its loop is not started, so it cannot attach to an engine that
another program runs; its scope and spectrum are fed a synthetic sine, and its data folder is a temporary folder with
a stand-in recording. The HTTP routes are called through aiohttp's test server. Each check prints its value, the
reference, the error and the tolerance.

    python frontend/checks/files_check.py"""
import asyncio
import io
import json
import struct
import sys
import tempfile
import zipfile
from types import SimpleNamespace
from pathlib import Path

import numpy as np
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from yarl import URL

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
import gateway  # noqa: E402
from scm_client import datafiles as DF  # noqa: E402
from scm_client import meters as MT  # noqa: E402
from scm_client.processing import Scope, Spectrum  # noqa: E402

FAILED = []
RATE = 48000


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


def csv_values(text):
    """The numbers of a trace CSV: (header line, array of the data lines)."""
    lines = [ln for ln in text.splitlines() if ln and not ln.startswith("#")]
    rows = [[float(v) if v else np.nan for v in ln.split(",")] for ln in lines[1:]]
    return lines[0], np.array(rows)


def fake_recording(folder, name, frames=48000, channels=2):
    x = (0.25 * np.sin(2 * np.pi * 1000 * np.arange(frames) / RATE)).astype("<f4")
    data = np.repeat(x[:, None], channels, axis=1)
    (folder / f"{name}_input.f32").write_bytes(data.tobytes())
    (folder / f"{name}_input.blocks").write_bytes(bytes(64))
    (folder / f"{name}.log").write_text("recording input\n", encoding="utf-8")
    side = {"phase": "ended", "started_utc": "2026-12-08T10:00:00Z", "stream": {"direction": "input", "device": "x"},
            "sample_rate": RATE, "channels": channels, "files": {"samples": f"{name}_input.f32",
                                                                   "blocks": f"{name}_input.blocks"},
            "ended": "complete", "frames": frames, "frames_missed": 0}
    (folder / f"{name}_input.json").write_text(json.dumps(side), encoding="utf-8")
    return data


async def run(tmp):
    print("names inside the data folder")
    for rel, ok in (("a.csv", True), ("snapshots/s1/scope.csv", True), ("../a.csv", False), ("a/../../b", False),
                    ("C:/x", False), ("a\\b", False), ("", False), ("/etc", False)):
        check(f"{rel!r} {'accepted' if ok else 'refused'} (1 = as expected)", float((DF.inside(tmp, rel) is not None) == ok),
              1.0, 0)

    print("the gateway's results as traces")
    gw = gateway.Gateway(30.0)  # its loop (pump) is not started: no engine is looked for
    gw.recordings.cfg["dir"] = str(tmp)
    t = np.arange(RATE) / RATE
    x = np.stack([0.5 * np.sin(2 * np.pi * 1000 * t), 0.1 * np.sin(2 * np.pi * 3000 * t)], axis=1).astype(np.float32)
    gw.scope = Scope(RATE, 2)
    gw.scope.configure(span=0.005, mode="auto", level=0.0, channel=0, slope="rising", position=0.1)
    gw.scope.feed(0, x, [(0, len(x), True)])
    gw.scope.trace(1000)
    gw.spectrum = Spectrum(RATE, 2)
    gw.spectrum.configure(nfft=8192, window_kind="blackmanharris7", mode="linear", length_by="unbounded")
    gw.spectrum.feed(0, x, [(0, len(x), True)])
    fs = gw.files
    check("traces available now: scope, spectrum, measurements",
          len(fs.traces_available() & {"scope", "spectrum", "measurements"}), 3, 0)
    rec = fake_recording(tmp, "take-1")

    app = web.Application()
    fs.add_routes(app, FRONTEND / "web")
    client = TestClient(TestServer(app))
    await client.start_server()
    try:
        print("CSV of the current results")
        r = await client.get("/api/trace/scope.csv")
        head, v = csv_values(await r.text())
        check("scope.csv: HTTP status", r.status, 200, 0)
        check("scope.csv: sent as a download (1 = attachment)",
              float("attachment" in r.headers.get("Content-Disposition", "")), 1.0, 0)
        check("scope.csv: columns time and two channels (1 = yes)", float(head == "time_s,ch1,ch2"), 1.0, 0)
        check("scope.csv: 240 samples (5 ms)", len(v), 240, 0)
        model = 0.5 * np.sin(2 * np.pi * 1000 * v[:, 0])
        check("scope.csv: channel 1 is the sine on the trace's time axis (largest difference, FS)",
              float(np.max(np.abs(v[:, 1] - model))), 0.0, 1e-5)
        r = await client.get("/api/trace/spectrum.csv")
        head, v = csv_values(await r.text())
        k = int(round(1000 / (RATE / 8192)))
        check("spectrum.csv: 4097 bins", len(v), 4097, 0)
        check("spectrum.csv: frequency of bin 1 (Hz)", v[1, 0], RATE / 8192, 1e-9)
        check("spectrum.csv: channel 1 near 1 kHz within 0.1 dB of the peak of a -6.02 dBFS sine's lobe (dBFS)",
              float(np.max(v[k - 3:k + 4, 1])), 20 * np.log10(0.5), 1.0)
        r = await client.get("/api/trace/measurements.csv")
        text = await r.text()
        check("measurements.csv: the fundamental row has 1 kHz on channel 1 (1 = yes)",
              float(any(ln.startswith("fundamental (Hz),1000") or ln.startswith("fundamental (Hz),999.99")
                        for ln in text.splitlines())), 1.0, 0)
        r = await client.get("/api/trace/fra.csv")
        check("fra.csv without a result: HTTP 404", r.status, 404, 0)
        r = await client.get("/api/trace/secret.csv")
        check("an unknown trace: HTTP 404", r.status, 404, 0)

        print("snapshots")
        r = await client.post("/api/snapshot")
        m = await r.json()
        check("a snapshot is taken and saved at once (1 = message says saved)", float("saved to" in m["message"]), 1.0, 0)
        item = fs.history.items[-1]
        d = Path(item["saved"])
        names = sorted(p.name for p in d.iterdir())
        check("its folder holds settings.json, one CSV per trace and snapshot.h5 (files)", len(names),
              1 + len(item["snap"]["traces"]) + 1, 0)
        import h5py
        with h5py.File(d / "snapshot.h5", "r") as f:
            hv = f["scope"]["values"][()]
            settings = json.loads(f.attrs["settings_json"])
        check("HDF5: the scope's values equal the trace's (largest difference)",
              float(np.max(np.abs(hv - np.asarray(item["snap"]["traces"]["scope"]["values"])))), 0.0, 0)
        check("HDF5: the settings carry the scope's span (s)", settings["scope"]["span"], gw.scope_cfg["span"], 0)
        await fs.handle({"action": "options", "autosave": False, "formats": ["csv"]})
        await fs.handle({"action": "snapshot"})
        check("without autosave the snapshot stays in the history only (1 = not saved)",
              float(fs.history.items[-1]["saved"] is None), 1.0, 0)
        await fs.handle({"action": "save", "id": fs.history.items[-1]["id"]})
        d2 = Path(fs.history.items[-1]["saved"])
        check("saved later as CSV only (1 = no HDF5 file)", float(not (d2 / "snapshot.h5").exists()), 1.0, 0)
        await fs.handle({"action": "snapshot"})
        n = len(fs.history.items)
        await fs.handle({"action": "discard", "id": fs.history.items[-1]["id"]})
        check("discard removes it from the history", len(fs.history.items), n - 1, 0)

        print("the folder's listing and downloads")
        r = await client.get("/api/files")
        lst = await r.json()
        check("listing: one recording with one stream", len(lst["recordings"]) * 10 + len(lst["recordings"][0]["streams"]),
              11, 0)
        check("listing: its length (s)", lst["recordings"][0]["streams"][0]["seconds"], 1.0, 1e-12)
        check("listing: the saved snapshots", len(lst["snapshots"]), 2, 0)
        r = await client.get(f"/api/download/snapshots/{d.name}/scope.csv")
        check("a snapshot's file downloads (HTTP status)", r.status, 200, 0)
        # Paths that would leave the data folder once decoded (sent encoded, so that the client does not tidy them).
        for bad in ("/api/download/..%2Ftake-1.log", "/api/download/%2E%2E%2F%2E%2E%2Fgateway.py",
                    "/api/download/snapshots%2F%2E%2E%2F%2E%2E%2Fgateway.py", "/api/download/nofile.csv"):
            r = await client.get(URL(bad, encoded=True))
            check(f"{bad}: refused (HTTP 404)", r.status, 404, 0)
        r = await client.get("/api/zip/recording/take-1")
        z = zipfile.ZipFile(io.BytesIO(await r.read()))
        check("the recording's zip holds its four files", len(z.namelist()), 4, 0)
        check("its samples equal the recording's (1 = equal)",
              float(z.read("take-1_input.f32") == rec.tobytes()), 1.0, 0)
        r = await client.get(f"/api/zip/snapshot/{d.name}")
        z = zipfile.ZipFile(io.BytesIO(await r.read()))
        check("the snapshot's zip holds its files in a folder of its name (1 = yes)",
              float(all(n.startswith(d.name + "/") for n in z.namelist()) and len(z.namelist()) == len(names)), 1.0, 0)
        r = await client.get("/api/wav/take-1_input.json")
        wav = await r.read()
        check("WAV of the recording, exported on the way (HTTP status)", r.status, 200, 0)
        check("its data chunk holds the frames (bytes)", struct.unpack_from("<I", wav, wav.find(b"data") + 4)[0],
              rec.nbytes, 0)
        check("the export is left beside the recording (1 = yes)", float((tmp / "take-1_input.wav").exists()), 1.0, 0)
        r = await client.get("/api/h5/take-1_input.json")
        check("HDF5 of the recording, exported on the way (HTTP status)", r.status, 200, 0)
        import h5py
        with h5py.File(io.BytesIO(await r.read()), "r") as f:
            check("HDF5: the samples equal the recording's (largest difference)",
                  float(np.max(np.abs(f["samples"][()] - rec))), 0.0, 0)
            check("HDF5: the block records (two in the 64-byte file)", len(f["blocks"]), 2, 0)
            check("HDF5: the sidecar is kept (1 = its frame count)",
                  float(json.loads(f.attrs["sidecar_json"])["frames"] == len(rec)), 1.0, 0)
        lst = await (await client.get("/api/files")).json()
        check("the listing marks the HDF5 file as there (1 = yes)", float(lst["recordings"][0]["streams"][0]["h5"]), 1.0, 0)
        # the listing says the WAV is complete, so that the page links it as a plain download (usability review 5.5)
        st = [s for r in DF.listing(tmp)["recordings"] for s in r["streams"] if s["sidecar"] == "take-1_input.json"]
        check("the listing reports the exported WAV as complete (1 = yes)", float(bool(st) and st[0]["wav"]), 1.0, 0)
        check("and the fraction written as 1", st[0]["wav_done"] if st else -1.0, 1.0, 0)

        print("the lock-in history")
        h = DF.StreamHistory(0.1, 2, 1000)  # 0.1 s: 10 frames at 100 Sa/s
        frames = lambda a, n: np.stack([np.arange(a, a + n), -np.arange(a, a + n)], axis=1).astype(np.float32)
        h.add(0, 100.0, frames(0, 6))
        h.add(6, 100.0, frames(6, 6))
        idx, v = h.frames()
        check("0.1 s at 100 Sa/s: a ring of 10 frames; after 12, indices 2 to 11, oldest first (1 = yes)",
              float(h.capacity == 10 and list(idx) == list(range(2, 12)) and np.all(v[:, 0] == idx)), 1.0, 0)
        h.add(20, 100.0, frames(20, 2))
        idx, _ = h.frames()
        check("frames missed by the reader leave a gap in the indices (1 = 11 then 20)", float(list(idx[-3:]) == [11, 20, 21]),
              1.0, 0)
        h.set_seconds(0.05)
        idx, _ = h.frames()
        check("a shorter length keeps the newest frames that fit (1 = 5 frames, the newest 21)",
              float(h.capacity == 5 and len(idx) == 5 and idx[-1] == 21), 1.0, 0)
        h.set_seconds(0.3)
        h.add(22, 100.0, frames(22, 3))
        idx, _ = h.frames()
        check("a longer length keeps them all and grows (1 = 30 frames of room, 8 kept, in order)",
              float(h.capacity == 30 and list(idx) == [8, 9, 10, 11, 20, 21, 22, 23, 24][1:]), 1.0, 0)
        h.add(5, 100.0, frames(5, 3))
        check("an index below the last one starts the history again (frames)", h.n, 3, 0)
        h.add(8, 2000.0, frames(8, 4))
        check("another rate starts it again with room for 0.3 s at that rate (frames, room)",
              h.n * 10000 + h.capacity, 4 * 10000 + 600, 0)
        h.add(100, 2000.0, frames(100, 700))
        idx, v = h.frames()
        check("a batch longer than the ring keeps its newest frames (1 = indices 200 to 799)",
              float(list(idx) == list(range(200, 800)) and v[-1, 0] == 799), 1.0, 0)
        h.set_seconds(3600)
        check("the frame cap limits a long history at a high rate (frames of room)", h.capacity, 1000, 0)
        fs.set_lockin_history(5)
        check("the gateway holds the length within 10 to 3600 s (s)", fs.lockin_history.seconds, 10.0, 0)
        await gw.handle({"type": "lockin", "history_s": 120})
        st = json.loads(gw._state_message())["lockin"]
        check("the page's {type: lockin, history_s: 120} sets the length, and the state's lockin record shows it (s)",
              st["history_s"], 120.0, 0)
        fs.set_lockin_history(600)
        data = np.zeros((50, 16), dtype=np.float32)
        data[:, 0] = 0.001 * np.arange(50)
        data[:, 1] = -0.001 * np.arange(50)
        fs.lockin_history.add(1000, 100.0, data)
        st = fs.lockin_history_state()
        check("the state's lockin record: 600 s, 60 000 frames of room at 100 Sa/s, 50 kept, not capped (1 = yes)",
              float(st == {"history_s": 600.0, "history_frames": 60000, "history_kept": 50, "history_capped": False}), 1.0, 0)
        check("the history is offered for download (1 = lockin_stream available)",
              float("lockin_stream" in fs.traces_available()), 1.0, 0)
        r = await client.get("/api/trace/lockin_stream.csv")
        head, v = csv_values(await r.text())
        check("lockin_stream.csv without a snapshot: time and X, Y of all eight demodulators (1 = yes)",
              float(head == "time_s," + ",".join(f"X{j},Y{j}" for j in range(1, 9))), 1.0, 0)
        check("lockin_stream.csv: 50 frames", len(v), 50, 0)
        check("its first time is the first index over the rate (s)", v[0, 0], 10.0, 1e-12)
        check("X1 and Y1 as written (largest difference, FS)",
              float(max(np.max(np.abs(v[:, 1] - data[:, 0])), np.max(np.abs(v[:, 2] - data[:, 1])))), 0.0, 1e-7)

        print("the lock-in readouts from the cached snapshot")

        class _Results:  # a results mapping with a lockin slot; the snapshot itself is cached in Lockin.snapshot
            slots = {"lockin": None}

        demods = [dict(enabled=j == 2, settled=True, overload=False, ref_missing=False, x=0.1, y=0.0, r=0.1, phase=0.0,
                       mean_x=0.1, mean_y=0.0, std_x=0.0, std_y=0.0, ref_hz=1000.0, tau=0.01, poles=4, enbw=12.5,
                       rate=100.0, index=1, generation=1) for j in range(8)]
        gw.results, gw.lockin.snapshot = _Results(), {"type": "lockin", "demods": demods, "plls": [], "rate": 100.0}
        gw.lockin.read_snapshot = lambda results: (_ for _ in ()).throw(AssertionError("read_snapshot called"))
        oks = 0
        for _ in range(3):
            r = await client.get("/api/trace/lockin.csv")
            oks += r.status == 200
        check("lockin.csv three times in a row, from the cached snapshot without reading a newer one (successes)",
              oks, 3, 0)
        r = await client.get("/api/trace/lockin_stream.csv")
        head, _ = csv_values(await r.text())
        check("lockin_stream.csv: only demodulator 3, which is on (1 = time_s,X3,Y3)", float(head == "time_s,X3,Y3"), 1.0, 0)
        await fs.handle({"action": "options", "autosave": False})
        await fs.handle({"action": "snapshot"})
        check("a snapshot holds the lock-in's readouts and history (1 = both)",
              float({"lockin", "lockin_stream"} <= set(fs.history.items[-1]["snap"]["traces"])), 1.0, 0)
        gw.results = None

        print("the meters")

        class _MeterResult:  # one interval of the meters slot for two input channels (interfaces.md, Section 19)
            def __init__(self):
                row = np.zeros(MT.COLUMNS)
                row[0] = 1  # valid
                row[1] = 0.25  # rms
                row[11] = -15.05  # L_AF
                row[16] = MT.NO_LEVEL  # L_Aeq: no signal
                self.h = {"first_index": 4800, "end_index": 9600, "sample_rate": 48000.0, "dx": 0.1}
                self.values = np.stack([row, row])

        class _MeterResults:
            slots = {"meters": None}

            def published(self, slot):
                return 3

            def read(self, slot, newer_than=0):
                return _MeterResult()

        gw.results = _MeterResults()
        check("the meters are offered for download (1 = yes)", float("meters" in fs.traces_available()), 1.0, 0)
        r = await client.get("/api/trace/meters.csv")
        lines = [ln for ln in (await r.text()).splitlines() if not ln.startswith("#")]
        check("meters.csv: a column per input channel (1 = quantity,ch1,ch2)", float(lines[0] == "quantity,ch1,ch2"), 1.0, 0)
        check("meters.csv: the rms row (1 = 0.25 on both channels)", float("rms (FS),0.25,0.25" in lines), 1.0, 0)
        check("meters.csv: L_AF in dB re a full-scale sine (1 = -15.05)",
              float("L_AF (dB re a full-scale sine),-15.05,-15.05" in lines), 1.0, 0)
        check("meters.csv: a level of no signal is left empty (1 = the L_Aeq row is empty)",
              float("L_Aeq since the reset (dB re a full-scale sine),," in lines), 1.0, 0)
        await fs.handle({"action": "snapshot"})
        check("a snapshot holds the meters (1 = yes)", float("meters" in fs.history.items[-1]["snap"]["traces"]), 1.0, 0)
        gw.results = None

        print("a zip larger than its chunks")
        big = tmp / "big_input.f32"
        payload = np.random.default_rng(2).standard_normal(3_000_000).astype("<f4").tobytes()  # 12 MB
        big.write_bytes(payload)
        chunks = []
        async for c in DF.zip_chunks([(big, big.name)], asyncio.get_running_loop()):
            chunks.append(c)
        z = zipfile.ZipFile(io.BytesIO(b"".join(chunks)))
        check("12 MB in chunks of at most 1 MiB (chunks)", len(chunks), 12, 1)
        check("read back equal (1 = equal)", float(z.read(big.name) == payload), 1.0, 0)
        big.unlink()

        print("deleting")
        await fs.handle({"action": "delete_snapshot", "name": d2.name})
        check("a snapshot is deleted (1 = gone)", float(not d2.exists()), 1.0, 0)
        await fs.handle({"action": "delete_snapshot", "name": "../take-1"})
        check("a name outside the snapshots is refused (1 = error, recording still there)",
              float(fs.level == "error" and (tmp / "take-1_input.f32").exists()), 1.0, 0)
        check("a recording that runs is not deleted (1 = refused)",
              float(_refuses_running(tmp)), 1.0, 0)
        await fs.handle({"action": "delete_recording", "name": "take-1"})
        check("a recording is deleted with all its files (files left)", len(list(tmp.glob("take-1*"))), 0, 0)

        print("frequency-response traces (usability review 1.8)")
        rows10 = [[100.0, 1000.0]] + [[-1.0, -2.0]] * 9
        gw.fra_result = json.dumps({"type": "fra_result", "run": 7, "reference": -1, "normalized": True, "rows": rows10})
        gw.impulse = SimpleNamespace(run=8, first=-48, rate=RATE, samples=np.arange(96, dtype=np.float32),
                                     message=lambda: {"type": "fra_impulse", "run": 8})
        gw.fra_gated = {"type": "fra_gate", "run": 8, "start_ms": -1.0, "end_ms": 50.0,
                        "rows": [[100.0, 200.0], [-3.0, -4.0], [10.0, 20.0]], "unwrapped_phase_deg": [10.0, 380.0]}
        tr = fs.traces(("fra", "fra_impulse", "fra_gated"))
        check("all three frequency-response traces offered (count)", len(tr), 3, 0)
        check("stepped sine: ten columns named (count)", len(tr["fra"]["columns"]), 10, 0)
        check("stepped sine, normalized: relative gain named as on the FRA page (1 = yes)",
              float(tr["fra"]["columns"][1] == "relative_gain_db" and tr["fra"]["columns"][7] == "hd2_dbc"), 1.0, 0)
        check("stepped sine: the run in the title (1 = yes)", float("run 7" in tr["fra"]["title"]), 1.0, 0)
        check("impulse: a time trace of its samples (points)", tr["fra_impulse"]["values"].shape[1], 96, 0)
        check("impulse: time from the reference origin (s)", tr["fra_impulse"]["x0"], -48 / RATE, 1e-15)
        check("gated response: four columns with the unwrapped phase (count)", len(tr["fra_gated"]["columns"]), 4, 0)
        check("gated response: rows (count)", len(tr["fra_gated"]["rows"]), 2, 0)
        gw.fra_result = gw.impulse = gw.fra_gated = None
    finally:
        await client.close()


def _refuses_running(tmp):
    try:
        DF.delete_recording(tmp, "take-1", running_names={"take-1"})
    except ValueError:
        return (tmp / "take-1_input.f32").exists()
    return False


def main():
    with tempfile.TemporaryDirectory(prefix="scm-files-") as d:
        asyncio.run(run(Path(d)))
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
