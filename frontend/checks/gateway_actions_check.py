"""Checks of the gateway's handling of page actions against a stand-in engine that records the commands it is sent and
answers as the engine does, without the engine, a browser or a network (usability review, notes/framework/
usability_review.md, Section 1). Covered: a source's bursts survive a change of its settings and a start (they are sent
again after every source set), and burst values are stored only when valid or accepted. Each check prints its value,
the reference, the error and the tolerance.

    python frontend/checks/gateway_actions_check.py"""
import asyncio
import sys
from pathlib import Path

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


def stand_in(gw, refuse_burst=False, refuse=()):
    """Replace the gateway's command call with a recorder; returns the list of (code, target, args) sent. Codes in
    `refuse` are answered as the engine refuses settings out of range."""
    sent = []

    async def cmd(code, target=0, args=(), iargs=(), text=""):
        sent.append((code, target, tuple(args)))
        if code in refuse:
            return {"status": L.CS_DONE, "result_code": 3, "results": [0.0] * 4, "reply": "settings out of range"}
        if code == L.CMD_SOURCE_BURST and refuse_burst:
            return {"status": L.CS_DONE, "result_code": 3, "results": [0.0] * 4, "reply": "burst settings out of range"}
        reply = {L.CMD_SOURCE_SET: "source set", L.CMD_SOURCE_BURST: "burst set", L.CMD_SOURCE_OFF: "source off"}
        return {"status": L.CS_DONE, "result_code": 0, "results": [1.5625, 0.5, 100.0, 480.0],
                "reply": reply.get(code, "ok")}

    gw._cmd = cmd
    gw.engine = object()  # the handlers ask only whether there is one
    return sent


def codes(sent):
    return [c for c, _, _ in sent]


async def run():
    gw = gateway.Gateway(30.0)  # its loop is not started: no engine is looked for
    sent = stand_in(gw)
    print("bursts on a playing source")
    await gw._source({"slot": 2, "on": True, "kind": "sine", "freq": 1000.0, "level_db": -20.0})
    check("a source without bursts: one source set, no burst command (count)",
          float(codes(sent).count(L.CMD_SOURCE_BURST)), 0.0, 0)
    sent.clear()
    await gw._source({"slot": 2, "burst": True, "burst_period": 1.0, "burst_on": 0.25})
    check("Set the bursts while it plays: one burst command (count)", float(codes(sent).count(L.CMD_SOURCE_BURST)),
          1.0, 0)
    check("bursts stored: period (s)", gw.sources[2]["burst_period"], 1.0, 0)
    sent.clear()
    await gw._source({"slot": 2, "level_db": -26.0, "burst_period": 9.0, "burst_on": 9.0})  # a level change
    check("a level change sends the source set, then the bursts again (1 = in that order)",
          float(codes(sent) == [L.CMD_SOURCE_SET, L.CMD_SOURCE_BURST]), 1.0, 0)
    check("the bursts sent again are the stored ones, not the message's (period, s)", sent[1][2][0], 1.0, 0)
    check("burst fields in a message without `burst` change nothing (period, s)", gw.sources[2]["burst_period"], 1.0, 0)

    print("a source's ramp of 0 ms")
    sent.clear()
    await gw._source({"slot": 3, "on": True, "kind": "dc", "value": 0.1, "ramp_ms": 0.0})
    sets = [a for c, _, a in sent if c == L.CMD_SOURCE_SET]
    check("a ramp of 0 ms is sent as -1, none (the engine reads 0 as its default ramp)", sets[-1][5] if sets else 0.0, -1.0, 0)
    sent.clear()
    await gw._source({"slot": 3, "ramp_ms": 20.0})
    sets = [a for c, _, a in sent if c == L.CMD_SOURCE_SET]
    check("a ramp of 20 ms is sent as 0.02 s", sets[-1][5] if sets else 0.0, 0.02, 1e-12)

    print("bursts set while the source is stopped")
    sent.clear()
    await gw._source({"slot": 4, "burst": True, "burst_period": 0.5, "burst_on": 0.1})
    check("no command while nothing plays in the slot (count)", float(len(sent)), 0.0, 0)
    check("the bursts are kept (period, s)", gw.sources[4]["burst_period"], 0.5, 0)
    check("and the message says they start with the source (1 = yes)",
          float("start with the source" in gw.sources[4]["message"]), 1.0, 0)
    await gw._source({"slot": 4, "on": True, "kind": "sine", "freq": 500.0, "level_db": -30.0})
    check("Start sends the source set, then the bursts (1 = in that order)",
          float(codes(sent) == [L.CMD_SOURCE_SET, L.CMD_SOURCE_BURST]), 1.0, 0)

    print("invalid and refused bursts")
    sent.clear()
    await gw._source({"slot": 2, "burst": True, "burst_period": 1.0, "burst_on": 2.0})
    check("an on time longer than the period is refused without a command (count)", float(len(sent)), 0.0, 0)
    check("the previous bursts stay (period, s)", gw.sources[2]["burst_period"], 1.0, 0)
    gw2 = gateway.Gateway(30.0)
    sent2 = stand_in(gw2, refuse_burst=True)
    await gw2._source({"slot": 1, "on": True, "kind": "sine", "freq": 1000.0, "level_db": -20.0})
    await gw2._source({"slot": 1, "burst": True, "burst_period": 1.0, "burst_on": 0.5})
    check("bursts the engine refuses are not stored (period, s)", gw2.sources[1]["burst_period"], 0.0, 0)
    check("and the refusal is said (1 = yes)", float(gw2.sources[1]["message"].startswith("bursts refused")), 1.0, 0)
    gw2.sources[1]["burst_period"], gw2.sources[1]["burst_on"] = 1.0, 0.5  # as if accepted earlier
    sent2.clear()
    await gw2._source({"slot": 1, "level_db": -24.0})
    check("refused when sent again after a set: bursts cleared (period, s)", gw2.sources[1]["burst_period"], 0.0, 0)
    check("and the message says it plays continuously (1 = yes)",
          float("plays continuously" in gw2.sources[1]["message"]), 1.0, 0)


async def run_lockin():
    """Lock-in replies per panel, and settings kept only when the engine accepts them (usability review 2.2, 2.3)."""
    from scm_client import lockin as LK
    gw = gateway.Gateway(30.0)
    stand_in(gw)
    print("lock-in: replies per panel, settings kept only when accepted")
    await gw._lockin_message({"type": "lockin", "action": "set", "index": 0, "settings": {"freq_hz": 1234.0, "tau": 0.05}})
    d = gw.lockin_cfg["demods"][0]
    check("an accepted set is stored (Hz)", d["freq_hz"], 1234.0, 0)
    check("its ENBW is kept for the panel (Hz)", d["enbw"], 1.5625, 0)
    check("its settling time is kept for the panel (s)", d["settle_s"], 0.5, 0)
    check("the reply goes to the demodulator panel (1 = yes)",
          float(gw.lockin_cfg["messages"]["demod"].startswith("demodulator 1: ENBW")), 1.0, 0)
    gw2 = gateway.Gateway(30.0)
    stand_in(gw2, refuse=(LK.CMD_LOCKIN_SET, LK.CMD_CTL_SET, LK.CMD_PLL_SET))
    gw2.lockin_cfg["demods"][0].update(on=True, freq_hz=1000.0)
    await gw2._lockin_message({"type": "lockin", "action": "set", "index": 0, "settings": {"freq_hz": 5.0e6}})
    check("a refused set leaves the settings in force (Hz)", gw2.lockin_cfg["demods"][0]["freq_hz"], 1000.0, 0)
    check("and says so in the demodulator panel (1 = yes)",
          float("refused" in gw2.lockin_cfg["messages"]["demod"] and "in force stay" in gw2.lockin_cfg["messages"]["demod"]),
          1.0, 0)
    await gw2._lockin_message({"type": "lockin", "action": "ctl_set", "settings": {"out_max": 2.0}})
    check("a refused controller setting is not stored (FS peak)", gw2.lockin_cfg["ctl"]["out_max"], 0.5, 0)
    check("its refusal goes to the controller panel, not the demodulator's (1 = yes)",
          float(gw2.lockin_cfg["messages"]["ctl"].startswith("controller: refused")
                and "demodulator" in gw2.lockin_cfg["messages"]["demod"]), 1.0, 0)
    await gw2._lockin_message({"type": "lockin", "action": "pll_set", "index": 1, "settings": {"bandwidth": -3.0}})
    check("a refused PLL setting is not stored (Hz)", gw2.lockin_cfg["plls"][1]["bandwidth"], 10.0, 0)

    print("lock-in: the means before each output (interfaces.md, Section 16.7)")
    gw3 = gateway.Gateway(30.0)
    sent = stand_in(gw3)
    check("the means default to 2 in the state", float(gw3.lockin_cfg["means"]), 2.0, 0)
    await gw3._lockin_message({"type": "lockin", "action": "set", "index": 0, "settings": {"freq_hz": 1000.0}})
    await gw3._lockin_message({"type": "lockin", "action": "set", "index": 1, "settings": {"freq_hz": 2000.0}})
    sets = [a for c, _, a in sent if c == LK.CMD_LOCKIN_SET]
    check("a set sends the means as args[5]", sets[-1][5], 2.0, 0)
    sent.clear()
    await gw3._lockin_message({"type": "lockin", "action": "set", "index": 0, "means": 1, "settings": {}})
    sets = [(t, a) for c, t, a in sent if c == LK.CMD_LOCKIN_SET]
    check("means 1: kept in the state", float(gw3.lockin_cfg["means"]), 1.0, 0)
    check("means 1: the set sends 1 as args[5]", sets[0][1][5], 1.0, 0)
    check("means 1: the other demodulator that is on is set again, with args[5] = 0 (keep)",
          float(len(sets) == 2 and sets[1][0] == 1 and sets[1][1][5] == 0.0), 1.0, 0)
    sent.clear()
    await gw3._lockin_message({"type": "lockin", "action": "set", "index": 0, "means": 1, "settings": {}})
    check("the same means again: only the demodulator asked for is set (count)",
          float(len([c for c, _, _ in sent if c == LK.CMD_LOCKIN_SET])), 1.0, 0)


async def run_invalid():
    """A tone request with an empty field is answered, not dropped (usability review 2.8)."""
    gw = gateway.Gateway(30.0)
    sent = stand_in(gw)
    print("invalid requests")
    await gw._tone({"type": "tone", "on": True, "freq_hz": None, "dbfs": -20.0, "channels": 0})
    check("a tone with an empty frequency is not sent to the engine (count)", float(len(sent)), 0.0, 0)
    check("and the tone's message says why (1 = yes)", float("not a number" in gw.tone["message"]), 1.0, 0)
    gw3 = gateway.Gateway(30.0)
    stand_in(gw3, refuse=(L.CMD_SOURCE_SET,))
    await gw3._source({"slot": 0, "on": True, "kind": "sine", "freq": 1000.0, "level_db": -20.0})
    check("a refused source set is marked refused, whatever the engine's wording (1 = yes)",
          float(gw3.sources[0]["message"].startswith("refused: ")), 1.0, 0)


def main():
    asyncio.run(run())
    asyncio.run(run_lockin())
    asyncio.run(run_invalid())
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
