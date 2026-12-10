"""Checks of the meters' harmonic readings on the gateway's side (notes/framework/interfaces.md, Section 26.6) without
the engine, the browser or sound: the meters slot's 48 columns decoded (a reading, no reading, and a row of 32
columns from an engine without them), the Meters page's Harmonics setting, and code 82 sent through the stand-in
engine of sweep_standin.py on while the setting is on and a page shows the meters, off as soon as none does, again
after a new engine or a new input stream, not repeated after a refusal, and off when the gateway stops; and the
harmonic rows of the meters' CSV. The gateway's loop is not run: each sync stands for its check every 0.25 s. Each
check prints its value, the reference, the error and the tolerance.

    python frontend/checks/meters_harmonics_check.py"""
import asyncio
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sweep_standin as SI  # noqa: E402
import gateway  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client import meters as MT  # noqa: E402
from scm_client import sweeper as SW  # noqa: E402

RESULTS = []


def check(name, value, reference, tolerance):
    value = float("nan") if value is None else float(value)
    err = abs(value - reference)
    ok = bool(err <= tolerance)
    RESULTS.append(ok)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


def yes(name, cond):
    check(name + " (1 = yes)", 1.0 if cond else 0.0, 1.0, 0)


def meters_result(columns=48, number=1):
    """Two channels: input 1 with a reading of tone 1 at 1 kHz, input 2 with the readings on and no reading."""
    v = np.zeros((2, columns))
    v[:, 0] = 1  # valid
    v[:, 1] = 0.1  # rms
    v[:, 9:21] = -20.0
    if columns >= 48:
        v[0, 26:36] = [3, 1000.0, -20.5, 12.5, -60.0, -70.0, -61.0, -999.0, -90.0, 100]
        v[1, 26] = 2
    return SI.make_result(6, number, v.astype(np.float32), 0, 4800)


def part_decode():
    print("1. The meters slot's harmonic columns (26 to 35 of 48)")
    d = MT.decode(meters_result())
    h0, h1 = d["channels"][0]["harmonics"], d["channels"][1]["harmonics"]
    yes("input 1: a reading, the readings on", h0["reading"] and h0["on"])
    check("  the tone's frequency (Hz)", h0["freq_hz"], 1000.0, 0)
    check("  the fundamental (dB re a full-scale sine)", h0["level_dbfs"], -20.5, 1e-5)
    check("  its phase (deg)", h0["phase_deg"], 12.5, 1e-5)
    check("  THD (dB)", h0["thd_db"], -60.0, 1e-5)
    check("  THD (%), 100 x 10^(-60/20)", h0["thd_pct"], 0.1, 1e-6)
    yes("  harmonics 2 to 5: -70, -61, none read (-999), -90 dBc", h0["hd_dbc"][0] == -70.0 and
        abs(h0["hd_dbc"][1] + 61.0) < 1e-5 and h0["hd_dbc"][2] is None and h0["hd_dbc"][3] == -90.0)
    check("  periods used", h0["periods"], 100, 0)
    yes("input 2: the readings on, no reading of this interval, every value empty",
        h1["on"] and not h1["reading"] and h1["level_dbfs"] is None and h1["thd_db"] is None)
    d = MT.decode(meters_result(32))
    yes("a row of 32 columns (an engine before layout version 3): no harmonic readings",
        all(c["harmonics"] is None for c in d["channels"]))
    yes("the other columns decode as before", abs(d["channels"][0]["rms"] - 0.1) < 1e-7 and
        d["channels"][0]["levels"]["af"] == -20.0)


async def part_gateway():
    print("2. The gateway: code 82 while a page shows the meters and the setting is on")
    gw = gateway.Gateway(30.0)
    eng = SI.StandInEngine()
    SI.install(gw, SW, eng)

    async def quiet(data, view=None, sockets=None):
        pass
    gw._broadcast = quiet
    sent82 = lambda: [s for s in eng.sent if s[0] == L.CMD_METERS_HARMONICS]  # noqa: E731

    async def page(ws, meters):
        """A page that shows the meters view or not (its views message), and the loop's next check."""
        if ws not in gw.sockets:
            gw.sockets.add(ws)
        await gw.handle({"type": "views", "_socket": ws, "meters": meters, "scope": False, "spectrum": False,
                         "spectrogram": False})
        await gw._meters_harm_sync()

    async def close(ws):
        gw._drop_socket(ws)
        await gw._meters_harm_sync()

    await page("A", True)
    check("a page shows the meters, the setting off: no code 82", len(sent82()), 0, 0)
    await gw.handle({"type": "meters", "harmonics": {"on": True}, "_socket": "A"})
    s = sent82()
    yes("the setting on: code 82 on with tone 1 (0) and whole periods (0)", len(s) == 1 and s[0][3] == (1, 0, 0))
    st = json.loads(gw._state_message())["meters_harmonics"]
    yes("the state says on, tone 0, periods, active in the engine", st["on"] and st["tone"] == 0 and
        st["window"] == "periods" and st["active"])
    await page("B", True)
    check("a second page shows the meters: nothing more sent", len(sent82()), 1, 0)
    await gw.handle({"type": "meters", "harmonics": {"tone": 2, "window": "hann"}, "_socket": "B"})
    yes("tone 3 (2) and Hann: code 82 on with them", sent82()[-1][3] == (1, 2, 1))
    await close("A")
    check("page A closes, page B still shows them: nothing sent", len(sent82()), 2, 0)
    await page("B", False)
    yes("page B stops showing the meters: code 82 off", len(sent82()) == 3 and sent82()[-1][3][0] == 0)
    yes("  and the state says not active", not json.loads(gw._state_message())["meters_harmonics"]["active"])
    await gw._meters_harm_sync()
    check("the next checks send nothing more", len(sent82()), 3, 0)
    await page("C", True)
    yes("a page opens on the meters again: on again with the setting kept (tone 2, Hann)",
        len(sent82()) == 4 and sent82()[-1][3] == (1, 2, 1))
    gw.stream_key = ("Local\\scm-str-1-2-4", 2)
    await gw._meters_harm_sync()
    yes("a new input stream: code 82 on again", len(sent82()) == 5 and sent82()[-1][3][0] == 1)
    gw.results_name = "Local\\scm-res-another"
    await gw._meters_harm_sync()
    yes("a new engine (results mapping): code 82 on again", len(sent82()) == 6 and sent82()[-1][3][0] == 1)
    eng.refuse[L.CMD_METERS_HARMONICS] = (1, "the meters are off")
    gw.stream_key = ("Local\\scm-str-1-2-5", 3)
    await gw._meters_harm_sync()
    st = json.loads(gw._state_message())["meters_harmonics"]
    yes(f"a refusal is said ({st['message']}) and the state not active", "refused" in st["message"] and
        not st["active"])
    await gw._meters_harm_sync()
    check("  and not sent again at the next check", len(sent82()), 7, 0)
    eng.refuse.clear()
    await gw.handle({"type": "meters", "harmonics": {"on": False}, "_socket": "C"})
    yes("the setting off while a page shows the meters: code 82 off (the engine had them on before the refusal)",
        sent82()[-1][3][0] == 0)
    await gw.handle({"type": "meters", "harmonics": {"on": True}, "_socket": "C"})
    yes("on again", sent82()[-1][3][0] == 1)
    n = len(sent82())
    await gw.handle({"type": "meters", "interval_s": 0.0, "_socket": "C"})
    gw.meters_interval = 0.0  # the stand-in accepts every interval; 0 switches the meters off
    await gw._meters_harm_sync()
    yes("the meters switched off (interval 0): code 82 off", len(sent82()) == n + 1 and sent82()[-1][3][0] == 0)
    gw.meters_interval = 0.1
    await gw._meters_harm_sync()
    yes("the meters on again: code 82 on", sent82()[-1][3][0] == 1)
    gw.engine = None
    gw.results_name = ""
    n = len(sent82())
    await close("C")
    check("the engine gone: nothing sent when the last page closes", len(sent82()), n, 0)
    gw.engine = eng
    gw.results_name = "Local\\scm-res-standin"
    await page("D", True)
    yes("an engine again and a page: on", sent82()[-1][3][0] == 1)
    await gw.handle({"type": "meters", "harmonics": {"tone": 7}, "_socket": "D"})
    yes("a tone beyond 4 is held at tone 4 (3)", gw.meters_harm["tone"] == 3 and sent82()[-1][3] == (1, 3, 1))
    await gw.shutdown()
    yes("the gateway stops: code 82 off", sent82()[-1][3][0] == 0)

    print("3. The meters' CSV with the harmonic rows")
    gw = gateway.Gateway(30.0)
    eng = SI.StandInEngine()
    SI.install(gw, SW, eng)
    eng.results.publish("meters", meters_result())
    t = gw.files._meters()
    rows = {r[0]: r[1:] for r in t["rows"]}
    yes("a row of the coherent fundamental in dB re a full-scale sine, input 1 -20.5, input 2 empty",
        abs(rows["harmonics: the fundamental, coherent (dB re a full-scale sine)"][0] + 20.5) < 1e-5 and
        rows["harmonics: the fundamental, coherent (dB re a full-scale sine)"][1] is None)
    yes("rows of the phase, THD in dB and %, harmonics 2 to 5, the periods and the reading flag",
        all(k in rows for k in ("harmonics: the fundamental's phase against the tone (deg)", "harmonics: THD (dB)",
                                "harmonics: THD (%)", "harmonics: harmonic 2 (dBc)", "harmonics: harmonic 5 (dBc)",
                                "harmonics: periods used (0 for Hann)", "harmonics: a reading of this interval")))
    yes("the reading flag: 1 for input 1, 0 for input 2", rows["harmonics: a reading of this interval"] == [1, 0])
    eng.results.publish("meters", meters_result(32, 2))
    t = gw.files._meters()
    yes("an engine without the columns: no harmonic rows",
        not any(str(r[0]).startswith("harmonics") for r in t["rows"]))


async def main():
    part_decode()
    await part_gateway()


asyncio.run(main())
print(f"{sum(RESULTS)} of {len(RESULTS)} checks pass")
sys.exit(0 if all(RESULTS) else 1)
