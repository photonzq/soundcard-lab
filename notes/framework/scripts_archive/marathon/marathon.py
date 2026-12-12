"""A recording of three hours on Linux (framework_plan.md, Section 41): start, watch and analyse.

    python marathon.py start   --repo REPO --log LOGDIR [--seconds 10800] [--port 8765]
    python marathon.py watch   --log LOGDIR
    python marathon.py analyse --log LOGDIR

start: starts the engine and the gateway from the Linux preset builds (each in a session of its own, so that they
outlive the terminal), plays the tone generator's 997 Hz sine at -60 dBFS on output 1, starts a recording of the input
and the output with the Record panel's `record` message, writes LOGDIR/run.json and starts `watch` detached.
watch: every 30 s appends the recorder's status, the programs' memory and processor time, the disk's free space and
the load to LOGDIR/watch.csv; when the recording has ended (or ten minutes after it should have), saves the gateway's
file listing, switches the tone off, stops the gateway and the engine with SIGINT and runs `analyse`.
analyse: the checks of Table 81, one line each (value, reference, error, tolerance), into LOGDIR/report.txt, with the
numbers for the figures in LOGDIR/analysis.npz.

Needs Python 3 with NumPy and aiohttp. The programs are found in ~/soundcard-engine-build/linux-release and
~/soundcard-gateway-build/linux-release."""
import argparse
import asyncio
import csv
import json
import os
import shutil
import signal
import struct
import subprocess
import sys
import time
from pathlib import Path

HOME = Path.home()
ENGINE = HOME / "soundcard-engine-build/linux-release/engine"
GATEWAY = HOME / "soundcard-gateway-build/linux-release/gateway"
RECORDER = HOME / "soundcard-gateway-build/linux-release/recorder"
TONE_HZ, TONE_DBFS = 997.0, -60.0
BLK = {"discontinuity": 1 << 0, "silent": 1 << 1, "gap": 1 << 3, "session_start": 1 << 5}


# ---- helpers ---------------------------------------------------------------------------------------------------------

def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except (OSError, TypeError):
        return False


def pids_of(name):
    out = []
    for d in Path("/proc").iterdir():
        if d.name.isdigit():
            try:
                if (d / "comm").read_text().strip() == name:
                    out.append(int(d.name))
            except OSError:
                pass
    return out


def proc_numbers(pid):
    """(resident memory in MB, processor time in s, threads) of a process, or Nones."""
    try:
        status = (Path("/proc") / str(pid) / "status").read_text()
        rss = next(int(l.split()[1]) for l in status.splitlines() if l.startswith("VmRSS:")) / 1024
        threads = next(int(l.split()[1]) for l in status.splitlines() if l.startswith("Threads:"))
        stat = (Path("/proc") / str(pid) / "stat").read_text()
        fields = stat[stat.rindex(")") + 2:].split()
        cpu = (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")
        return rss, cpu, threads
    except (OSError, StopIteration, ValueError, IndexError):
        return None, None, None


async def ws_session(port, work):
    from aiohttp import ClientSession, WSMsgType
    url = f"http://127.0.0.1:{port}"
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                ws = await http.ws_connect(url + "/ws")
                break
            except Exception:
                if time.monotonic() - t0 > 20:
                    raise
                await asyncio.sleep(0.3)
        state = {"s": None, "n": 0}

        async def pump():
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    m = json.loads(msg.data)
                    if m.get("type") == "state":
                        state["s"] = m
                        state["n"] += 1

        task = asyncio.create_task(pump())

        async def send(**m):
            await ws.send_str(json.dumps(m))

        async def wait(cond, timeout, what):
            t = time.monotonic()
            while not (state["s"] is not None and cond(state["s"])):
                if time.monotonic() - t > timeout:
                    raise TimeoutError(what)
                await asyncio.sleep(0.1)
            return state["s"]

        try:
            return await work(http, url, send, wait)
        finally:
            task.cancel()
            await ws.close()


# ---- start -----------------------------------------------------------------------------------------------------------

def cmd_start(a):
    log = Path(a.log).expanduser()
    log.mkdir(parents=True, exist_ok=True)
    for name in ("engine", "gateway", "recorder"):
        if pids_of(name):
            sys.exit(f"a {name} runs already ({pids_of(name)}): the test needs the machine to itself")
    for p in (ENGINE, GATEWAY, RECORDER):
        if not p.is_file():
            sys.exit(f"{p} is not built")
    engine = subprocess.Popen([str(ENGINE)], stdout=open(log / "engine.log", "w"), stderr=subprocess.STDOUT,
                              stdin=subprocess.DEVNULL, start_new_session=True)
    time.sleep(2.0)
    gateway = subprocess.Popen([str(GATEWAY), "--port", str(a.port), "--web", str(Path(a.repo) / "frontend/web")],
                               stdout=open(log / "gateway.log", "w"), stderr=subprocess.STDOUT,
                               stdin=subprocess.DEVNULL, start_new_session=True)
    name = time.strftime("marathon-%Y%m%d-%H%M")
    folder = HOME / "soundcard-recordings"

    async def work(http, url, send, wait):
        await wait(lambda s: "record" in s, 30, "a state with the record field")
        await send(type="tone", index=0, on=True, freq_hz=TONE_HZ, dbfs=TONE_DBFS, channels=1)
        await asyncio.sleep(2.0)
        await send(type="record", streams="input,output", seconds=a.seconds, pre=0, dir=str(folder), limit_gb=None,
                   export="none", action="start", name=name)
        s = await wait(lambda s: any(r.get("name") == name and r.get("alive") and len(r.get("streams") or []) == 2
                                     and all((st.get("frames") or 0) > 0 for st in r["streams"])
                                     for r in s["record"].get("running", [])), 60, "the recording running")
        run = next(r for r in s["record"]["running"] if r.get("name") == name)
        return {"record": s["record"], "running": run}

    got = asyncio.run(ws_session(a.port, work))
    info = {"name": name, "dir": str(folder), "seconds": a.seconds, "port": a.port, "repo": a.repo,
            "engine_pid": engine.pid, "gateway_pid": gateway.pid, "recorder_pid": got["running"]["pid"],
            "started_unix": time.time(), "tone_hz": TONE_HZ, "tone_dbfs": TONE_DBFS,
            "estimate": got["record"].get("estimate"), "message": got["record"].get("message")}
    (log / "run.json").write_text(json.dumps(info, indent=1))
    print(json.dumps(info, indent=1))
    subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "watch", "--log", str(log)],
                     stdout=open(log / "watch.log", "w"), stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                     start_new_session=True)
    print("watcher started")


# ---- watch -----------------------------------------------------------------------------------------------------------

def cmd_watch(a):
    log = Path(a.log).expanduser()
    info = json.loads((log / "run.json").read_text())
    folder, name = Path(info["dir"]), info["name"]
    status_file = folder / f"{name}.status.json"
    deadline = info["started_unix"] + info["seconds"] + 600
    procs = {"engine": info["engine_pid"], "gateway": info["gateway_pid"], "recorder": info["recorder_pid"]}
    fields = ["unix", "elapsed_s"]
    for s in ("input", "output"):
        fields += [f"{s}_frames", f"{s}_next_index", f"{s}_missed", f"{s}_queue_s", f"{s}_ended"]
    for p in procs:
        fields += [f"{p}_rss_mb", f"{p}_cpu_s", f"{p}_threads"]
    fields += ["disk_free_gb", "load1"]
    new = not (log / "watch.csv").exists()
    with open(log / "watch.csv", "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if new:
            w.writeheader()
        while True:
            row = {"unix": round(time.time(), 1), "elapsed_s": round(time.time() - info["started_unix"], 1)}
            try:
                st = json.loads(status_file.read_text())
                for s in st.get("streams", []):
                    kind = "output" if s.get("file", "").endswith("_output") else "input"
                    row.update({f"{kind}_frames": s.get("frames"), f"{kind}_next_index": s.get("next_index"),
                                f"{kind}_missed": s.get("frames_missed"), f"{kind}_queue_s": s.get("queue_seconds"),
                                f"{kind}_ended": s.get("ended")})
            except (OSError, ValueError):
                pass
            for p, pid in procs.items():
                rss, cpu, th = proc_numbers(pid)
                row.update({f"{p}_rss_mb": rss, f"{p}_cpu_s": cpu, f"{p}_threads": th})
            row["disk_free_gb"] = round(shutil.disk_usage(folder).free / 1e9, 3)
            row["load1"] = os.getloadavg()[0]
            w.writerow(row)
            f.flush()
            if not alive(info["recorder_pid"]) or time.time() > deadline:
                break
            time.sleep(30)
    print(time.strftime("%H:%M:%S"), "recorder ended" if not alive(info["recorder_pid"]) else "deadline passed",
          flush=True)

    async def finish(http, url, send, wait):
        async with http.get(url + "/api/files") as r:
            listing = {"status": r.status, "body": await r.json(content_type=None)}
        (log / "files_listing.json").write_text(json.dumps(listing, indent=1))
        await send(type="tone", index=0, on=False)
        await asyncio.sleep(1.0)

    try:
        asyncio.run(ws_session(info["port"], finish))
    except Exception as e:  # the analysis still runs
        print("the gateway's listing or the tone's stop failed:", repr(e), flush=True)
    for p in ("gateway", "engine"):
        pid = procs[p]
        if alive(pid):
            os.kill(pid, signal.SIGINT)
            t0 = time.monotonic()
            while alive(pid) and time.monotonic() - t0 < 15:
                time.sleep(0.2)
            print(p, "stopped by SIGINT" if not alive(pid) else "did not stop; ended", flush=True)
            if alive(pid):
                os.kill(pid, signal.SIGKILL)
    cmd_analyse(a)


# ---- analyse ---------------------------------------------------------------------------------------------------------

class Report:
    def __init__(self, path):
        self.f = open(path, "w")
        self.failed = 0
        self.count = 0

    def line(self, text):
        print(text, flush=True)
        self.f.write(text + "\n")
        self.f.flush()

    def check(self, name, value, ref, tol):
        err = abs(value - ref) if isinstance(value, (int, float)) and isinstance(ref, (int, float)) else (
            0 if value == ref else 1)
        ok = err <= tol
        self.count += 1
        self.failed += 0 if ok else 1
        self.line(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value}, reference {ref}, error {err:.6g}, "
                  f"tolerance {tol}")
        return ok

    def info(self, name, value):
        self.line(f"  info {name}: {value}")


def wav_header(path):
    """(format tag, channels, rate, bits, data offset, data bytes) of a WAV or RF64 file."""
    with open(path, "rb") as f:
        head = f.read(1 << 16)
    riff = head[:4]
    pos, fmt, off, size, ds64 = 12, None, None, None, None
    while pos + 8 <= len(head):
        cid, n = head[pos:pos + 4], struct.unpack_from("<I", head, pos + 4)[0]
        body = pos + 8
        if cid == b"ds64":
            ds64 = struct.unpack_from("<QQQ", head, body)
        elif cid == b"fmt ":
            fmt = struct.unpack_from("<HHIIHH", head, body)
        elif cid == b"data":
            off, size = body, (ds64[1] if (riff == b"RF64" and n == 0xFFFFFFFF) else n)
            break
        pos = body + n + (n & 1)
    return riff.decode("latin-1"), fmt, off, size


def cmd_analyse(a):
    import numpy as np
    log = Path(a.log).expanduser()
    info = json.loads((log / "run.json").read_text())
    folder, name = Path(info["dir"]), info["name"]
    R = Report(log / "report.txt")
    R.line(f"Recording {name} in {folder}, {info['seconds']} s asked for (framework_plan.md, Section 41)")
    side = {s: json.loads((folder / f"{name}_{s}.json").read_text()) for s in ("input", "output")}
    npz = {}

    R.line("The sidecars")
    for s, d in side.items():
        fs, n_ch = d["sample_rate"], d["channels"]
        N = int(round(info["seconds"] * fs))
        R.info(f"{s}: rate, channels, device", f"{fs} Hz, {n_ch}, {d['stream'].get('device')}")
        R.check(f"{s}: ended (1 = complete)", int(d.get("ended") == "complete"), 1, 0)
        R.check(f"{s}: error (1 = none)", int(d.get("error") is None), 1, 0)
        R.check(f"{s}: frames against T fs (Eq. 130)", d["frames"], N, 0)
        R.check(f"{s}: last_index - first_index", d["last_index"] - d["first_index"], N, 0)
        R.check(f"{s}: frames_missed", d["frames_missed"], 0, 0)
        R.check(f"{s}: missed spans", len(d["missed"]), 0, 0)
        R.check(f"{s}: block_records_lost", d["block_records_lost"], 0, 0)
        R.info(f"{s}: the engine's events in the span", json.dumps(d.get("events"))[:600])
        size = (folder / d["files"]["samples"]).stat().st_size
        R.check(f"{s}: sample file's bytes against 4 n N (Eq. 131)", size, 4 * n_ch * N, 0)

    R.line("The block records")
    for s, d in side.items():
        raw = np.fromfile(folder / d["files"]["blocks"], dtype=np.dtype(
            [("first", "<u8"), ("pos", "<u8"), ("qpc", "<u8"), ("frames", "<u4"), ("flags", "<u4")]))
        recs = raw[raw["frames"] > 0]
        R.info(f"{s}: records (with frames, all)", f"{len(recs)}, {len(raw)}")
        lo, hi = d["first_index"], d["last_index"]
        # the records cover the span: the first may begin before first_index, the last may end after last_index
        ends = recs["first"].astype(np.int64) + recs["frames"].astype(np.int64)
        joins = recs["first"][1:].astype(np.int64) - ends[:-1]
        R.check(f"{s}: joins where a record does not begin where the last ended", int(np.count_nonzero(joins)), 0, 0)
        R.check(f"{s}: first record begins at or before first_index (1 = yes)", int(recs["first"][0] <= lo), 1, 0)
        R.check(f"{s}: last record ends at or after last_index (1 = yes)", int(ends[-1] >= hi), 1, 0)
        for flag in ("gap", "discontinuity", "silent"):
            R.check(f"{s}: records flagged {flag}", int(np.count_nonzero(raw["flags"] & BLK[flag])), 0, 0)
        R.check(f"{s}: records flagged session_start after the first",
                int(np.count_nonzero(raw["flags"][1:] & BLK["session_start"])), 0, 0)
        if s == "input":
            fs = d["sample_rate"]
            t = (recs["qpc"].astype(np.float64) - float(recs["qpc"][0])) * 1e-7
            i = recs["first"].astype(np.float64) - float(recs["first"][0])
            slope, icpt = np.polyfit(i, t, 1)
            resid = t - (slope * i + icpt)
            ppm = (1.0 / (slope * fs) - 1.0) * 1e6
            R.info("input: the card's rate against the machine's clock", f"{fs / 1:.0f} Hz nominal, "
                   f"{1.0 / slope:.4f} Hz measured, {ppm:+.2f} ppm")
            R.info("input: packets' arrival about the line (rms, largest)",
                   f"{resid.std() * 1e6:.1f} us, {np.abs(resid).max() * 1e6:.1f} us")
            step = max(1, len(i) // 20000)
            npz.update(clock_t=t[::step], clock_resid=resid[::step], clock_ppm=ppm)

    R.line("The output's tone (Eq. 134) and the silent output 2")
    d = side["output"]
    fs, n_ch = d["sample_rate"], d["channels"]
    L = int(fs)
    x = np.memmap(folder / d["files"]["samples"], dtype="<f4", mode="r").reshape(-1, n_ch)
    M = x.shape[0] // L
    k = np.arange(L)
    kern = np.exp(-2j * np.pi * TONE_HZ * k / fs) * 2.0 / L
    amp, ph, nz2 = np.empty(M), np.empty(M), 0
    for m0 in range(0, M, 200):
        m1 = min(M, m0 + 200)
        blk = np.asarray(x[m0 * L:m1 * L], dtype=np.float64).reshape(m1 - m0, L, n_ch)
        z = blk[:, :, 0] @ kern
        amp[m0:m1], ph[m0:m1] = np.abs(z), np.angle(z)
        if n_ch > 1:
            nz2 += int(np.count_nonzero(blk[:, :, 1]))
    A = 10 ** (TONE_DBFS / 20)
    dph = np.angle(np.exp(1j * np.diff(ph)))
    med = float(np.median(dph))
    dev = np.abs(np.angle(np.exp(1j * (dph - med))))
    R.check("output 1: largest departure of a block-to-block phase difference from the median (rad)",
            float(dev.max()), 0.0, 0.01)
    R.info("output 1: the median phase difference per second (rad) and the frequency error it means",
           f"{med:.3e} rad, {med / (2 * np.pi):.3e} Hz")
    R.check("output 1: largest relative amplitude error against 10^(-60/20)", float(np.abs(amp / A - 1).max()), 0.0,
            1e-5)
    R.check("output 2: samples not exactly zero", nz2, 0, 0)
    npz.update(tone_amp=amp, tone_phase=np.unwrap(ph), tone_dev=dev)

    R.line("The input: runs of exact zeros and the rms of each minute")
    d = side["input"]
    fs, n_ch = d["sample_rate"], d["channels"]
    x = np.memmap(folder / d["files"]["samples"], dtype="<f4", mode="r").reshape(-1, n_ch)
    minute = int(60 * fs)
    longest, runs, carry = 0, 0, 0
    rms = []
    for f0 in range(0, x.shape[0], minute):
        blk = np.asarray(x[f0:f0 + minute], dtype=np.float64)
        rms.append(np.sqrt(np.mean(blk ** 2, axis=0)))
        z = np.all(blk == 0.0, axis=1).astype(np.int8)
        edges = np.flatnonzero(np.diff(np.concatenate(([0], z, [0]))))
        starts, stops = edges[0::2], edges[1::2]
        lens = stops - starts
        if len(lens) and starts[0] == 0:
            lens[0] += carry
        elif carry:
            longest = max(longest, carry)
            runs += carry >= 480
        carry = 0
        if len(lens) and stops[-1] == len(z):
            carry, lens = int(lens[-1]), lens[:-1]
        longest = max([longest] + list(lens))
        runs += int(np.count_nonzero(lens >= 480))
    longest = max(longest, carry)
    runs += carry >= 480
    R.check("input: runs of 480 or more frames of exact zeros (10 ms at 48 kHz)", runs, 0, 0)
    R.info("input: the longest run of exact zeros (frames)", longest)
    rms = np.array(rms)
    rms_db = 20 * np.log10(np.maximum(rms, 1e-12))
    R.info("input: rms of each minute, dBFS rms (channel 1: lowest, median, highest)",
           f"{rms_db[:, 0].min():.1f}, {np.median(rms_db[:, 0]):.1f}, {rms_db[:, 0].max():.1f}")
    npz.update(input_rms_db=rms_db)

    R.line("The watcher: memory, the queue to the disk, processor time")
    rows = list(csv.DictReader(open(log / "watch.csv")))
    el = np.array([float(r["elapsed_s"]) for r in rows])
    for p in ("engine", "gateway", "recorder"):
        rss = np.array([float(r[f"{p}_rss_mb"]) if r[f"{p}_rss_mb"] not in ("", "None") else np.nan for r in rows])
        cpu = np.array([float(r[f"{p}_cpu_s"]) if r[f"{p}_cpu_s"] not in ("", "None") else np.nan for r in rows])
        ok = ~np.isnan(rss) & (el >= min(600.0, el.max() / 2))  # from the tenth minute (half of a short run)
        growth = float(np.nanmax(rss[ok]) - rss[ok][0]) if ok.any() else float("nan")
        R.check(f"{p}: resident memory's growth from the tenth minute (MB)", round(growth, 2), 0.0, 5.0)
        okc = ~np.isnan(cpu)
        if okc.sum() > 2:
            share = (cpu[okc][-1] - cpu[okc][0]) / (el[okc][-1] - el[okc][0]) * 100
            R.info(f"{p}: processor time over the run (% of one core)", f"{share:.2f} %")
        npz[f"{p}_rss"] = rss
    q = np.array([max(float(r["input_queue_s"] or 0), float(r["output_queue_s"] or 0)) for r in rows])
    R.check("recorder: largest queue to the disk (s)", float(q.max()), 0.0, 1.0)
    npz.update(watch_elapsed=el, watch_queue=q)

    R.line("The exports (recorder --export --format auto) and the listing")
    rng = np.random.default_rng(41)
    for s in ("input", "output"):
        d = side[s]
        fs, n_ch = d["sample_rate"], d["channels"]
        out = subprocess.run([str(RECORDER), "--export", str(folder / f"{name}_{s}.json"), "--format", "auto"],
                             capture_output=True, text=True)
        R.info(f"{s}: export's output", (out.stdout + out.stderr).strip()[-300:])
        wavs = sorted(folder.glob(f"{name}_{s}.wav")) + sorted(folder.glob(f"{name}_{s}.rf64"))
        if not R.check(f"{s}: export exit code", out.returncode, 0, 0) or not wavs:
            R.check(f"{s}: an exported file exists (1 = yes)", int(bool(wavs)), 1, 0)
            continue
        riff, fmt, off, size = wav_header(wavs[0])
        R.check(f"{s}: export is a WAV (1 = RIFF)", int(riff == "RIFF"), 1, 0)
        R.check(f"{s}: export's channels", fmt[1], n_ch, 0)
        R.check(f"{s}: export's rate", fmt[2], fs, 0)
        R.check(f"{s}: export's data bytes against 4 n N", size, d["frames"] * 4 * n_ch, 0)
        raw = np.memmap(folder / d["files"]["samples"], dtype="<f4", mode="r").reshape(-1, n_ch)
        wav = np.memmap(wavs[0], dtype="<f4", mode="r", offset=off, shape=(d["frames"], n_ch))
        idx = rng.integers(0, d["frames"], 10000)
        R.check(f"{s}: export's samples at 10 000 random frames differing from the raw file",
                int(np.count_nonzero(wav[idx] != raw[idx])), 0, 0)
        del wav
        R.info(f"{s}: the export removed after the check", str(wavs[0].name))
        wavs[0].unlink()
    try:
        listing = json.loads((log / "files_listing.json").read_text())
        recs = [r for r in listing["body"].get("recordings", []) if r.get("name") == name]
        R.check("GET /api/files: status", listing["status"], 200, 0)
        R.check("GET /api/files: the recording listed (1 = yes)", int(len(recs) == 1), 1, 0)
        if recs:
            R.info("GET /api/files: its entry", json.dumps(recs[0])[:600])
    except (OSError, ValueError, KeyError) as e:
        R.check(f"GET /api/files: saved by the watcher ({e!r})", 0, 1, 0)

    np.savez_compressed(log / "analysis.npz", **npz)
    R.line(f"{R.count} checks, {R.failed} failed")
    (log / "done").write_text(f"{R.count} checks, {R.failed} failed\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["start", "watch", "analyse"])
    ap.add_argument("--repo", default=str(HOME / "scm-linux"))
    ap.add_argument("--log", required=True)
    ap.add_argument("--seconds", type=float, default=10800)
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    {"start": cmd_start, "watch": cmd_watch, "analyse": cmd_analyse}[a.what](a)


if __name__ == "__main__":
    main()
