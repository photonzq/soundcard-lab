"""What a recording does when a file reaches its file system's size limit (Linux; framework_plan.md, Section 41.6).

A FAT32 drive refuses to grow a file past 4 GiB - 1 byte: the write fails with EFBIG, "File too large". This check
gives one recorder the same refusal at a few megabytes: the kernel's file-size limit (RLIMIT_FSIZE) with its signal
(SIGXFSZ) ignored, so that a write past the limit fails with EFBIG as on FAT32 instead of ending the process. Meanwhile
a second recorder runs without a limit. Then it checks, one line each (value, reference, error, tolerance):

- the limited recorder: both streams end with `write error` and the system's text, the process exits by itself, its
  sidecars are complete JSON with the frames written, and its sample files hold those frames (plus at most the part
  of the chunk that failed); its export to WAV still works;
- the other recorder: completes its length with no frame missed;
- the engine and the gateway: still running, the gateway still answering and listing both recordings with their ends.

    python limit_check.py [--limit-bytes 8000000] [--seconds 40] [--port 8765]

Starts the engine and the gateway from the Linux preset builds and stops them at the end; needs Python 3 with aiohttp.
The recordings are deleted at the end."""
import argparse
import asyncio
import json
import os
import resource
import signal
import subprocess
import sys
import time
from pathlib import Path

HOME = Path.home()
ENGINE = HOME / "soundcard-engine-build/linux-release/engine"
GATEWAY = HOME / "soundcard-gateway-build/linux-release/gateway"
RECORDER = HOME / "soundcard-gateway-build/linux-release/recorder"
REPO = HOME / "scm-linux"
FOLDER = HOME / "soundcard-recordings"
failed = 0


def check(name, value, ref, tol=0):
    global failed
    err = abs(value - ref) if isinstance(value, (int, float)) and isinstance(ref, (int, float)) else (
        0 if value == ref else 1)
    ok = err <= tol
    failed += 0 if ok else 1
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value}, reference {ref}, error {err:.6g}, tolerance {tol}",
          flush=True)


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def limited(limit):
    def pre():
        signal.signal(signal.SIGXFSZ, signal.SIG_IGN)  # survives exec: a write past the limit then fails with EFBIG
        resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit))
        os.setsid()
    return pre


async def gateway_state(port, want=lambda m: True):
    """The newest state with the record field for which want() holds (within 15 s), and GET /api/files."""
    from aiohttp import ClientSession, WSMsgType
    async with ClientSession() as http:
        # no cap on a message's size, as in a browser: a new page gets the scope's persistence picture, megabytes
        ws = await http.ws_connect(f"http://127.0.0.1:{port}/ws", max_msg_size=0)
        try:
            t0, last = time.monotonic(), None
            while time.monotonic() - t0 < 15:
                msg = await ws.receive(timeout=15)
                if msg.type == WSMsgType.TEXT:
                    m = json.loads(msg.data)
                    if m.get("type") == "state" and "record" in m:
                        last = m
                        if want(m):
                            break
                elif msg.type in (WSMsgType.CLOSE, WSMsgType.CLOSED, WSMsgType.ERROR):
                    raise ConnectionError(f"the page's connection ended ({msg.type!r}, {ws.exception()!r}, "
                                          f"{msg.data!r})")
            if last is None:
                raise TimeoutError("no state with the record field")
            async with http.get(f"http://127.0.0.1:{port}/api/files") as r:
                listing = (r.status, await r.json(content_type=None))
            return last, listing
        finally:
            await ws.close()


async def tone(port, on):
    from aiohttp import ClientSession
    async with ClientSession() as http:
        ws = await http.ws_connect(f"http://127.0.0.1:{port}/ws")
        await ws.send_str(json.dumps({"type": "tone", "index": 0, "on": on, "freq_hz": 997.0, "dbfs": -60.0,
                                      "channels": 1}))
        await asyncio.sleep(0.5)
        await ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit-bytes", type=int, default=8_000_003)  # not a whole number of 8-byte frames, as FAT32's
    ap.add_argument("--seconds", type=float, default=40.0)
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    for p in ("engine", "gateway", "recorder"):
        if subprocess.run(["pgrep", "-x", p], capture_output=True).returncode == 0:
            sys.exit(f"a {p} runs already: the check needs the machine to itself")
    log = Path("/tmp/scm-limit-check")
    log.mkdir(exist_ok=True)
    stamp = time.strftime("%H%M%S")
    name_a, name_b = f"limit-check-a-{stamp}", f"limit-check-b-{stamp}"
    engine = subprocess.Popen([str(ENGINE)], stdout=open(log / "engine.log", "w"), stderr=subprocess.STDOUT,
                              stdin=subprocess.DEVNULL, start_new_session=True)
    time.sleep(2.0)
    gateway = subprocess.Popen([str(GATEWAY), "--local-only", "--port", str(a.port), "--web", str(REPO / "frontend/web")],
                               stdout=open(log / "gateway.log", "w"), stderr=subprocess.STDOUT,
                               stdin=subprocess.DEVNULL, start_new_session=True)
    try:
        asyncio.run(gateway_state(a.port))
        asyncio.run(tone(a.port, True))
        print(f"recorder A: input and output, no length, files limited to {a.limit_bytes} bytes (EFBIG past it)")
        rec_a = subprocess.Popen([str(RECORDER), "--streams", "input,output", "--dir", str(FOLDER), "--name", name_a],
                                 stdout=open(log / "a.log", "w"), stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                 preexec_fn=limited(a.limit_bytes))
        print(f"recorder B: input, {a.seconds:g} s, no limit")
        rec_b = subprocess.Popen([str(RECORDER), "--streams", "input", "--seconds", str(a.seconds), "--dir",
                                  str(FOLDER), "--name", name_b], stdout=open(log / "b.log", "w"),
                                 stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
        t0 = time.monotonic()
        rc_a = rc_b = None
        while time.monotonic() - t0 < a.seconds + 30 and (rc_a is None or rc_b is None):
            rc_a, rc_b = rec_a.poll(), rec_b.poll()
            time.sleep(0.5)
        t_a = None
        print(f"after {time.monotonic() - t0:.1f} s: recorder A exit code {rc_a}, recorder B exit code {rc_b}")
        check("recorder A ended by itself (1 = yes)", int(rc_a is not None), 1)
        check("recorder B ended by itself (1 = yes)", int(rc_b is not None), 1)

        print("the limited recorder's files")
        for s in ("input", "output"):
            side = json.loads((FOLDER / f"{name_a}_{s}.json").read_text())
            fb = side["channels"] * 4
            size = (FOLDER / side["files"]["samples"]).stat().st_size
            bsize = (FOLDER / side["files"]["blocks"]).stat().st_size
            print(f"  {s}: ended {side.get('ended')!r}, error {side.get('error')!r}, frames {side.get('frames')}, "
                  f"sample file {size} B, blocks file {bsize} B")
            check(f"A {s}: sidecar's phase (1 = ended)", int(side.get("phase") == "ended"), 1)
            check(f"A {s}: ended (1 = write error)", int(side.get("ended") == "write error"), 1)
            check(f"A {s}: error names EFBIG (1 = 'File too large')",
                  int("File too large" in (side.get("error") or "")), 1)
            check(f"A {s}: frames_missed", side.get("frames_missed"), 0)
            check(f"A {s}: sample file at most the limit (1 = yes)", int(size <= a.limit_bytes), 1)
            check(f"A {s}: sample file's bytes against the sidecar's frames times {fb}", size, side["frames"] * fb)
            check(f"A {s}: sample file a whole number of frames (bytes left over)", size % fb, 0)
            check(f"A {s}: last_index - first_index against frames", side["last_index"] - side["first_index"],
                  side["frames"])
            out = subprocess.run([str(RECORDER), "--export", str(FOLDER / f"{name_a}_{s}.json"), "--format", "auto"],
                                 capture_output=True, text=True)
            check(f"A {s}: export to WAV (exit code)", out.returncode, 0)
            said = (out.stdout + out.stderr).strip()
            print(f"  info A {s}: export said: {said[-200:]}")
            check(f"A {s}: export's frames against the sidecar's (1 = equal)",
                  int(f"({side['frames']} frames)" in said.replace("wav, ", "")), 1)

        print("the other recorder")
        side = json.loads((FOLDER / f"{name_b}_input.json").read_text())
        fs = side["sample_rate"]
        check("B input: ended (1 = complete)", int(side.get("ended") == "complete"), 1)
        check("B input: frames", side["frames"], int(round(a.seconds * fs)))
        check("B input: frames_missed", side["frames_missed"], 0)

        print("the engine and the gateway")
        check("engine still running (1 = yes)", int(alive(engine.pid)), 1)
        check("gateway still running (1 = yes)", int(alive(gateway.pid)), 1)
        names_ab = (name_a, name_b)
        state, (st, listing) = asyncio.run(gateway_state(a.port, lambda m: sum(
            1 for f in m["record"].get("finished", []) if f.get("name") in names_ab) >= 3))
        check("gateway: GET /api/files status", st, 200)
        names = {r.get("name") for r in listing.get("recordings", [])}
        check("gateway: both recordings listed (count)", len(names & {name_a, name_b}), 2)
        fin = [f for f in state["record"].get("finished", []) if f.get("name") in (name_a, name_b)]
        ends = sorted(f"{f.get('name')[:14]}/{f.get('stream')}: {f.get('ended')}" for f in fin)
        print(f"  info the Record panel's finished list: {ends}")
        check("Record panel: A's two streams shown as write error",
              sum(1 for f in fin if f.get("name") == name_a and f.get("ended") == "write error"), 2)
        check("Record panel: B shown as complete",
              sum(1 for f in fin if f.get("name") == name_b and f.get("ended") == "complete"), 1)
    finally:
        try:
            asyncio.run(tone(a.port, False))
        except Exception:
            pass
        for p in (gateway, engine):
            if alive(p.pid):
                os.kill(p.pid, signal.SIGINT)
                t = time.monotonic()
                while alive(p.pid) and time.monotonic() - t < 15:
                    time.sleep(0.2)
                if alive(p.pid):
                    os.kill(p.pid, signal.SIGKILL)
        for f in FOLDER.glob(f"limit-check-*-{stamp}*"):
            f.unlink()
        print("engine and gateway stopped; the check's recordings deleted")
    print(f"{failed} checks failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
