"""Plan Section 162.6: the spectrogram's page work before and after the 16-bit levels, measured with Section 156.9's
benchmark (webgl2d_prototype/sgram_gl_bench.py, unchanged and imported) on two copies of the page: a headless Edge
with the graphics processor allowed, the main page served without an engine or a gateway from the tree given, fed
made-up messages in the gateway's format at the spectrogram's defaults (2048 points at 48 kHz, 93.75 rows a second in
30 messages, 10 s of history), the 2D canvas and WebGL in three windows; the stream's processor time of Edge's
processes, a row's handling (sgAddRows, with WebGL the reduction into the texture's store), the draw after a change of
the colour map, and a draw.

--root names the tree (an export of a commit, or the repository) whose frontend/web is served and whose
frontend/checks/zoom_render_check.py serves it. --coded makes the messages as the gateway now sends them: levels as
16-bit integers of 0.01 dB with the header's flag bit 21 (interfaces.md, Section 8); without it they are 32-bit floats,
as the gateway sent them before. The bytes a row of the made-up messages are recorded too.

    python sgram16_bench.py --root TREE [--coded] [--choices 2d,webgl] [--seconds 10] [--rounds 3] --json FILE
"""
import argparse
import asyncio
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent / "webgl2d_prototype" / "sgram_gl_bench.py"

FLOAT_MK = ("    const pad = (4 - nrows % 4) % 4, buf = new ArrayBuffer(56 + nrows + pad + 4 * nrows * BINS), "
            "dv = new DataView(buf);\n"
            "    dv.setUint32(0, KIND_SPECTROGRAM, true); dv.setUint32(4, 1, true); dv.setUint32(8, BINS, true);\n"
            "    dv.setFloat64(24, DX, true); dv.setUint32(32, nrows, true); dv.setUint32(36, 0, true); "
            "dv.setFloat64(40, RI, true);\n"
            "    const data = new Float32Array(buf, 56 + nrows + pad, nrows * BINS);\n"
            "    for (let j = 0; j < nrows; j++) for (let i = 0; i < BINS; i++) data[j * BINS + i] = level(j, i);")
CODED_MK = ("    const pad = (4 - nrows % 4) % 4, buf = new ArrayBuffer(56 + nrows + pad + 2 * nrows * BINS), "
            "dv = new DataView(buf);\n"
            "    dv.setUint32(0, KIND_SPECTROGRAM, true); dv.setUint32(4, 1, true); dv.setUint32(8, BINS, true);\n"
            "    dv.setUint32(12, 1 << 21, true);\n"
            "    dv.setFloat64(24, DX, true); dv.setUint32(32, nrows, true); dv.setUint32(36, 0, true); "
            "dv.setFloat64(40, RI, true);\n"
            "    const data = new Int16Array(buf, 56 + nrows + pad, nrows * BINS);\n"
            "    for (let j = 0; j < nrows; j++) for (let i = 0; i < BINS; i++) "
            "data[j * BINS + i] = Math.round(100 * level(j, i));")
BYTES = """  window.__bpr = __pool.reduce((s, b) => s + b.byteLength, 0) /
                 __pool.reduce((s, b) => s + new DataView(b).getUint32(32, true), 0);
  return true;
})()"""


def load(root, coded, choices=("2d", "webgl")):
    """The benchmark as a module, its page and static server those of `root`, its messages float or coded, only the
    drawings in `choices` run."""
    sys.path.insert(0, str(Path(root) / "frontend" / "checks"))
    import zoom_render_check  # noqa: F401  (cached: the benchmark's own import takes this tree's)
    spec = importlib.util.spec_from_file_location("sgram_gl_bench", BENCH)
    bench = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bench)
    if Path(bench.zr.__file__).resolve() != (Path(root) / "frontend" / "checks" / "zoom_render_check.py").resolve():
        sys.exit(f"the server is {bench.zr.__file__}, not the tree's")
    setup = bench.SETUP
    if FLOAT_MK not in setup or not setup.rstrip().endswith("return true;\n})()"):
        sys.exit("the benchmark's SETUP is not the one this script knows")
    if coded:
        setup = setup.replace(FLOAT_MK, CODED_MK)
    bench.SETUP = setup[:setup.rstrip().rfind("  return true;")] + BYTES
    one = bench.one_case

    async def one_case(cdp, base, root_proc, case, choice, seconds, rounds):
        if choice not in choices:  # a drawing not asked for: nothing run
            return {"case": case[0], "choice": choice, "skipped": True}
        r = await one(cdp, base, root_proc, case, choice, seconds, rounds)
        r["bytes_a_row"] = await cdp.js("window.__bpr")
        return r
    bench.one_case = one_case
    return bench


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--coded", action="store_true")
    ap.add_argument("--seconds", type=float, default=10)
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--json", required=True)
    ap.add_argument("--choices", default="2d,webgl", help="the drawings to run, of 2d and webgl")
    a = ap.parse_args()
    bench = load(a.root, a.coded, tuple(a.choices.split(",")))
    out = asyncio.run(bench.run(a.seconds, a.rounds))
    Path(a.json).parent.mkdir(parents=True, exist_ok=True)
    Path(a.json).write_text(json.dumps({"root": str(a.root), "coded": a.coded, "cases": out}, indent=1))
    ran = [c for c in out if not c.get("skipped")]
    print("bytes a row:", ran[0]["bytes_a_row"] if ran else None, "; wrote", a.json)


if __name__ == "__main__":
    main()
