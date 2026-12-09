"""The checks of the size estimate and limit, the export formats and the export when a recording ends:
recordings_check.py, files_check.py and record_page_check.js."""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1]) / "frontend" / "checks"


def edit(name, pairs):
    p = ROOT / name
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        assert s.count(old) == 1, (name, old[:70])
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(name, "edited")


edit("recordings_check.py", [
    ('''    sidecar(rec_dir, "old", "input", 480)
    check("a finished recording's name is refused too (1 = no process)", float(r.start("old") is None), 1.0, 0)
''', '''    sidecar(rec_dir, "old", "input", 480)
    check("a finished recording's name is refused too (1 = no process)", float(r.start("old") is None), 1.0, 0)

    print("size estimate and limit")
    r2 = RC.Recordings(registry=reg, streams=lambda: {"input": {"rate": 48000, "channels": 2}})
    r2.record_py = good
    r2.settings({"dir": str(rec_dir), "streams": "input"})
    e = r2.estimate()
    check("data rate of a stereo input at 48 kHz: 4-byte samples and 3200 B/s of block records (B/s)",
          e["bytes_per_s"], 4 * 2 * 48000 + 3200, 0)
    check("the free space of the folder's disk is read (1 = positive)", float(e["free_bytes"] > 0), 1.0, 0)
    check("how long it lasts is free space over the rate (s)", e["free_seconds"], e["free_bytes"] / 387200, 1e-6)
    check("until stopped and without a limit: no size (1 = None)", float(e["bytes"] is None), 1.0, 0)
    r2.settings({"limit_gb": 1})
    check("a 1 GB limit becomes the length 10^9 / 387200 (s)", r2.estimate()["seconds"], 1e9 / 387200, 1e-6)
    r2.settings({"seconds": 60})
    check("a set length shorter than the limit stays (s)", r2.estimate()["seconds"], 60.0, 0)
    check("its size is the length times the rate (B)", r2.estimate()["bytes"], 60 * 387200, 1e-6)
    r2.settings({"seconds": None})
    proc = r2.start("lim-1")
    await r2.watch_start(proc, str(rec_dir), "lim-1")
    log = (rec_dir / "lim-1.log").read_text(encoding="utf-8")
    check("the recorder gets the limit as its length (1 = --seconds 2582.64 in its log)", float("--seconds 2582.64" in log),
          1.0, 0)
    proc.wait(10)
    r2.settings({"streams": "input,output"})
    check("a stream that is not open: no rate (1 = None)", float(r2.estimate()["bytes_per_s"] is None), 1.0, 0)
    check("a size limit then refuses to start (1 = no process, error)",
          float(r2.start("lim-2") is None and r2.level == "error"), 1.0, 0)
    r2.settings({"streams": "input", "limit_gb": 1e9})  # 10^18 bytes: more than any disk
    check("a recording that would not fit is not started (1 = refused, the message gives the free space)",
          float(r2.start("big-1") is None and r2.level == "error" and "GB free" in r2.message), 1.0, 0)

    print("the export when a recording ends")
    r2.settings({"limit_gb": None, "export": "h5"})
    proc = r2.start("auto-1")
    await r2.watch_start(proc, str(rec_dir), "auto-1")
    check("the export chosen is kept for the recorder (1 = h5)", float(r2.state()["exports"].get(str(proc.pid)) == "h5"),
          1.0, 0)
    proc.wait(10)  # the stand-in has ended; its recording's files are written here as the recorder would leave them
    sidecar(rec_dir, "auto-1", "input", 4800)
    (rec_dir / "auto-1_input.blocks").write_bytes(bytes(32))
    await r2.export_ended()
    check("when the recorder has ended the gateway writes the HDF5 file (1 = auto-1_input.h5)",
          float((rec_dir / "auto-1_input.h5").exists()), 1.0, 0)
    check("and forgets the recorder (watched recorders)", len(r2.watch), 0, 0)
    import h5py
    with h5py.File(rec_dir / "auto-1_input.h5", "r") as f:
        check("HDF5: the samples' shape, frames x channels (1 = 4800 x 2)", float(f["samples"].shape == (4800, 2)), 1.0, 0)
        check("HDF5: one block record from the 32-byte file", len(f["blocks"]), 1, 0)
        check("HDF5: the sample rate (Hz)", float(f["samples"].attrs["sample_rate"]), 48000.0, 0)
'''),
])

edit("files_check.py", [
    ('''        check("the export is left beside the recording (1 = yes)", float((tmp / "take-1_input.wav").exists()), 1.0, 0)''',
     '''        check("the export is left beside the recording (1 = yes)", float((tmp / "take-1_input.wav").exists()), 1.0, 0)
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
        check("the listing marks the HDF5 file as there (1 = yes)", float(lst["recordings"][0]["streams"][0]["h5"]), 1.0, 0)'''),
])

edit("record_page_check.js", [
    ('''                querySelectorAll(sel) {''', '''                querySelector() { return null; },
                querySelectorAll(sel) {'''),
    ('''$("rec-length").value = "time";
$("rec-length").fire("change");''', '''check("no size limit: the GB field and its label hidden (1 = yes)",
      $("rec-limit-gb").hidden && labelOf("rec-limit-gb").hidden ? 1 : 0, 1, 0);
$("rec-limit").value = "size";
$("rec-limit").fire("change");
check("a size limit: the GB field shown, the message carries 1 GB (1 = yes)",
      !$("rec-limit-gb").hidden && last().limit_gb === 1 ? 1 : 0, 1, 0);
$("rec-export").value = "h5";
$("rec-export").fire("change");
check("the export format goes to the gateway, and the summary names it (1 = h5, 'then HDF5')",
      last().export === "h5" && $("rec-sum").textContent.includes("at most 1 GB, then HDF5") ? 1 : 0, 1, 0);
deliver(stateMsg({estimate: {bytes_per_s: 387200, streams: {}, free_bytes: 1.2e11, free_seconds: 1.2e11 / 387200,
                             seconds: 2582.64, bytes: 1e9, limit_seconds: 2582.64},
                  settings: Object.assign({}, settingsIn, {limit_gb: 1, export: "h5"})}));
check("the estimate line: size, length, rate, the export's share and the free space (1 = yes)",
      $("rec-est").textContent === "About 1.00 GB for 43 min 3 s (387 kB/s); the size limit stops it after 43 min 3 s; " +
      "the HDF5 file needs about the same again. 120.00 GB free on the folder's disk, room for about 86.1 h." ? 1 : 0, 1, 0);
deliver(stateMsg({estimate: {bytes_per_s: 387200, streams: {}, free_bytes: 1.5e9, free_seconds: 3874,
                             seconds: 2582.64, bytes: 1e9, limit_seconds: 2582.64},
                  settings: Object.assign({}, settingsIn, {limit_gb: 1, export: "h5"})}));
check("a recording that would not fit with its export: the line in the warning colour (1 = yes)",
      $("rec-est").className.includes("status-warning") ? 1 : 0, 1, 0);
deliver(stateMsg({estimate: {bytes_per_s: null, streams: {}, free_bytes: null, free_seconds: null, seconds: null,
                             bytes: null, limit_seconds: null}}));
check("no rate yet: the line says so (1 = yes)", $("rec-est").textContent.startsWith("Size: not known") ? 1 : 0, 1, 0);
$("rec-limit").value = "none";
$("rec-limit").fire("change");
$("rec-export").value = "none";
$("rec-export").fire("change");

$("rec-length").value = "time";
$("rec-length").fire("change");'''),
])
