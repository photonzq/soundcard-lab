"""One-off diagnostic for the duplex mode (framework_plan.md, Section 110.12): start the engine with --duplex (or without,
with --no-duplex) in exclusive event-driven mode on the default endpoints, reopen the input N times, three seconds
apart, then the output once, and print the engine's per-second input warnings and its duplex lines.

    python diag_input_reopens.py ENGINE_DIR [--no-duplex] [--reopens 3]"""
import argparse
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("engine_dir")
ap.add_argument("repo")
ap.add_argument("--no-duplex", action="store_true")
ap.add_argument("--reopens", type=int, default=3)
a = ap.parse_args()
sys.path.insert(0, str(Path(a.repo) / "frontend"))
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402

log = Path(tempfile.mkdtemp(prefix="duplex-diag-")) / "engine.log"
cmd = [str(Path(a.engine_dir) / "engine.exe"), "--event", "--capture-exclusive", "--render-exclusive"] + \
    ([] if a.no_duplex else ["--duplex"])
f = open(log, "w")
p = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT)
time.sleep(3.0)
e = Engine("duplex-diag")
for _ in range(50):
    try:
        e.connect()
        break
    except (EngineGone, FileNotFoundError, OSError):
        time.sleep(0.1)
try:
    time.sleep(3.0)
    for k in range(a.reopens):
        r = e.command(L.CMD_INPUT_REOPEN, iargs=[L.INPUT_EXCLUSIVE], timeout=10.0)
        print(f"input reopen {k + 1}: {r['result_code']} {r.get('reply', '')}")
        time.sleep(3.0)
    r = e.command(L.CMD_OUTPUT_REOPEN, iargs=[L.OUTPUT_EXCLUSIVE], timeout=10.0)
    print(f"output reopen: {r['result_code']} {r.get('reply', '')}")
    time.sleep(3.0)
finally:
    if e.pid == p.pid:
        e.command(L.CMD_SHUTDOWN)
    e.close()
    p.wait(15)
    f.close()
for ln in log.read_text(errors="replace").splitlines():
    if "warnings" in ln or "duplex" in ln or "cmd " in ln:
        print(ln)
