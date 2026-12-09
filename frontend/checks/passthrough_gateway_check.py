"""Checks of the gateway's pass-through and control outputs (interfaces.md, Section 23), without the engine: the
commands the source kinds "pass" and "control" send (code 40, kinds 11 and 12), the pass-through's settings (code 44)
with a refusal that keeps the old ones, the status read with code 45 and turned into milliseconds, and the warning of
an acoustic loop. The engine's command call is replaced by a recorder. Each check prints its value, the reference, the
error and the tolerance.

    python frontend/checks/passthrough_gateway_check.py"""
import asyncio
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gateway  # noqa: E402
from scm_client import layout as L  # noqa: E402

FAILED = []


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


def stand_in(gw, status=None, refuse=()):
    """The command call replaced: returns the list of (code, target, args, iargs) sent. Code 45 answers from `status`,
    {target: four results}."""
    sent = []

    async def cmd(code, target=0, args=(), iargs=(), text=""):
        sent.append((code, target, tuple(args), tuple(iargs)))
        if code in refuse:
            return {"status": L.CS_DONE, "result_code": 3, "results": [0.0] * 4, "reply": "margin not in 0 to 50 ms"}
        if code == L.CMD_PASS_STATUS:
            return {"status": L.CS_DONE, "result_code": 0, "results": list(status[target]), "reply": "status"}
        return {"status": L.CS_DONE, "result_code": 0, "results": [0.0, 1.0, 0.0, 0.0], "reply": "ok"}

    gw._cmd = cmd
    gw.engine = object()
    return sent


def fake_state(in_name, out_name, rate=48000):
    """A state record with one input and one output stream, as _input_slot and _output_slot read it."""
    dt = np.dtype([("in_use", "<u4"), ("direction", "<u4"), ("device_name", "S64"), ("sample_rate", "<u4")])
    streams = np.zeros(2, dtype=dt)
    streams[0] = (1, 0, in_name.encode(), rate)
    streams[1] = (1, 1, out_name.encode(), rate)
    return {"stream_count": 2, "streams": streams}


async def run():
    print("the source commands of the two kinds")
    gw = gateway.Gateway(30.0)
    sent = stand_in(gw)
    await gw._source({"slot": 1, "on": True, "kind": "pass", "sub": 1, "input": 1, "gain_db": -6.0, "channels": 2,
                      "ramp_ms": 5.0})
    c, _, a, i = sent[-1]
    check("pass-through: code 40", c, L.CMD_SOURCE_SET, 0)
    check("pass-through: kind 11 + 256 x ring 1", i[0], 11 + 256, 0)
    check("pass-through: output mask", i[1], 2, 0)
    check("pass-through: input channel in iargs[2]", i[2], 1, 0)
    check("pass-through: gain in args[1] = 10^(-6/20)", a[1], 10.0 ** (-6.0 / 20.0), 1e-15)
    check("pass-through: ramp in args[5] (s)", a[5], 0.005, 1e-15)
    check("pass-through: the applied gain in dB from the engine's reply (1.0 -> 0 dB)", gw.sources[1]["applied_db"],
          0.0, 1e-12)
    await gw._source({"slot": 2, "on": True, "kind": "control", "sub": 4, "demod": 1, "scale": 0.25, "offset": -0.1})
    c, _, a, i = sent[-1]
    check("control output: kind 12 + 256 x quantity 4", i[0], 12 + 256 * 4, 0)
    check("control output: demodulator in iargs[2]", i[2], 1, 0)
    check("control output: offset in args[0]", a[0], -0.1, 0)
    check("control output: scale in args[1]", a[1], 0.25, 0)
    check("control output: no level in dB shown (1 = none)", float(gw.sources[2]["applied_db"] is None), 1.0, 0)

    print("the pass-through's settings (code 44)")
    sent.clear()
    await gw._pass_message({"margin_ms": 1.0, "latency_ms": 20.0, "gain_limit_db": 12.0})
    c, _, a, _ = sent[-1]
    check("code 44", c, L.CMD_PASS_SET, 0)
    check("margin in s", a[0], 0.001, 1e-15)
    check("latency in s", a[1], 0.02, 1e-15)
    check("gain limit in dB", a[2], 12.0, 0)
    gw_r = gateway.Gateway(30.0)
    stand_in(gw_r, refuse=(L.CMD_PASS_SET,))
    await gw_r._pass_message({"margin_ms": 80.0})
    check("a refused setting keeps the old margin (ms)", gw_r.passthrough["margin_ms"], 2.0, 0)
    check("and the page is told (1 = refused shown)", float(gw_r.passthrough["message"].startswith("refused")), 1.0, 0)

    print("the status (code 45)")
    gw2 = gateway.Gateway(30.0)
    stand_in(gw2, status={0: [2, 7272, 7368.5, 12], 1: [7176, 240, 200, 3]})
    gw2.state = fake_state("Microphone Array (Realtek(R) Audio)", "Speakers (Realtek(R) Audio)")
    await gw2._poll_pass()
    check("no pass-through source playing: no status asked, state off (1 = off)",
          float(gw2.passthrough["state"] == "off"), 1.0, 0)
    gw2.sources[0].update(on=True, kind="pass")
    await gw2._poll_pass()
    p = gw2.passthrough
    check("state playing (1 = yes)", float(p["state"] == "playing"), 1.0, 0)
    check("L (frames)", p["L"], 7272, 0)
    check("latency = D / fs (ms)", p["latency_now_ms"], 7368.5 / 48.0, 1e-9)
    check("headroom (ms)", p["headroom_ms"], 5.0, 1e-12)
    check("smallest headroom (ms)", p["headroom_min_ms"], 200 / 48.0, 1e-12)
    check("drift (frames)", p["drift"], 3, 0)
    check("missing (frames)", p["missing"], 12, 0)
    check("microphone in, loudspeaker out: the warning (1 = shown)", float(gw2._pass_state()["acoustic"]), 1.0, 0)
    gw2.state = fake_state("Line In (USB Audio)", "Line Out (USB Audio)")
    check("line in, line out: no warning (0 = none)", float(gw2._pass_state()["acoustic"]), 0.0, 0)
    gw2.state = None  # the full state message needs the whole state record; without one it still carries the box
    gw2.engine = None
    msg = gw2._state_message()
    check("the state message carries the pass-through (1 = yes)", float('"passthrough"' in str(msg)), 1.0, 0)


def main():
    asyncio.run(run())
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks FAILED")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
