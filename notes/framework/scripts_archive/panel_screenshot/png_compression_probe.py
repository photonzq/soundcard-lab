"""How the browser compresses the picture of a plot panel (frontend/web/capture.js; framework_plan.md, Section 170):
in a headless Edge, with capture_check.py's served pages and stand-in data, the main page's scope (one 2D canvas) and
spectrogram (2D) are taken by ScmCapture.take at densities 1 and 2, and the PNG bytes the browser made
(canvas.toDataURL("image/png"), the encoder that toBlob, Save picture and Copy picture use) are kept as they are. For
each PNG it prints the image's size and colour type, the bytes of pixel data raw and in the IDAT chunks, the zlib
header's compression level class (RFC 1950, Section 2.2, FLEVEL: 0 fastest, 1 fast, 2 default, 3 maximum), the PNG
row filters used (PNG specification, Section 9.2: 0 None, 1 Sub, 2 Up, 3 Average, 4 Paeth), and the size Pillow
reaches with the same pixels at zlib level 9 with its optimize search, as a measure of what is left to gain.

usage: python -I png_compression_probe.py OUT_FOLDER
"""
import asyncio
import base64
import collections
import io
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path

from aiohttp import ClientSession, web
from PIL import Image

HERE = Path(__file__).resolve().parent
CHECKS = HERE.parents[3] / "frontend" / "checks"
sys.path.insert(0, str(CHECKS))
import capture_check as cc  # noqa: E402
zr, sg = cc.zr, cc.sg

SHOTS = [("scope", "scopePlot.canvas"), ("spectrogram", "sgramPlot.canvas")]


def chunks(png):
    i, out = 8, []
    while i < len(png):
        n, = struct.unpack(">I", png[i:i + 4])
        out.append((png[i + 4:i + 8].decode("ascii"), png[i + 8:i + 8 + n]))
        i += 12 + n
    return out


def analyse(name, png):
    cs = chunks(png)
    w, h, depth, ctype = struct.unpack(">IIBB", cs[0][1][:10])
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    data = b"".join(d for t, d in cs if t == "IDAT")
    raw = zlib.decompress(data)
    stride = 1 + w * channels * depth // 8
    filters = collections.Counter(raw[r * stride] for r in range(h))
    flevel = data[1] >> 6
    pixels = Image.open(io.BytesIO(png))
    best = io.BytesIO()
    pixels.save(best, "PNG", compress_level=9, optimize=True)
    print(f"{name}: {w} x {h}, colour type {ctype} ({channels} channels, {depth} bits), file {len(png)} bytes")
    print(f"  pixel data raw {len(raw)} bytes, deflated {len(data)} bytes in {sum(t == 'IDAT' for t, _ in cs)} IDAT"
          f" chunks: {len(raw) / len(data):.1f} : 1; zlib FLEVEL {flevel}; chunks {[t for t, _ in cs]}")
    print(f"  row filters {dict(sorted(filters.items()))}; Pillow, level 9 and optimize: {best.tell()} bytes"
          f" ({100 * (1 - best.tell() / len(png)):.1f} % smaller)")


async def run(out):
    uploads = Path(tempfile.mkdtemp(prefix="scm-png-up-"))
    port, cdp_port = zr.free_port(8871), zr.free_port(9331)
    runner = web.AppRunner(cc.pages_app(uploads))
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    base = f"http://127.0.0.1:{port}"
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1400,900", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        async with ClientSession() as session:
            t0 = time.monotonic()
            while True:
                try:
                    targets = await (await session.get(f"http://127.0.0.1:{cdp_port}/json/list")).json()
                    page = next(t for t in targets if t.get("type") == "page")
                    break
                except (OSError, StopIteration, ValueError):
                    if time.monotonic() - t0 > 20:
                        raise
                    await asyncio.sleep(0.3)
            ws = await session.ws_connect(page["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
            cdp = zr.Cdp(ws)
            task = asyncio.create_task(cdp.pump())
            for method in ("Runtime.enable", "Page.enable"):
                await cdp.call(method)
            print("browser:", (await cdp.call("Browser.getVersion")).get("product"))
            for density in (1, 2):
                await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=900,
                               deviceScaleFactor=density, mobile=False)
                await zr.open_page(cdp, base, "/", cc.READY)
                await cdp.js(sg.SETUP)
                await sg.set_gl(cdp, "2d")
                await sg.fill_steady(cdp)
                for name, canvas in SHOTS:
                    g = await cdp.js(cc.RECT.format(canvas=canvas))
                    pic = await cc.picture(cdp, canvas, g["l"] / 2, g["t"] + g["ph"] / 2)
                    png = base64.b64decode(pic["url"].split(",", 1)[1])
                    stem = f"{name}_density{density}"
                    (out / f"{stem}.png").write_bytes(png)
                    analyse(stem, png)
            task.cancel()
            await ws.close()
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        shutil.rmtree(profile, ignore_errors=True)
        shutil.rmtree(uploads, ignore_errors=True)
        await runner.cleanup()


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    asyncio.run(run(out))


main()
