"""Plan Section 156.17: the measurements before and after the WebGL code was made faster, side by side.
sgram_gl_bench.py (the main page's spectrogram, the 2D canvas and WebGL, the graphics processor allowed) and
wf_gpu_cost.py (the 3D window, drawn on the processor and with the graphics processor allowed, which takes WebGL by
Automatic) each wrote a JSON; this prints, for each case, the stream's processor time (all of Edge, the renderers and
the GPU process, medians of the rounds) with the rounds' totals, and the spectrogram's parts.

    python compare_bench.py BEFORE_SGRAM.json AFTER_SGRAM.json BEFORE_WF.json AFTER_WF.json
"""
import json
import sys


def totals(rounds):
    return [round(r["renderer"] + r["gpu"] + r["other"], 1) for r in rounds]


def main():
    bs, as_, bw, aw = (json.load(open(p, encoding="utf-8")) for p in sys.argv[1:5])
    print("spectrogram (sgram_gl_bench.py): % of a core, all / renderers / GPU process; rounds' totals")
    for b, a in zip(bs, as_):
        assert b["case"] == a["case"] and b["choice"] == a["choice"]
        line = []
        for tag, r in (("before", b), ("after", a)):
            s = r["stream"]
            line.append(f"{tag} {s['all']:.1f} / {s['renderer']:.1f} / {s['gpu']:.1f} {totals(r['stream_rounds'])}")
        p0, p1 = b["parts"], a["parts"]
        print(f"  {b['choice']:5s} {b['case']:12s} " + "  |  ".join(line))
        print(f"        a row {p0['row_us']:.1f} -> {p1['row_us']:.1f} us; colour map change {p0['cmap_ms']:.2f} -> "
              f"{p1['cmap_ms']:.2f} ms; a draw {p0['draw_ms']:.2f} -> {p1['draw_ms']:.2f} ms")
    print("3D window (wf_gpu_cost.py): % of a core, all / renderers / GPU process; rounds' totals; frames a second")
    for mode in ("processor", "gpu"):
        for b, a in zip(bw[mode]["cases"], aw[mode]["cases"]):
            assert b["case"] == a["case"]
            line = []
            for tag, r in (("before", b), ("after", a)):
                m = r["median"]
                line.append(f"{tag} {m['all']:.1f} / {m['renderer']:.1f} / {m['gpu']:.1f} {totals(r['rounds'])} "
                            f"{m['fps']:.1f} fps")
            print(f"  {mode:9s} {b['case']:12s} " + "  |  ".join(line))


if __name__ == "__main__":
    main()
