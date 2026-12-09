"""Record the engine's input, output or both from the command line, in a process of its own
(notes/framework/recording.md, Sections 3.3 and 5).

    python frontend/recorder/record.py [--streams input,output] [--seconds T] [--pre S] [--dir DIR] [--name NAME]
                                       [--queue-seconds Q] [--poll-ms P]
    python frontend/recorder/record.py --stop PID

Each stream gets three files in DIR: NAME_<stream>.f32 (frames), NAME_<stream>.blocks (block records) and
NAME_<stream>.json (sidecar). The recording starts S seconds in the past (at most the ring's slack) and lasts T
seconds, or until it is stopped: by Ctrl+C, by a file NAME.stop in DIR, by `record.py --stop PID` (a named event
Local\\scm-rec-stop-PID), or when the engine stops. While it runs, NAME.status.json in DIR and PID.json in
%LOCALAPPDATA%\\soundcard-recorder hold its status, so that a gateway can find it."""
import argparse
import ctypes
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recorder.core import StreamRecorder  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone, StreamMapping, _text  # noqa: E402

REGISTRY = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "soundcard-recorder"
KERNEL32 = ctypes.WinDLL("kernel32", use_last_error=True) if os.name == "nt" else None
ENGINE_WIDE = L.MAX_STREAMS  # the event's stream number for events of the engine as a whole (events.h)


def stop_event(pid, create):
    """The named event that stops the recorder of process `pid` (manual reset)."""
    name = f"Local\\scm-rec-stop-{pid}"
    if KERNEL32 is None:
        return None
    if create:
        KERNEL32.CreateEventW.restype = ctypes.c_void_p
        return KERNEL32.CreateEventW(None, True, False, name)
    KERNEL32.OpenEventW.restype = ctypes.c_void_p
    return KERNEL32.OpenEventW(0x0002, False, name)  # EVENT_MODIFY_STATE


def signalled(handle):
    return handle is not None and KERNEL32.WaitForSingleObject(ctypes.c_void_p(handle), 0) == 0


def stream_info(slot, s):
    return {"slot": slot, "direction": "input" if int(s["direction"]) == 0 else "output",
            "device": _text(s["device_name"]), "share_mode": "exclusive" if int(s["share_mode"]) == 0 else "shared",
            "wait_mode": "event" if int(s["wait_mode"]) == 0 else "timer", "session": int(s["session"]),
            "generation": int(s["generation"]), "stream_mapping": _text(s["stream_mapping"])}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--streams", default="input",
                    help="input, output, filtered (the input after the input filter), or several, as input,output")
    ap.add_argument("--seconds", type=float, default=None, help="length; without it, until stopped")
    ap.add_argument("--pre", type=float, default=0.0, help="seconds before now to start from (within the ring)")
    ap.add_argument("--dir", default=str(Path.home() / "soundcard-recordings"))
    ap.add_argument("--name", default=None, help="base name (default: rec-YYYYmmdd-HHMMSS)")
    ap.add_argument("--queue-seconds", type=float, default=60.0, help="queue in RAM for disk stalls")
    ap.add_argument("--poll-ms", type=float, default=30.0)
    ap.add_argument("--stop", type=int, default=None, metavar="PID", help="stop the recorder of this process")
    a = ap.parse_args()

    if a.stop is not None:
        h = stop_event(a.stop, create=False)
        if not h:
            print(f"no recorder with process {a.stop}")
            return 1
        KERNEL32.SetEvent(ctypes.c_void_p(h))
        print(f"asked recorder {a.stop} to stop")
        return 0

    name = a.name or time.strftime("rec-%Y%m%d-%H%M%S")
    folder = Path(a.dir)
    folder.mkdir(parents=True, exist_ok=True)
    try:
        eng = Engine(f"recorder {name}"[:47]).connect()
    except EngineGone as e:
        print(f"no engine: {e}")
        return 1
    stop_h = stop_event(os.getpid(), create=True)
    REGISTRY.mkdir(parents=True, exist_ok=True)
    reg = REGISTRY / f"{os.getpid()}.json"
    stop_file = folder / f"{name}.stop"
    stop_file.unlink(missing_ok=True)  # a stop file left by an earlier recording of the same name
    recs = []
    try:
        st = None
        for _ in range(100):  # the state record is busy only while the engine rewrites it
            st = eng.state()
            if st is not None:
                break
            time.sleep(0.01)
        wanted = [w.strip() for w in a.streams.split(",") if w.strip()]
        for want in wanted:
            direction = {"input": 0, "output": 1, "filtered": 0}[want]
            slot = next((i for i in range(int(st["stream_count"])) if int(st["streams"][i]["in_use"]) and
                         int(st["streams"][i]["direction"]) == direction), None)
            if slot is None:
                print(f"the engine has no {want} stream")
                return 1
            if want == "filtered":  # the filtered stream beside the input's (interfaces.md, Section 20.2)
                name_f = _text(st["streams"][slot]["stream_mapping"]).replace("-str-", "-flt-", 1)
                try:
                    s = StreamMapping(name_f)
                except (OSError, ValueError):
                    print("the engine has no filtered input stream")
                    return 1
            else:
                s = eng.stream(slot)
            w = s.write_count()
            slack = s.capacity - s.largest_write - s.rate // 10  # keep a tenth of a second of margin
            pre = min(int(round(a.pre * s.rate)), max(0, slack), w)
            first = w - pre
            stop = first + int(round(a.seconds * s.rate)) if a.seconds is not None else None
            info = stream_info(slot, st["streams"][slot])
            if want == "filtered":
                info["stream_mapping"] = s.name
                info["filtered"] = True
            info["pre_seconds"] = pre / s.rate
            recs.append((slot, StreamRecorder(s, folder / f"{name}_{want}", first, stop, a.queue_seconds, info)))
        for _, r in recs:
            r.start()
        print(f"recording {', '.join(wanted)} to {folder / name}_*; stop with Ctrl+C, {stop_file.name}, or "
              f"record.py --stop {os.getpid()}", flush=True)
        ev_next = eng.event_count()
        t_status = 0.0
        how = None
        while any(not r.ended for _, r in recs):
            for _, r in recs:
                r.poll()
            now = time.monotonic()
            if now >= t_status:
                t_status = now + 1.0
                evs, ev_next = eng.events(ev_next)
                for slot, r in recs:
                    r.add_events([e for e in evs if e["stream"] in (slot, ENGINE_WIDE)])
                st = eng.state()
                for slot, r in recs:  # a reopened stream writes a new mapping: this recording's stream has ended
                    g = st["streams"][slot] if st is not None else None
                    if g is not None and not r.ended and (not int(g["in_use"]) or
                                                          int(g["generation"]) != r.info["generation"]):
                        r.poll()
                        r.finish("stream reopened")
                status = {"pid": os.getpid(), "name": name, "dir": str(folder),
                          "streams": [r.status() for _, r in recs]}
                for p in (folder / f"{name}.status.json", reg):
                    p.write_text(json.dumps(status, indent=1), encoding="utf-8")
                if stop_file.exists() or signalled(stop_h):
                    how = "stopped"
                elif not eng.alive():
                    how = "engine stopped"
                if how:
                    for _, r in recs:
                        r.poll()
                        r.finish(how)
            time.sleep(a.poll_ms / 1000.0)
    except KeyboardInterrupt:
        for _, r in recs:
            r.finish("stopped")
    finally:
        for _, r in recs:
            r.wait(30)
        status = {"pid": os.getpid(), "name": name, "dir": str(folder), "streams": [r.status() for _, r in recs]}
        (folder / f"{name}.status.json").write_text(json.dumps(status, indent=1), encoding="utf-8")
        for slot, r in recs:
            print(f"{r.base.name}: {r.status()}")
        for p in (reg, stop_file):
            p.unlink(missing_ok=True)
        eng.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
