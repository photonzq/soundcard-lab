"""The gateway's side of the recorder (notes/framework/interfaces.md, Section 15.5): start frontend/recorder/record.py
as a process of its own, list the recordings that run from the recorder's status folder, stop one through its named
event, and list and export the finished recordings of a folder from their sidecars.

The recorder outlives the gateway: it is started detached, in a process group of its own and without a console
window, with its printed lines in NAME.log beside its files. Everything the page sees about a recording comes from the
files the recorder writes, so a recording started from a terminal shows up in the same way.

Before a start the gateway estimates the recording's size from the rate and channels of the streams chosen (4-byte
samples, and a 32-byte block record per packet, taken as one every 10 ms) and reads the free space of the folder's
disk. An optional size limit becomes the recorder's length (`--seconds`), so the recorder needs no option of its own
for it; a recording with a length or a limit that would not fit, with its export, is not started. A recording started
here can be exported when it ends, as WAV or HDF5, while the gateway runs (interfaces.md, Section 15.5)."""
import asyncio
import ctypes
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from recorder import export as X
from recorder.record import REGISTRY, stop_event
from scm_client import datafiles as DF

FRONTEND = Path(__file__).resolve().parents[1]
RECORD_PY = FRONTEND / "recorder" / "record.py"
DEFAULT_DIR = Path.home() / "soundcard-recordings"
STREAMS = ("input", "output", "input,output", "filtered", "filtered,output", "input,filtered")
NAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")  # a recording's name: no folder separators, no spaces
FINISHED_SHOWN = 12  # the newest finished sidecars listed
START_WAIT_S = 4.0  # how long a start may take before the recorder must have registered or exited
SAMPLE_BYTES = 4  # the recorder writes 32-bit float samples
BLOCK_BYTES_PER_S = 32 * 100  # a 32-byte block record per packet, taken as one every 10 ms
GB = 1e9  # sizes are decimal: 1 GB = 10^9 bytes
EXPORTS = ("none", "wav", "h5")  # what is exported when a recording started here ends

KERNEL32 = ctypes.WinDLL("kernel32", use_last_error=True) if os.name == "nt" else None
DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200
STILL_ACTIVE = 259


def process_alive(pid):
    """Whether a process with this number runs (a recorder that was killed leaves its status file behind)."""
    if KERNEL32 is None:
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False
    KERNEL32.OpenProcess.restype = ctypes.c_void_p
    h = KERNEL32.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return False
    code = ctypes.c_ulong()
    ok = KERNEL32.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
    KERNEL32.CloseHandle(ctypes.c_void_p(h))
    return bool(ok) and code.value == STILL_ACTIVE


def _read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


class Recordings:
    def __init__(self, registry=REGISTRY, record_py=RECORD_PY, python=sys.executable, streams=None):
        """streams: a callable giving {"input": {"rate", "channels"}, "output": {...}} for the engine's streams that
        exist (the gateway's state), for the size estimate."""
        self.registry = Path(registry)
        self.record_py = Path(record_py)
        self.python = python
        self.streams = streams
        self.cfg = {"streams": "input", "seconds": None, "pre": 0.0, "dir": str(DEFAULT_DIR), "limit_gb": None,
                    "export": "none"}
        self.watch = {}  # pid -> {"name", "dir", "format"}: recordings started here, to export when they end
        self.message, self.level = "", "ok"
        self.exporting = set()  # sidecar paths being exported
        self.starting = {}  # pid -> name, until the recorder has registered
        self._running, self._t_running = [], 0.0
        self._finished, self._t_finished = [], 0.0
        self.changed = False  # set when something the page shows has changed outside a page's message

    # ---- what the page shows ----------------------------------------------------------------------------------------

    def running(self, max_age=0.5):
        """The recorders listed in the status folder: pid, name, dir, alive (false for a file left by a recorder that
        was killed), and per stream file, frames, seconds, frames_missed, queue_seconds, ended and error."""
        now = time.monotonic()
        if now - self._t_running < max_age:
            return self._running
        self._t_running = now
        out = []
        for p in sorted(self.registry.glob("*.json")) if self.registry.is_dir() else []:
            st = _read_json(p)
            if not st or "pid" not in st:
                continue
            rec = {"pid": int(st["pid"]), "name": st.get("name", ""), "dir": st.get("dir", ""),
                   "alive": process_alive(int(st["pid"])), "streams": []}
            for s in st.get("streams", []):
                d = dict(s)
                side = _read_json(Path(rec["dir"]) / (s.get("file", "") + ".json"))
                rate = side.get("sample_rate") if side else None
                d["seconds"] = s.get("frames", 0) / rate if rate else None
                rec["streams"].append(d)
            out.append(rec)
        self._running = out
        return out

    def finished(self, max_age=2.0):
        """The newest finished sidecars in the folder: file (the sidecar's name), name, stream, device, started_utc,
        sample_rate, channels, frames, seconds, frames_missed, ended, error, exported (the WAV's name if it exists)."""
        now = time.monotonic()
        if now - self._t_finished < max_age:
            return self._finished
        self._t_finished = now
        folder = Path(self.cfg["dir"])
        out = []
        if folder.is_dir():
            sides = [p for p in folder.glob("*.json") if not p.name.endswith(".status.json")]
            sides.sort(key=lambda p: p.stat().st_mtime, reverse=True)
            for p in sides:
                side = _read_json(p)
                if not side or side.get("phase") != "ended" or "files" not in side:
                    continue
                rate = int(side.get("sample_rate", 0))
                st = side.get("stream", {})
                wav = Path(p).with_name(side["files"]["samples"]).with_suffix(".wav")
                h5 = wav.with_suffix(".h5")
                out.append({"file": p.name, "name": p.stem.rsplit("_", 1)[0], "stream": st.get("direction", ""),
                            "device": st.get("device", ""), "started_utc": side.get("started_utc", ""),
                            "sample_rate": rate, "channels": side.get("channels"), "frames": side.get("frames", 0),
                            "seconds": side.get("frames", 0) / rate if rate else None,
                            "frames_missed": side.get("frames_missed", 0), "ended": side.get("ended"),
                            "error": side.get("error"), "exported": wav.name if wav.exists() else None,
                            "exported_h5": h5.name if h5.exists() else None,
                            "exporting": str(p) in self.exporting})
                if len(out) >= FINISHED_SHOWN:
                    break
        self._finished = out
        return out

    def estimate(self):
        """What a recording started now would take: `bytes_per_s` of the streams chosen (None while one of them is not
        open), `streams` (per stream its rate, channels and bytes per second), `free_bytes` on the folder's disk (of
        the nearest folder that exists), `free_seconds` (how long that lasts), and `seconds` and `bytes` of the
        recording when its length or size limit bounds it."""
        info = (self.streams() if self.streams else None) or {}
        chosen = self.cfg["streams"].split(",")
        per = {}
        for name in chosen:
            st = info.get(name)
            if st:
                per[name] = {"rate": st["rate"], "channels": st["channels"],
                             "bytes_per_s": st["rate"] * st["channels"] * SAMPLE_BYTES + BLOCK_BYTES_PER_S}
        bps = sum(v["bytes_per_s"] for v in per.values()) if len(per) == len(chosen) else None
        folder = Path(self.cfg["dir"])
        while not folder.exists() and folder.parent != folder:
            folder = folder.parent
        try:
            free = shutil.disk_usage(folder).free
        except OSError:
            free = None
        secs = self.planned_seconds(bps)
        return {"bytes_per_s": bps, "streams": per, "free_bytes": free,
                "free_seconds": free / bps if free is not None and bps else None,
                "seconds": secs, "bytes": secs * bps if secs is not None and bps else None,
                "limit_seconds": self.cfg["limit_gb"] * GB / bps if self.cfg["limit_gb"] and bps else None}

    def planned_seconds(self, bps):
        """The length a recording started now gets: the length set, or the size limit over the data rate, whichever is
        shorter; None when neither bounds it (or the limit cannot be turned into a length yet)."""
        secs = self.cfg["seconds"]
        if self.cfg["limit_gb"] and bps:
            lim = self.cfg["limit_gb"] * GB / bps
            secs = min(secs, lim) if secs else lim
        return secs

    def state(self):
        return {"settings": dict(self.cfg), "running": self.running(), "finished": self.finished(),
                "starting": sorted(self.starting.values()), "message": self.message, "level": self.level,
                "default_dir": str(DEFAULT_DIR), "estimate": self.estimate(), "hdf5": DF.h5py is not None,
                "exports": {str(pid): w["format"] for pid, w in self.watch.items()}}

    # ---- what the page asks -------------------------------------------------------------------------------------------

    def _say(self, text, level="ok"):
        self.message, self.level = text, level
        self._t_running = self._t_finished = 0.0  # list again at the next state message

    def settings(self, m):
        c = self.cfg
        if m.get("streams") in STREAMS:
            c["streams"] = m["streams"]
        if "seconds" in m:
            try:
                v = float(m["seconds"]) if m["seconds"] not in (None, "") else None
            except (TypeError, ValueError):
                v = None
            c["seconds"] = v if v is not None and v > 0 else None
        if "pre" in m:
            try:
                c["pre"] = min(max(float(m["pre"]), 0.0), 3600.0)
            except (TypeError, ValueError):
                pass
        if isinstance(m.get("dir"), str) and m["dir"].strip():
            c["dir"] = m["dir"].strip()
            self._t_finished = 0.0
        if "limit_gb" in m:
            try:
                v = float(m["limit_gb"]) if m["limit_gb"] not in (None, "") else None
            except (TypeError, ValueError):
                v = None
            c["limit_gb"] = v if v is not None and v > 0 else None
        if m.get("export") in EXPORTS and (m["export"] != "h5" or DF.h5py is not None):
            c["export"] = m["export"]

    def name_taken(self, folder, name):
        """True if a recording of this name is in the folder (any of its stream files, sidecars, WAVs or its log) or is
        starting now."""
        if name in self.starting.values() or (folder / f"{name}.log").exists():
            return True
        return any((folder / f"{name}_{stream}.{ext}").exists()
                   for stream in ("input", "output") for ext in ("f32", "blocks", "json", "wav", "h5"))

    def start(self, name=""):
        """Start record.py with the settings; returns its process, or None with the reason in the message."""
        c = self.cfg
        name = (name or "").strip() or time.strftime("rec-%Y%m%d-%H%M%S")
        if not NAME_RE.match(name):
            self._say("A name may hold letters, digits, dots, hyphens and underscores only.", "error")
            return None
        folder = Path(c["dir"])
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            self._say(f"The folder cannot be made: {e}", "error")
            return None
        if self.name_taken(folder, name):  # the recorder opens its files for writing: never over an earlier recording
            self._say(f"A recording named {name} is already in {folder}; choose another name, or leave the name "
                      "empty for the date and time.", "error")
            return None
        est = self.estimate()
        if c["limit_gb"] and est["bytes_per_s"] is None:
            self._say("A size limit needs the rate of every stream chosen, and one of them is not open in the engine.",
                      "error")
            return None
        need = est["bytes"] * (2 if c["export"] != "none" else 1) if est["bytes"] is not None else None
        if need is not None and est["free_bytes"] is not None and need > est["free_bytes"]:
            with_export = " with its export" if c["export"] != "none" else ""
            self._say(f"{name} would need about {need / GB:.2f} GB{with_export}, and the folder's disk has "
                      f"{est['free_bytes'] / GB:.2f} GB free; set a shorter length or limit, or another folder.", "error")
            return None
        args = [self.python, str(self.record_py), "--streams", c["streams"], "--pre", f"{c['pre']:g}",
                "--dir", str(folder), "--name", name]
        if est["seconds"]:
            args += ["--seconds", f"{est['seconds']:.6g}"]
        flags = DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
        try:
            log = open(folder / f"{name}.log", "w", encoding="utf-8")
            proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                    creationflags=flags, cwd=str(FRONTEND))
            log.close()  # the recorder holds its own handle
        except OSError as e:
            self._say(f"The recorder did not start: {e}", "error")
            return None
        self.starting[proc.pid] = name
        if c["export"] != "none":
            self.watch[proc.pid] = {"name": name, "dir": str(folder), "format": c["export"]}
        self._say(f"Starting {name} (process {proc.pid}).")
        return proc

    def _exports_due(self):
        """The recordings started here with an export whose recorder has ended: [(pid, sidecar paths, format)]."""
        due = []
        for pid, w in list(self.watch.items()):
            if pid in self.starting or (self.registry / f"{pid}.json").exists() or process_alive(pid):
                continue
            sides = [p for p in (Path(w["dir"]) / f"{w['name']}_{s}.json" for s in ("input", "output"))
                     if (_read_json(p) or {}).get("phase") == "ended"]
            del self.watch[pid]
            due.append((pid, sides, w["format"]))
        return due

    async def export_ended(self):
        """Export the recordings started here that have ended, in the format chosen at their start; the gateway calls
        this about once a second."""
        for _, sides, fmt in self._exports_due():
            for p in sides:
                await self.export(p.name, fmt, folder=p.parent)

    async def watch_start(self, proc, folder, name):
        """Wait until the recorder registers or exits, and say which."""
        t0 = time.monotonic()
        reg = self.registry / f"{proc.pid}.json"
        while time.monotonic() - t0 < START_WAIT_S:
            if reg.exists():
                self.starting.pop(proc.pid, None)
                self._say(f"Recording {name} (process {proc.pid}) to {folder}.")
                self.changed = True
                return
            if proc.poll() is not None:
                break
            await asyncio.sleep(0.1)
        self.starting.pop(proc.pid, None)
        code = proc.poll()
        try:
            lines = [ln.strip() for ln in (Path(folder) / f"{name}.log").read_text(encoding="utf-8").splitlines()
                     if ln.strip()]
        except OSError:
            lines = []
        why = lines[-1] if lines else ("no output" if code is not None else "it did not register in time")
        if code is None:
            self._say(f"{name} has not registered after {START_WAIT_S:g} s ({why}); see {name}.log.", "error")
        elif code == 0:  # a short recording can end before its first status
            self._say(f"{name} ended: {why}")
        else:
            self._say(f"{name} did not record: {why}", "error")
        self.changed = True

    def stop(self, pid):
        h = stop_event(int(pid), create=False)
        if not h:
            self._say(f"No recorder with process {pid} takes a stop now.", "error")
            return False
        KERNEL32.SetEvent(ctypes.c_void_p(h))
        KERNEL32.CloseHandle(ctypes.c_void_p(h))
        self._say(f"Asked recorder {pid} to stop.")
        return True

    def forget(self, pid):
        """Remove the status file of a recorder that no longer runs."""
        pid = int(pid)
        if process_alive(pid):
            self._say(f"Recorder {pid} still runs; stop it instead.", "error")
            return False
        (self.registry / f"{pid}.json").unlink(missing_ok=True)
        self._say(f"Forgot the status of recorder {pid}, which had ended without removing it.")
        return True

    def sidecar(self, file, folder=None):
        """The path of a finished sidecar in the folder listed (or `folder`), or None for a name that is not one."""
        if not isinstance(file, str) or not file.endswith(".json") or not NAME_RE.match(file):
            return None
        p = Path(folder or self.cfg["dir"]) / file
        side = _read_json(p)
        return p if side and side.get("phase") == "ended" else None

    async def export(self, file, fmt="auto", folder=None):
        """Export a finished recording's stream: `wav` (or `auto`, `rf64`) with recorder/export.py, `h5` with
        datafiles.export_hdf5; the file is written beside the samples."""
        p = self.sidecar(file, folder)
        if p is None:
            self._say(f"{file} is not a finished recording in {folder or self.cfg['dir']}.", "error")
            return
        if fmt not in ("auto", "wav", "rf64", "h5"):
            fmt = "auto"
        if fmt == "h5" and DF.h5py is None:
            self._say("HDF5 needs h5py, which is not installed where the gateway runs.", "error")
            return
        self.exporting.add(str(p))
        self._say(f"Exporting {file}" + (" to HDF5." if fmt == "h5" else "."))
        try:
            loop = asyncio.get_running_loop()
            if fmt == "h5":
                out, kind, frames = await loop.run_in_executor(None, DF.export_hdf5, str(p))
            else:
                out, kind, frames = await loop.run_in_executor(None, X.export, str(p), None,
                                                                 "auto" if fmt == "wav" else fmt)
            self._say(f"Wrote {Path(out).name} ({kind.upper()}, {frames} frames).")
        except (OSError, ValueError, KeyError) as e:
            self._say(f"Export of {file} failed: {e}", "error")
        finally:
            self.exporting.discard(str(p))
            self.changed = True

    async def handle(self, m, spawn):
        """A `record` message from a page; `spawn` runs a coroutine in the background."""
        self.settings(m)
        action = m.get("action")
        if action == "start":
            proc = self.start(m.get("name", ""))
            if proc is not None:
                spawn(self.watch_start(proc, self.cfg["dir"], self.starting[proc.pid]))
        elif action == "stop":
            self.stop(m.get("pid", 0))
        elif action == "forget":
            self.forget(m.get("pid", 0))
        elif action == "export":
            spawn(self.export(m.get("file"), m.get("format", "auto")))
