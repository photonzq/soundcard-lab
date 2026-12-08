import os
import subprocess
import sys
import time

sys.path.insert(0, r"frontend")
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine  # noqa: E402
from scm_client.results import ResultsMapping  # noqa: E402

bindir = os.environ["SCM_ENGINE_BIN"]
eng = subprocess.Popen([bindir + r"\engine.exe", "--capture-shared", "--no-render"], stdout=subprocess.DEVNULL)
try:
    for _ in range(50):
        try:
            e = Engine("dbg").connect()
            if e.pid == eng.pid:
                break
            e.close()
        except Exception:
            pass
        time.sleep(0.2)
    st = e.state()
    name = bytes(st["results_mapping"]).split(b"\0")[0].decode()
    print("results mapping", name)
    res = ResultsMapping(name)
    print("slots", res.slots)
    r = e.command(L.CMD_SPECTRUM_SET, args=(0.5, 1 / 30), iargs=(8192, 3, 0, 0))
    print("set", r)
    time.sleep(1.0)
    x = res.read("spectrum")
    print("before hold: number", x.number, "segments", x.segments, "flags", x.flags)
    r = e.command(L.CMD_SPECTRUM_HOLD, iargs=(1,))
    print("hold", r)
    time.sleep(0.3)
    x2 = res.read("spectrum")
    print("after hold: number", x2.number, "segments", x2.segments, "flags", x2.flags)
    time.sleep(1.0)
    x3 = res.read("spectrum")
    print("1 s later: number", x3.number, "segments", x3.segments, "flags", x3.flags)
    r = e.command(L.CMD_SPECTRUM_HOLD, iargs=(0,))
    time.sleep(0.5)
    x4 = res.read("spectrum")
    print("continued: number", x4.number, "segments", x4.segments, "flags", x4.flags)
    e.command(L.CMD_SHUTDOWN)
    e.close()
finally:
    try:
        eng.wait(5)
    except Exception:
        eng.terminate()
