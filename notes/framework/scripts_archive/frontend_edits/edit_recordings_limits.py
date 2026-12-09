"""scm_client/recordings.py: the size estimate, the optional size limit, the space check at start, the export format and
the export when a recording started here ends."""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend" / "scm_client" / "recordings.py"
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new)


rep('''files the recorder writes, so a recording started from a terminal shows up in the same way."""''',
    '''files the recorder writes, so a recording started from a terminal shows up in the same way.

Before a start the gateway estimates the recording's size from the rate and channels of the streams chosen (4-byte
samples, and a 32-byte block record per packet, taken as one every 10 ms) and reads the free space of the folder's
disk. An optional size limit becomes the recorder's length (`--seconds`), so the recorder needs no option of its own
for it; a recording with a length or a limit that would not fit, with its export, is not started. A recording started
here can be exported when it ends, as WAV or HDF5, while the gateway runs (interfaces.md, Section 15.5)."""''')
rep('''import re
import subprocess''', '''import re
import shutil
import subprocess''')
rep('''from recorder import export as X
from recorder.record import REGISTRY, stop_event
''', '''from recorder import export as X
from recorder.record import REGISTRY, stop_event
from scm_client import datafiles as DF
''')
rep('''START_WAIT_S = 4.0  # how long a start may take before the recorder must have registered or exited
''', '''START_WAIT_S = 4.0  # how long a start may take before the recorder must have registered or exited
SAMPLE_BYTES = 4  # the recorder writes 32-bit float samples
BLOCK_BYTES_PER_S = 32 * 100  # a 32-byte block record per packet, taken as one every 10 ms
GB = 1e9  # sizes are decimal: 1 GB = 10^9 bytes
EXPORTS = ("none", "wav", "h5")  # what is exported when a recording started here ends
''')
rep('''    def __init__(self, registry=REGISTRY, record_py=RECORD_PY, python=sys.executable):
        self.registry = Path(registry)
        self.record_py = Path(record_py)
        self.python = python
        self.cfg = {"streams": "input", "seconds": None, "pre": 0.0, "dir": str(DEFAULT_DIR)}''',
    '''    def __init__(self, registry=REGISTRY, record_py=RECORD_PY, python=sys.executable, streams=None):
        """streams: a callable giving {"input": {"rate", "channels"}, "output": {...}} for the engine's streams that
        exist (the gateway's state), for the size estimate."""
        self.registry = Path(registry)
        self.record_py = Path(record_py)
        self.python = python
        self.streams = streams
        self.cfg = {"streams": "input", "seconds": None, "pre": 0.0, "dir": str(DEFAULT_DIR), "limit_gb": None,
                    "export": "none"}
        self.watch = {}  # pid -> {"name", "dir", "format"}: recordings started here, to export when they end''')
rep('''                wav = Path(p).with_name(side["files"]["samples"]).with_suffix(".wav")''',
    '''                wav = Path(p).with_name(side["files"]["samples"]).with_suffix(".wav")
                h5 = wav.with_suffix(".h5")''')
rep('''                            "error": side.get("error"), "exported": wav.name if wav.exists() else None,''',
    '''                            "error": side.get("error"), "exported": wav.name if wav.exists() else None,
                            "exported_h5": h5.name if h5.exists() else None,''')
rep('''    def state(self):
        return {"settings": dict(self.cfg), "running": self.running(), "finished": self.finished(),
                "starting": sorted(self.starting.values()), "message": self.message, "level": self.level,
                "default_dir": str(DEFAULT_DIR)}''',
    '''    def estimate(self):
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
                "exports": {str(pid): w["format"] for pid, w in self.watch.items()}}''')
rep('''        if isinstance(m.get("dir"), str) and m["dir"].strip():
            c["dir"] = m["dir"].strip()
            self._t_finished = 0.0''', '''        if isinstance(m.get("dir"), str) and m["dir"].strip():
            c["dir"] = m["dir"].strip()
            self._t_finished = 0.0
        if "limit_gb" in m:
            try:
                v = float(m["limit_gb"]) if m["limit_gb"] not in (None, "") else None
            except (TypeError, ValueError):
                v = None
            c["limit_gb"] = v if v is not None and v > 0 else None
        if m.get("export") in EXPORTS and (m["export"] != "h5" or DF.h5py is not None):
            c["export"] = m["export"]''')
rep('''                   for stream in ("input", "output") for ext in ("f32", "blocks", "json", "wav"))''',
    '''                   for stream in ("input", "output") for ext in ("f32", "blocks", "json", "wav", "h5"))''')
rep('''        args = [self.python, str(self.record_py), "--streams", c["streams"], "--pre", f"{c['pre']:g}",
                "--dir", str(folder), "--name", name]
        if c["seconds"]:
            args += ["--seconds", f"{c['seconds']:g}"]''',
    '''        est = self.estimate()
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
            args += ["--seconds", f"{est['seconds']:.6g}"]''')
rep('''        self.starting[proc.pid] = name
        self._say(f"Starting {name} (process {proc.pid}).")
        return proc''', '''        self.starting[proc.pid] = name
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
                await self.export(p.name, fmt, folder=p.parent)''')
rep('''    def sidecar(self, file):
        """The path of a finished sidecar in the folder listed, or None for a name that is not one."""
        if not isinstance(file, str) or not file.endswith(".json") or not NAME_RE.match(file):
            return None
        p = Path(self.cfg["dir"]) / file''', '''    def sidecar(self, file, folder=None):
        """The path of a finished sidecar in the folder listed (or `folder`), or None for a name that is not one."""
        if not isinstance(file, str) or not file.endswith(".json") or not NAME_RE.match(file):
            return None
        p = Path(folder or self.cfg["dir"]) / file''')
rep('''    async def export(self, file, fmt="auto"):
        p = self.sidecar(file)
        if p is None:
            self._say(f"{file} is not a finished recording in {self.cfg['dir']}.", "error")
            return
        if fmt not in ("auto", "wav", "rf64"):
            fmt = "auto"
        self.exporting.add(str(p))
        self._say(f"Exporting {file}.")
        try:
            out, kind, frames = await asyncio.get_running_loop().run_in_executor(None, X.export, str(p), None, fmt)''',
    '''    async def export(self, file, fmt="auto", folder=None):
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
                                                                 "auto" if fmt == "wav" else fmt)''')
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("recordings.py: estimate, size limit, space check, export format, export when ended")
