"""Live diagnostic of file playback (plan Section 48.2): starts the engine and the gateway as stream_live_check.py does,
plays a two-channel float32 tone file with its second channel on a new row, and prints the output ring's first frames
beside the file's, where each of a few output frames lies in the file, the rows' stream fields and the engine log's end.
It found the second row taking the leading row's slot (the check sends no generator_rows "add") and the poll switching
the second row off; both are fixed in generator.cpp.
Run:  python stream_live_diagnostic.py <repository root> <engine.exe> <gateway.exe> [port]
"""
import asyncio
import json
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

REPO, ENG, GW = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
PORT = int(sys.argv[4]) if len(sys.argv) > 4 else 8787
sys.path.insert(0, str(REPO / "frontend" / "checks"))
sys.path.insert(0, str(REPO / "frontend"))
import stream_live_check as S  # noqa: E402
from aiohttp import ClientSession  # noqa: E402


async def main():
    tmp = Path(tempfile.mkdtemp(prefix="scm-stream-diag-"))
    data = tmp / "data"
    data.mkdir()
    e, eng, gw, logs = await S.start_processes(tmp, ENG, GW, PORT)
    try:
        async with ClientSession() as sess:
            page = await S.connect_page(sess, f"http://127.0.0.1:{PORT}")
            fs = int(page.state["output"]["rate"])
            tap = S.OutputTap(e, int(page.state["output"]["slot"]))
            await S.set_folder(page, data)
            p = data / "a.wav"
            S.write_float_wav(p, fs, 2, 10 * fs, S.tones([997.0137, 1499.0293], [0.3, 0.7], 10 ** (-15 / 20), fs))
            a = S.wav_frames(p, 2)
            print("sources on before:", [k for k, s in enumerate(page.state["sources"]) if s["on"]],
                  "tone", page.state["tone"]["on"])
            await page.send(S.stream_row(slot=0, stream_file=p.name, stream_pair=True, channels=1, on=True))
            await page.wait_for(lambda: page.row(0)["on"], 8)
            _, d, missed = await tap.take(1.0, fs, settle=0.0)
            nz = np.nonzero(np.any(d[:, :2] != 0, axis=1))[0]
            i = int(nz[0]) if len(nz) else 0
            print("missed", missed, "frames", len(d), "first non-zero", i)
            print("output", d[i:i + 3, :2].tolist())
            print("file  ", a[0:3].tolist())
            loc = S.Locator(a)
            for j in range(i, min(len(d), i + 2000), 400):
                k = loc.find(d[j, :2])
                print(j, "->", k)
            print(json.dumps({k: {x: s.get(x) for x in ("on", "channels", "stream_channel", "stream_with", "message",
                                                         "stream_state")}
                              for k, s in enumerate(page.state["sources"]) if s["kind"] == "stream"}))
            await page.close()
    finally:
        S.stop_processes(e, eng, gw, logs)
        print((tmp / "engine.log").read_text(errors="replace")[-1200:])
        shutil.rmtree(tmp, ignore_errors=True)


asyncio.run(main())
