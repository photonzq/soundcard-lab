"""The gateway's side of the recorder (notes/framework/interfaces.md, Section 15.5): start frontend/recorder/record.py
as a process of its own, list the recordings that run from the recorder's status folder, stop one through its named
event, and list and export the finished recordings of a folder from their sidecars.

The recorder outlives the gateway: it is started detached, in a process group of its own and without a console
window, with its printed lines in NAME.log beside its files. Everything the page sees about a recording comes from the
files the recorder writes, so a recording started from a terminal shows up in the same way."""
import asyncio
import ctypes
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from recorder import export as X
from recorder.record import REGISTRY, stop_event

FRONTEND = Path(__file__).resolve().parents[1]
RECORD_PY = FRONTEND / "recorder" / "record.py"
DEFAULT_DIR = Path.home() / "soundcard-recordings"
STREAMS = ("input", "output", "input,output")
NAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")  # a recording's name: no folder separators, no spaces
FINISHED_SHOWN = 12  # the newest finished sidecars listed
START_WAIT_S = 4.0  # how long a start may take before the recorder must have registered or exited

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
    def __init__(self, registry=REGISTRY, record_py=RECORD_PY, python=sys.executable):
        self.registry = Path(registry)
        self.record_py = Path(record_py)
        self.python = python
        self.cfg = {"streams": "input", "seconds": None, "pre": 0.0, "dir": str(DEFAULT_DIR)}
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
                out.append({"file": p.name, "name": p.stem.rsplit("_", 1)[0], "stream": st.get("direction", ""),
                            "device": st.get("device", ""), "started_utc": side.get("started_utc", ""),
                            "sample_rate": rate, "channels": side.get("channels"), "frames": side.get("frames", 0),
                            "seconds": side.get("frames", 0) / rate if rate else None,
                            "frames_missed": side.get("frames_missed", 0), "ended": side.get("ended"),
                            "error": side.get("error"), "exported": wav.name if wav.exists() else None,
                            "exporting": str(p) in self.exporting})
                if len(out) >= FINISHED_SHOWN:
                    break
        self._finished = out
        return out

    def state(self):
        return {"settings": dict(self.cfg), "running": self.running(), "finished": self.finished(),
                "starting": sorted(self.starting.values()), "message": self.message, "level": self.level,
                "default_dir": str(DEFAULT_DIR)}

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

    def name_taken(self, folder, name):
        """True if a recording of this name is in the folder (any of its stream files, sidecars, WAVs or its log) or is
        starting now."""
        if name in self.starting.values() or (folder / f"{name}.log").exists():
            return True
        return any((folder / f"{name}_{stream}.{ext}").exists()
                   for stream in ("input", "output") for ext in ("f32", "blocks", "json", "wav"))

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
        args = [self.python, str(self.record_py), "--streams", c["streams"], "--pre", f"{c['pre']:g}",
                "--dir", str(folder), "--name", name]
        if c["seconds"]:
            args += ["--seconds", f"{c['seconds']:g}"]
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
        self._say(f"Starting {name} (process {proc.pid}).")
        return proc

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

    def sidecar(self, file):
        """The path of a finished sidecar in the folder listed, or None for a name that is not one."""
        if not isinstance(file, str) or not file.endswith(".json") or not NAME_RE.match(file):
            return None
        p = Path(self.cfg["dir"]) / file
        side = _read_json(p)
        return p if side and side.get("phase") == "ended" else None

    async def export(self, file, fmt="auto"):
        p = self.sidecar(file)
        if p is None:
            self._say(f"{file} is not a finished recording in {self.cfg['dir']}.", "error")
            return
        if fmt not in ("auto", "wav", "rf64"):
            fmt = "auto"
        self.exporting.add(str(p))
        self._say(f"Exporting {file}.")
        try:
            out, kind, frames = await asyncio.get_running_loop().run_in_executor(None, X.export, str(p), None, fmt)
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
