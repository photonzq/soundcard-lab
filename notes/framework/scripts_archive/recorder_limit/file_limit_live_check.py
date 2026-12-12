"""Live check of the Record panel's file-size limit (interfaces.md, Section 15.5) through a running gateway: for a folder
on a FAT file system and one on a file system without that limit, the state's estimate (file_limit_bytes, file_system,
each stream's file_seconds and wav_seconds), and, on the FAT folder, that a recording of 3.5 h is refused with the
file system named and no folder made. Starts no recording that could run. Each check prints its value, reference,
error and tolerance.

    python file_limit_live_check.py --port 8793 --fat-dir G:/scm-fl-check --plain-dir C:/Users/me/scm-fl-check

The engine and the gateway must run (any port); the folders need not exist (the nearest existing parent decides).
--fat-dir on Linux: a folder under a vfat mount such as /boot/efi."""
import argparse
import asyncio
import json
import os
import sys
import time

failed = 0


def check(name, value, ref, tol=0):
    global failed
    err = abs(value - ref) if isinstance(value, (int, float)) and isinstance(ref, (int, float)) else (
        0 if value == ref else 1)
    ok = err <= tol
    failed += 0 if ok else 1
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value}, reference {ref}, error {err:.6g}, tolerance {tol}",
          flush=True)


async def run(a):
    from aiohttp import ClientSession, WSMsgType
    async with ClientSession() as http:
        ws = await http.ws_connect(f"http://127.0.0.1:{a.port}/ws", max_msg_size=0)
        state = {"s": None}

        async def pump():
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    m = json.loads(msg.data)
                    if m.get("type") == "state" and "record" in m:
                        state["s"] = m

        task = asyncio.create_task(pump())

        async def wait(cond, what, timeout=10):
            t0 = time.monotonic()
            while not (state["s"] and cond(state["s"]["record"])):
                if time.monotonic() - t0 > timeout:
                    raise TimeoutError(what)
                await asyncio.sleep(0.1)
            return state["s"]["record"]

        async def settings(folder, seconds):
            await ws.send_str(json.dumps({"type": "record", "streams": "input", "seconds": seconds, "pre": 0,
                                          "dir": folder, "limit_gb": None, "export": "none"}))
            # the estimate follows the folder once the gateway's scan has listed it (every 0.5 s)
            return await wait(lambda r: r["settings"].get("dir") == folder and r["estimate"].get("bytes_per_s")
                              and "file_limit_bytes" in r["estimate"] and r["estimate"].get("free_bytes") is not None,
                              f"the estimate for {folder}")

        try:
            r = await settings(a.plain_dir, None)
            e = r["estimate"]
            s = e["streams"]["input"]
            print(f"{a.plain_dir}: file system {e.get('file_system')!r}, limit {e.get('file_limit_bytes')}, "
                  f"input {s['rate']} Hz x {s['channels']}")
            check("plain folder: no file-size limit (1 = null)", int(e["file_limit_bytes"] is None), 1)
            check("plain folder: the input's file_seconds (1 = null)", int(s.get("file_seconds") is None), 1)
            wav_ref = ((2 ** 32 - 1 - 50) // (4 * s["channels"])) / s["rate"]
            check("plain folder: the input's wav_seconds against (2^32 - 1 - 50) / (4 n) / f_s (s)", s["wav_seconds"],
                  wav_ref, 1e-6)

            r = await settings(a.fat_dir, None)
            e = r["estimate"]
            s = e["streams"]["input"]
            print(f"{a.fat_dir}: file system {e.get('file_system')!r}, limit {e.get('file_limit_bytes')}")
            check("FAT folder: file_limit_bytes (2^32 - 1)", e["file_limit_bytes"], 2 ** 32 - 1)
            if a.fs_name:
                check(f"FAT folder: file_system (1 = {a.fs_name!r})", int(e.get("file_system") == a.fs_name), 1)
            ref = ((2 ** 32 - 1) // (4 * s["channels"])) / s["rate"]
            check("FAT folder: the input's file_seconds against (2^32 - 1) / (4 n) / f_s (s)", s["file_seconds"], ref,
                  1e-6)

            name = time.strftime("fl-check-%H%M%S")
            await settings(a.fat_dir, 12600)
            await ws.send_str(json.dumps({"type": "record", "streams": "input", "seconds": 12600, "pre": 0,
                                          "dir": a.fat_dir, "limit_gb": None, "export": "none", "action": "start",
                                          "name": name}))
            r = await wait(lambda r: r.get("message") and name in r["message"], "the reply to Record")
            print(f"  reply ({r.get('level')}): {r['message']}")
            check("FAT folder, 3.5 h: refused (1 = level error)", int(r.get("level") == "error"), 1)
            check("FAT folder, 3.5 h: the reply names the file system's limit (1 = yes)",
                  int("stops a file at 4.29 GB" in r["message"] and "Set a shorter length" in r["message"]), 1)
            check("FAT folder, 3.5 h: nothing started (recorders of that name running)",
                  sum(1 for x in r.get("running", []) if x.get("name") == name), 0)
            check("FAT folder, 3.5 h: no folder made (1 = absent)", int(not os.path.exists(a.fat_dir)), 1)
        finally:
            await ws.send_str(json.dumps({"type": "record", "streams": "input", "seconds": None, "pre": 0,
                                          "dir": "", "limit_gb": None, "export": "none"}))
            await asyncio.sleep(0.5)
            task.cancel()
            await ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8793)
    ap.add_argument("--fat-dir", required=True)
    ap.add_argument("--plain-dir", required=True)
    ap.add_argument("--fs-name", default="", help="the file system name the FAT folder should report")
    a = ap.parse_args()
    asyncio.run(run(a))
    print(f"{failed} checks failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
