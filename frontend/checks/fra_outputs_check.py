"""Checks of the gateway's side of the FRA beside the tone and the sources (notes/framework/interfaces.md, Section 8.5),
without the engine, the browser or sound: the outputs the excitation shares with signals that play, the warning, the
state's fra_out row, the output argument of the start command (the mask in bits 32 to 63, the lowest output in the low
bits), tones 2 to 4 sent by their number, and the tones' phases. The gateway object is made but its loop is not started, and its command
method is replaced by one that records what it would send. Each check prints its value, the reference, the error and
the tolerance.

    python frontend/checks/fra_outputs_check.py"""
import asyncio
import sys
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
import gateway  # noqa: E402
from scm_client import layout as L  # noqa: E402

FAILED = []


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value}, reference {reference}, error {err}, tolerance {tolerance}")


class FakeEngine:
    """Stands in for the engine: commands succeed, and each is recorded."""
    def __init__(self):
        self.sent = []


async def run():
    gw = gateway.Gateway(30.0)  # its loop is not started: no engine is looked for
    sent = []

    async def fake_cmd(code, target=0, args=(), iargs=(), text=""):
        sent.append((code, target, tuple(args), tuple(iargs)))
        return {"status": L.CS_DONE, "result_code": 0, "results": [7.0, 12.0, 0.0, 0.0], "reply": "ok"}

    gw._cmd = fake_cmd
    gw.engine = FakeEngine()
    gw._output_slot = lambda: (1, {"channels": 2})  # an output of two channels
    gw._wanted = lambda view: [None]  # the FRA page's socket (None) shows the FRA view

    print("shared outputs")
    check("nothing plays: nothing shared", len(gw._fra_shared(1)), 0, 0)
    gw.tone.update(on=True, channels=0)  # every output
    gw.sources[2].update(on=True, channels=2)  # output 2 only
    shared = gw._fra_shared(1)
    check("FRA on output 1: tone 1 (every output) shares it, source 3 (output 2) does not (outputs shared)",
          len(shared), 1, 0)
    check("the sharer of output 1 is tone 1 (1 = yes)", 1 if shared.get(1) == ["tone 1"] else 0, 1, 0)
    shared = gw._fra_shared(3)
    check("FRA on outputs 1 and 2: both shared (outputs)", len(shared), 2, 0)
    check("output 2 is shared by tone 1 and source 3 (1 = yes)", 1 if shared.get(2) == ["tone 1", "source 3"] else 0, 1, 0)
    gw.tones[1].update(on=True, channels=1)
    check("tone 3 on output 1 joins the sharers of output 1 (1 = yes)",
          1 if gw._fra_shared(1).get(1) == ["tone 1", "tone 3"] else 0, 1, 0)
    w = gw._fra_warning(1)
    check("the warning names the output and asks to check the Generator page (1 = yes)",
          1 if "output 1: tone 1, tone 3" in w and "Generator page" in w else 0, 1, 0)
    gw.fra_outputs = 2
    out = gw._fra_out()
    check("state row: the FRA's outputs (mask)", out["outputs"], 2, 0)
    check("state row: shared outputs keyed by output number as text (1 = yes)",
          1 if set(out["shared"]) == {"2"} else 0, 1, 0)

    print("start command")
    m = {"type": "fra", "action": "start", "method": "stepped", "output": 0, "outputs": 6, "response": 0,
         "reference": -1, "low_hz": 20, "high_hz": 20000, "dbfs": -20, "settle_ms": 20, "dwell_ms": 100, "points": 20,
         "normalize": False}
    await gw._fra_message(m)
    code, target, args, iargs = sent[-1]
    packed = iargs[1] & ((1 << 64) - 1)
    check("FRA_START sent", 1 if code == L.CMD_FRA_START else 0, 1, 0)
    check("output argument: the mask in bits 32 to 63", packed >> 32, 6, 0)
    check("output argument: the lowest output (output 2, index 1) in the low bits", packed & 0xFF, 1, 0)
    check("the shared setting follows the start (mask)", gw.fra_outputs, 6, 0)
    m2 = dict(m)
    del m2["outputs"]
    gw.fra_outputs = 0x80000001  # outputs 1 and 32
    await gw._fra_message(m2)
    packed = sent[-1][3][1] & ((1 << 64) - 1)
    check("without a mask in the message the shared setting is used; output 32 survives the sign (mask)",
          packed >> 32, 0x80000001, 0)

    print("tones 2 to 4")
    await gw.handle({"type": "tone", "index": 2, "on": True, "freq_hz": 3300, "dbfs": -12, "channels": 2})
    code, target, args, iargs = sent[-1]
    check("tone 3 is the engine's tone 2 (target)", target, 2, 0)
    check("TONE_SET with its frequency (Hz)", args[0], 3300, 0)
    check("and its channel mask", iargs[0], 2, 0)
    check("tone 3 is on in the state (1 = yes)", 1 if gw.tones[1]["on"] else 0, 1, 0)
    print("phases at output frame 0 (Section 8.6)")
    await gw.handle({"type": "tone", "index": 2, "phase_deg": 90})
    check("tone 3 with a phase of 90 degrees: TONE_SET args[2] (rad)", sent[-1][2][2], 1.5707963267948966, 1e-15)
    await gw.handle({"type": "tone", "on": True, "freq_hz": 1000, "dbfs": -20, "phase_deg": 45})
    check("tone 1 with a phase of 45 degrees: target 0, args[2] (rad)", sent[-1][2][2] if sent[-1][1] == 0 else -1,
          0.7853981633974483, 1e-15)
    await gw.handle({"type": "tone", "dbfs": -18})
    check("a tone message without a phase keeps it (rad)", sent[-1][2][2], 0.7853981633974483, 1e-15)
    await gw.handle({"type": "fra_outputs", "mask": 5})
    check("fra_outputs from a page sets the shared setting (mask)", gw.fra_outputs, 5, 0)


def main():
    print("FRA beside the tone and the sources")
    asyncio.run(run())
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
