"""Shows the engine console's detail lines for refused and adjusted commands: starts the engine with the input only (no
output stream, nothing played), sends a few commands that are refused or clamped, and prints the console lines that
follow each command (the reply, and the "requested", "clipped" or "adjusted" detail). Refuses to start while another
engine runs, and stops only the engine it started.

    python engine_refusal_log_diagnostic.py <repository root> [engine folder]"""
import subprocess
import sys
import tempfile
import time
from pathlib import Path

root = Path(sys.argv[1])
sys.path.insert(0, str(root / "frontend"))
from scm_client import layout as L  # noqa: E402
from scm_client import lockin as LK  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402

try:
    Engine("refusal-probe").connect().close()
    print("an engine is already running; not started")
    sys.exit(2)
except (EngineGone, FileNotFoundError, ValueError, OSError):
    pass

if len(sys.argv) > 2:
    bindir = Path(sys.argv[2])
else:
    sys.path.insert(0, str(root / "frontend" / "checks"))
    from end_to_end_check import engine_bin  # noqa: E402
    bindir = engine_bin()
log = Path(tempfile.mkdtemp(prefix="scm-refusal-log-")) / "engine.txt"
eng = subprocess.Popen([str(bindir / "engine.exe"), "--capture-shared", "--no-render"], stdout=open(log, "w"),
                       stderr=subprocess.STDOUT)
try:
    t0 = time.monotonic()
    while True:
        try:
            e = Engine("refusal-diagnostic")
            e.connect()
            break
        except EngineGone:
            if eng.poll() is not None or time.monotonic() - t0 > 10:
                raise RuntimeError("the engine did not start")
            time.sleep(0.2)
    time.sleep(1.0)
    cases = [
        ("scope: trigger channel 5 of a two-channel input", L.CMD_SCOPE_SET, 0, (0.01, 0.1, 0.0, 0.0, 0.0, 0.0, 0, 0),
         (0, 5, 1000, 0)),
        ("scope: trigger position 1.5, clamped", L.CMD_SCOPE_SET, 0, (0.01, 1.5, 0.0, -0.1, 0.0, 0.0, 0, 0),
         (2 << 16, 0, 1000, 0)),
        ("spectrum: overlap 0.95", L.CMD_SPECTRUM_SET, 0, (0.95, 0.1), (8192, 1, 0, 0)),
        ("demodulator: time constant 0", LK.CMD_LOCKIN_SET, 0, (1000.0, 0.0, 0.0, 100.0, 1.0),
         (0, 1, 1 + 256 * 4, -1)),
        ("demodulator: an output rate of 130 Sa/s, not a divisor of the sample rate", LK.CMD_LOCKIN_SET, 0,
         (1000.0, 0.0, 0.05, 130.0, 1.0),
         (0, 1, 1 + 256 * 4, -1)),
        ("statistics window 1e9 s", LK.CMD_LOCKIN_STATS, 0, (1e9,), (0,)),
    ]
    for title, code, target, args, iargs in cases:
        n0 = len(log.read_text(encoding="utf-8", errors="replace").splitlines())
        r = e.command(code, target=target, args=args, iargs=iargs)
        time.sleep(0.3)
        lines = log.read_text(encoding="utf-8", errors="replace").splitlines()[n0:]
        print(f"{title}: reply {r['reply']!r}")
        for line in lines:
            if "cmd " in line or "requested" in line or "clipped" in line or "adjusted" in line:
                print("   ", line)
    e.command(L.CMD_SHUTDOWN)
    e.close()
    eng.wait(10)
finally:
    if eng.poll() is None:
        eng.kill()
