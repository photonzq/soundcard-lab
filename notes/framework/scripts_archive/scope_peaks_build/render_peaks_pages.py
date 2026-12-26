"""Screenshots, for a look by eye, of what framework_plan.md Section 155.11 added to the pages: the Meters page with its
popup Peaks from open (and, in a narrower window, shut), a Peak panel showing OVER and the readings named True ...,
and the main page's scope drawing a
9.6 kHz tone at 48 kHz over 1 ms with Draw at Auto and at Lines. No engine and no gateway run: a static copy of the
pages is served from a temporary folder by Python's HTTP server on a free port of 127.0.0.1, and a script added to the
copies feeds them the setting, a meters message every 200 ms (through a stand-in connection, open) and a scope
frame with frames beyond its span, as the gateway would. A
headless Microsoft Edge with a fresh profile in the temporary folder takes each screenshot; the folder is deleted.

    python render_peaks_pages.py <repository root> <output folder>
"""
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT, OUT = Path(sys.argv[1]), Path(sys.argv[2])
WEB = ROOT / "frontend" / "web"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")

METERS_SCRIPT = """<script>
setTimeout(() => {
    addPanel({reading: "peak", ch: 0, unit: "FS", digits: 4, history: false});
    addPanel({reading: "crest", ch: 0, unit: "ratio", digits: 3, history: false});
    setPeaks("oversample");
    const levels = {zf: -1.6, zs: -1.6, af: -1.7, as: -1.7, cf: -1.6, cs: -1.6, zeq: -1.6, aeq: -1.7, ceq: -1.6,
                    zfmax: -1.5, afmax: -1.6, cfmax: -1.5};
    const msg = {type: "meters", first_index: 0, end_index: 4800, sample_rate: 48000, interval_s: 0.1,
                 peaks: "oversample", channels: [{rms: 0.8485, mean: 0, ac_rms: 0.8485, peak: 1.1998, max: 1.1998,
                 min: -1.1998, pkpk: 2.3995, crest: 1.414, peak_hold: 1.1998, max_hold: 1.1998, min_hold: -1.1998,
                 leq_seconds: 12.3, interval_s: 0.1, levels, valid: true, break: false, clipped: false, over: true,
                 harmonics: null}]};
    // a stand-in for the gateway's connection, open, and a meters message every 200 ms, so that the page counts the
    // meters as live whatever its reconnection does meanwhile
    const feed = () => { ws = {readyState: WebSocket.OPEN, send: () => true, close() {}}; showMeters(msg); };
    feed();
    setInterval(feed, 200);
    if (new URLSearchParams(location.search).get("popup") !== "0") document.getElementById("mt-peaks-gear").click();
}, 300);
</script>
"""

SCOPE_SCRIPT = """<script>
setTimeout(() => {
    const draw = new URLSearchParams(location.search).get("draw") || "auto";
    document.getElementById("sdraw").value = draw;
    document.getElementById("span").value = "0.001";
    const fs = 48000, n = 48, m = 20, all = n + 2 * m, x0 = -parseFloat(document.getElementById("tpos").value) * 0.001;
    const buf = new ArrayBuffer(32 + 4 * all), dv = new DataView(buf);
    dv.setUint32(0, 1, true); dv.setUint32(4, 1, true); dv.setUint32(8, all, true);
    dv.setUint32(12, ((1 << 20) | (m << 24)) >>> 0, true); dv.setFloat64(16, x0, true); dv.setFloat64(24, 1 / fs, true);
    const v = new Float32Array(buf, 32);
    for (let i = 0; i < all; i++) v[i] = 0.8 * Math.sin(2 * Math.PI * 9600 * (x0 + (i - m) / fs) + 0.4);
    scopeFrame = parseFrame(buf);
    requestDraw("scope");
}, 300);
</script>
"""


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def page_copy(src, dst, script):
    text = src.read_text(encoding="utf-8")
    if text.count("</body>") != 1:
        sys.exit(f"{src.name}: no single </body>")
    dst.write_text(text.replace("</body>", script + "</body>"), encoding="utf-8")


OUT.mkdir(parents=True, exist_ok=True)
tmp = Path(tempfile.mkdtemp(prefix="peaks_render_"))
server = None
try:
    shutil.copytree(WEB, tmp / "site" / "static")
    page_copy(WEB / "meters.html", tmp / "site" / "meters.html", METERS_SCRIPT)
    page_copy(WEB / "index.html", tmp / "site" / "index.html", SCOPE_SCRIPT)
    port = free_port()
    server = subprocess.Popen([sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1", "--directory",
                               str(tmp / "site")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.0)
    shots = [("meters_peaks_popup.png", "meters.html", "1500,900"),
             ("meters_peaks_narrow.png", "meters.html?popup=0", "1000,700"),
             ("scope_auto_1ms.png", "index.html?draw=auto", "1500,1000"),
             ("scope_lines_1ms.png", "index.html?draw=lines", "1500,1000")]
    for name, page, size in shots:
        profile = tmp / ("profile_" + name)
        subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars",
                        f"--user-data-dir={profile}", f"--window-size={size}", "--virtual-time-budget=4000",
                        f"--screenshot={OUT / name}", f"http://127.0.0.1:{port}/{page}"],
                       timeout=120, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"{name}: {'written' if (OUT / name).exists() else 'missing'}")
finally:
    if server is not None:
        server.terminate()
        server.wait(timeout=10)
    shutil.rmtree(tmp, ignore_errors=True)
