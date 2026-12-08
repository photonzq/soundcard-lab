import asyncio
import json
import os
import subprocess
import sys
import time

from aiohttp import ClientSession, WSMsgType

FRONTEND = r"frontend"
sys.path.insert(0, FRONTEND)
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine  # noqa: E402

bindir = os.environ["SCM_ENGINE_BIN"]
eng = subprocess.Popen([bindir + r"\engine.exe", "--capture-shared", "--no-render"], stdout=subprocess.DEVNULL)
log = open(os.path.join(os.environ["TEMP"], "dbg_gateway.txt"), "w")
gw = None


async def main():
    async with ClientSession() as http:
        for _ in range(50):
            try:
                ws = await http.ws_connect("http://127.0.0.1:8767/ws")
                break
            except OSError:
                await asyncio.sleep(0.2)
        last = {}

        async def pump():
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    m = json.loads(msg.data)
                    last[m["type"]] = m

        task = asyncio.create_task(pump())
        await asyncio.sleep(2.0)
        await ws.send_str(json.dumps({"type": "spectrum", "average": "linear", "length_by": "unbounded",
                                      "action": "restart"}))
        await asyncio.sleep(1.5)
        r = last.get("readout", {})
        print("before stop:", {k: r.get(k) for k in ("segments", "target", "complete", "hold", "source")})
        await ws.send_str(json.dumps({"type": "spectrum", "action": "stop"}))
        await asyncio.sleep(1.0)
        r = last.get("readout", {})
        print("after stop:", {k: r.get(k) for k in ("segments", "target", "complete", "hold", "source")})
        s = last.get("state", {}).get("spectrum", {})
        print("state spectrum:", s)
        task.cancel()
        await ws.close()


try:
    for _ in range(50):
        try:
            e = Engine("dbg").connect()
            ok = e.pid == eng.pid
            e.close()
            if ok:
                break
        except Exception:
            pass
        time.sleep(0.2)
    gw = subprocess.Popen([sys.executable, FRONTEND + r"\gateway.py", "--port", "8767"], stdout=log,
                          stderr=subprocess.STDOUT)
    asyncio.run(main())
finally:
    if gw:
        gw.terminate()
        gw.wait(5)
    try:
        e = Engine("dbg2").connect()
        e.command(L.CMD_SHUTDOWN)
        e.close()
        eng.wait(5)
    except Exception:
        eng.terminate()
    log.close()
    print(open(os.path.join(os.environ["TEMP"], "dbg_gateway.txt")).read()[-3000:])
