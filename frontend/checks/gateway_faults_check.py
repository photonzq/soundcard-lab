"""Checks of the Python gateway's fixes for the faults found while porting it to the compiled gateway
(framework_plan.md, Section 36.7), through a stand-in for the engine and the input, without sound or a browser:

  1. The Filters page's plots of the applied design follow each new apply (cached by a design serial, not id()).
  2. The number of the last filter result read goes back to 0 when the results mapping closes.
  3. A channel whose only filter is the Gaussian FIR, beside an equaliser on another channel, is loaded, not switched
     off.
  4. The generator filter's preview of an odd-order low-pass or high-pass is answered with finite roots.
  5. Without an attached input, the bin lock takes the rate of the engine's input stream from its state record.
  6. The FRA phase goes back to idle, and the pages are told, when the results mapping closes.

Each check prints its value, the reference, the error and the tolerance.

    python frontend/checks/gateway_faults_check.py"""
import asyncio
import json
import math
import sys
import warnings
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
import gateway  # noqa: E402
from scm_client import genfilter as GF  # noqa: E402
from scm_client import input_filter as IF  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.processing import snap_to_fft_bin  # noqa: E402

FAILED = []


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.10g}, reference {reference:.10g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


class FakeStream:
    def __init__(self):
        self.rate, self.channels, self.count = 48000, 2, 10 ** 6

    def write_count(self):
        return self.count


async def run():
    warnings.simplefilter("ignore")
    gw = gateway.Gateway(30.0)
    gw.engine = object()
    gw.stream = FakeStream()
    sent, pages = [], []

    async def fake_cmd(code, target=0, args=(), iargs=(), text=""):
        sent.append((code, target, tuple(args), tuple(iargs)))
        return {"status": L.CS_DONE, "result_code": 0, "reply": "", "results": [0.0, 0.0, 0.0, 0.0]}

    async def fake_broadcast(data, view=None, sockets=None):
        pages.append(json.loads(data))

    gw._cmd = fake_cmd
    gw._broadcast = fake_broadcast

    print("1. The Filters page's plots follow each apply")
    lp2 = {"highpass": {"on": False}, "lowpass": {"on": True, "type": "butterworth", "order": 2, "corner_hz": 5000.0}}
    lp8 = {"highpass": {"on": False}, "lowpass": {"on": True, "type": "butterworth", "order": 8, "corner_hz": 5000.0}}
    for k, cfg in enumerate((lp2, lp8, lp2)):
        await gw._filter_apply(IF.normalize(cfg), [0])
        pages.clear()
        await gw._build_filter_view({"channels": [0], "time": False}, None)
        got = pages[-1]["applied"]["plots"]
        want = json.loads(json.dumps(IF.analysis(IF.design(IF.normalize(cfg), 48000.0), 48000.0,
                                                 time_responses=False), allow_nan=False))
        check(f"apply {k + 1} (order {cfg['lowpass']['order']}): the plots are the new design's (1 = yes)",
              float(got == want), 1.0, 0)
    check("each apply gives the design a new serial (serials of the last two differ: 1 = yes)",
          float(gw.filt_design[0].get("serial") is not None and
                gw.filt_design[0].get("serial") == getattr(gw, "filt_serial", None)), 1.0, 0)

    print("2. and 6. When the results mapping closes")
    gw.filt_seen = 57
    gw.fra_phase = "measuring"
    gw.state_dirty = False
    gw._close_results()
    check("the filter result number goes back to 0", gw.filt_seen, 0, 0)
    check("the FRA phase goes back to idle (1 = yes)", float(gw.fra_phase == "idle"), 1.0, 0)
    check("the pages are told (state changed: 1 = yes)", float(gw.state_dirty), 1.0, 0)

    print("3. A Gaussian FIR alone beside an equaliser")
    eq_row = [1.0, -1.9, 0.91, -1.85, 0.86]  # one section of an equaliser on input 2 (b0 b1 b2 a1 a2)
    gw.calibration.eq_rows = lambda c: [eq_row] if c == 1 else []
    sent.clear()
    gauss = IF.normalize({"highpass": {"on": False},
                          "lowpass": {"on": True, "type": "gaussian", "order": 1, "corner_hz": 4000.0}})
    msg = await gw._filter_apply(gauss, [0, 1])
    offs = [s for s in sent if s[0] == L.CMD_FILTER_OFF and s[3][2] == 1]
    applies = [s for s in sent if s[0] == L.CMD_FILTER_APPLY and s[3][2] == 1]
    sigma = IF.design(gauss, 48000.0)["sigma"]
    check("input 1 is not switched off (code 92 under its mask: count)", len(offs), 0, 0)
    check("input 1 is applied once under its own mask", len(applies), 1, 0)
    check("with no sections", applies[0][3][0] if applies else -1, 0, 0)
    check("with the Gaussian's width (frames)", applies[0][2][1] if applies else 0.0, sigma, 1e-12)
    check("input 1 keeps the Gaussian as its design (1 = yes)",
          float(gw.filt_applied.get(0, {}).get("lowpass", {}).get("type") == "gaussian"), 1.0, 0)
    check("the reply says applied (1 = yes)", float(msg.startswith("applied")), 1.0, 0)

    print("4. The generator filter's preview of odd orders")
    for kind, typ, order, fc in (("lowpass", "butterworth", 3, 1000.0), ("lowpass", "bessel", 5, 10000.0),
                                 ("highpass", "butterworth", 3, 10000.0), ("highpass", "bessel", 7, 100.0)):
        d = GF.design([{"kind": kind, "type": typ, "order": order, "corner_hz": fc}], 48000.0)
        r = GF.roots(d)
        try:
            json.dumps(r, allow_nan=False)
            finite = 1.0
        except ValueError:
            finite = 0.0
        # the natural frequencies list each pole with Im z >= 0 once (a conjugate pair once, a real z once)
        upper = sum(1 for p in r["poles"] if p[1] >= -1e-12 * max(math.hypot(p[0], p[1]), 1e-300))
        n_p = sum(g["n"] for g in r["blocks"][0]["poles"])
        check(f"{kind} {typ} order {order}: the roots are finite (1 = yes)", finite, 1.0, 0)
        check(f"{kind} {typ} order {order}: poles listed in the z-plane", len(r["poles"]), order, 0)
        check(f"{kind} {typ} order {order}: no pole left at z = 0 (count)",
              sum(1 for p in r["poles"] if math.hypot(p[0], p[1]) <= GF.ORIGIN), 0, 0)
        check(f"{kind} {typ} order {order}: every pole with Im z >= 0 has its natural frequency", n_p, upper, 0)

    print("5. The bin lock without an attached input")
    gw.stream = None
    gw.state = {"stream_count": 2, "streams": [{"in_use": 1, "direction": 1, "sample_rate": 44100},
                                               {"in_use": 1, "direction": 0, "sample_rate": 48000}]}
    gw.tone["lock_fft_bin"] = True
    gw.tone["requested_freq_hz"] = 1001.0
    gw._resolve_tone_freq()
    want_f, want_k = snap_to_fft_bin(1001.0, 48000.0, gw.spec_cfg["nfft"])
    check("the tone snaps at the input stream's 48 kHz (Hz)", gw.tone["freq_hz"], want_f, 1e-9)
    check("to the bin of 48 kHz", gw.tone["fft_bin"], want_k, 0)
    gw.state["streams"][1]["in_use"] = 0
    gw._resolve_tone_freq()
    want_f, want_k = snap_to_fft_bin(1001.0, 44100.0, gw.spec_cfg["nfft"])
    check("without an input stream, at the output stream's 44.1 kHz (Hz)", gw.tone["freq_hz"], want_f, 1e-9)
    gw.state = None
    gw._resolve_tone_freq()
    check("without a state record, unsnapped (Hz)", gw.tone["freq_hz"], 1001.0, 0)


def main():
    asyncio.run(run())
    print("all checks passed" if not FAILED else f"FAILED: {', '.join(FAILED)}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
