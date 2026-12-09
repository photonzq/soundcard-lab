"""Checks of the gateway's side of the impedance page (frontend/scm_client/impedanceweb.py), without the engine, the
browser or sound: the gateway object is made but its loop is not started, its command method is replaced by one that
records what it would send and answers with a run number, and the stepped sine's results are made from a simulated
fixture (checks/impedance_check.py) as the FRA slot would hold them.

  1. The start command of each step: the stepped sine with U1 as the reference, U2 as the response, normalization off.
  2. The four steps and the device in the series mode give the device back; the parameters found at 1 kHz are stated.
  3. A short (series mode) or an open (shunt mode) measured with the inputs swapped is refused with the reason
     (Section 5.6).
  4. A skipped step leaves the correction without it and lists it as skipped.
  5. A calibration set saved, cleared, loaded gives the same result; imported under another name, it is listed.
  6. The CSV, the ZMA and the Files-page trace name the set and the skipped steps.
  7. The spot mode: the tone and two demodulators set, and a lock-in snapshot corrected as a sweep point.
  8. The shunt mode end to end.

Each check prints its value, the reference, the error and the tolerance.

    python frontend/checks/impedance_service_check.py"""
import asyncio
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
sys.path.insert(0, str(FRONTEND / "checks"))
import gateway  # noqa: E402
from scm_client import impedance as IM  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client import lockin as LK  # noqa: E402
import impedance_check as IC  # noqa: E402

FAILED = []


def check(name, value, reference, tolerance):
    err = abs(value - reference) / abs(reference) if reference != 0 else abs(value)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.9g}, reference {reference:.9g}, error {err:.2e}, "
          f"tolerance {tolerance:.0e}")


def check_true(name, value, detail=""):
    if not value:
        FAILED.append(name)
    print(f"  {'ok  ' if value else 'FAIL'} {name}{': ' + detail if detail else ''}")


class FakeEngine:
    pid, heartbeat_ms = 1, 0


def rows_of(f, h, coherence=0.999):
    """The stepped sine's rows as the gateway reads them from the FRA slot."""
    return [list(map(float, f)), list(map(float, 20 * np.log10(np.abs(h)))), list(map(float, np.degrees(np.angle(h)))),
            list(map(float, 20 * np.log10(np.abs(h)))), list(map(float, np.degrees(np.angle(h)))),
            [coherence] * len(f)]


async def run():
    gw = gateway.Gateway(30.0)
    sent = []
    run_no = [0]

    async def fake_cmd(code, target=0, args=(), iargs=(), text=""):
        sent.append((code, target, tuple(args), tuple(iargs)))
        run_no[0] += 1
        return {"status": L.CS_DONE, "result_code": 0, "results": [float(run_no[0]), 31.0, 100.0, 1.0], "reply": "ok"}

    gw._cmd = fake_cmd
    gw.engine = FakeEngine()
    tmp = tempfile.mkdtemp(prefix="impedance-check-")
    gw.recordings.cfg["dir"] = tmp
    svc = gw.impedance
    IC.random.seed(11)

    for mode in ("series", "shunt"):
        print(f"--- {mode} mode")
        f = np.geomspace(20, 20e3, 31)
        fx = IC.Fixture(f, mode)
        std_spec = {"ohm": 1000.0 if mode == "series" else 1e5, "extra": "c", "c_pf": 0.5, "l_nh": 0.0}
        z_std = IM.element_z(std_spec, f)
        z_dev = (3.3 if mode == "series" else 2.2e5) * np.exp(1j * np.linspace(-0.5, 0.8, f.size))
        await svc.handle({"action": "settings", "mode": mode, "u1": 0, "u2": 1, "input_type": "line", "points": 31,
                          "low_hz": 20, "high_hz": 20000, "r": fx.r_spec, "std": std_spec,
                          "skip": {s: False for s in IM.STEPS}})
        readings = {"thru": fx.g * (1 + fx.k) * np.ones(f.shape), "open": fx.measured(None),
                    "short": fx.measured(np.zeros(f.shape)), "load": fx.measured(z_std), "device": fx.measured(z_dev)}
        for role in ("thru", "open", "short", "load", "device"):
            await svc.handle({"action": "measure", "role": role})
            code, _, args, iargs = sent[-1]
            if role == "thru":
                print("1. The start command")
                check_true("FRA_START sent", code == L.CMD_FRA_START)
                check_true("reference input = U1 (0), response input = U2 (1)", iargs[3] == 0 and iargs[2] == 1,
                           str(iargs))
                check_true("normalization off", args[5] == 0.0, str(args))
                check("points", iargs[0], 31, 0)
                print("2. The steps and the device")
            await svc.on_fra_result(svc.pending["run"], rows_of(f, readings[role]), {"reference": 0, "response": 1})
        z = svc.result_arrays["z"]
        check("corrected device, worst relative error", float(np.max(np.abs(z / z_dev - 1))), 0.0, 1e-9)
        st = svc.state()["steps"]
        check_true("the load's parameter is stated", st["load"]["found"].startswith("R'"), st["load"]["found"])
        check_true("the open's parameter is stated", st["open"]["found"].startswith("Y_"), st["open"]["found"])

        print("3. Swapped inputs")
        # the step that shows a swap: in the series mode the short (|H_s| near 0 becomes large), in the shunt mode the
        # open (|H_o| near 0 becomes large); the other one reads near 1 either way
        role = "short" if mode == "series" else "open"
        await svc.handle({"action": "measure", "role": role})
        await svc.on_fra_result(svc.pending["run"], rows_of(f, 1 / readings[role]), {"reference": 0, "response": 1})
        check_true(f"the swapped {role} is refused", "refused" in svc.message and "swapped" in svc.message, svc.message)
        check(f"the earlier {role} is kept: the result unchanged",
              float(np.max(np.abs(svc.result_arrays["z"] / z_dev - 1))), 0.0, 1e-9)

        print("4. A skipped step")
        await svc.handle({"action": "settings", "skip": {"short": True}})
        check_true("the short is listed as skipped", svc.result_arrays["skipped"] == ["short"],
                   str(svc.result_arrays["skipped"]))
        check_true("the result changes", float(np.max(np.abs(svc.result_arrays["z"] / z_dev - 1))) > 1e-9)
        await svc.handle({"action": "settings", "skip": {"short": False}})

        print("5. Calibration sets")
        name = f"bench {mode}"
        await svc.handle({"action": "set_save", "name": name, "comment": "check"})
        before = svc.result_arrays["z"].copy()
        for s in IM.STEPS:
            await svc.handle({"action": "clear", "role": s})
        check_true("cleared: every step used is gone", svc.result_arrays["used"] == [], str(svc.result_arrays["used"]))
        await svc.handle({"action": "set_load", "name": name})
        check("loaded: the same result", float(np.max(np.abs(svc.result_arrays["z"] / before - 1))), 0.0, 1e-12)
        data = json.loads((Path(tmp) / "impedance_sets" / f"{name}.json").read_text(encoding="utf-8"))
        await svc.handle({"action": "set_import", "data": data, "name": name})
        names = [s["name"] for s in svc.state()["sets"]]
        check_true("imported under a new name, listed", f"{name}-2" in names, str(names))
        await svc.handle({"action": "set_save", "name": "../escape", "comment": ""})
        check_true("a name with a path is refused", svc.level == "error", svc.message)

        print("6. Files")
        csv = svc.csv()
        check_true("CSV names the set", f"calibration set: {name}" in csv)
        await svc.handle({"action": "settings", "skip": {"thru": True}})
        check_true("CSV names the skipped thru", "skipped: thru" in svc.csv())
        check_true("ZMA: one line per point", len(svc.zma().strip().splitlines()) == f.size)
        tr = gw.files.traces(("impedance",)).get("impedance")
        check_true("Files trace present, naming the set and the skipped step",
                   tr is not None and name in tr["title"] and "skipped: thru" in tr["title"], tr["title"] if tr else "")
        await svc.handle({"action": "settings", "skip": {"thru": False}})

        print("7. Spot mode")
        await svc.handle({"action": "spot_start", "spot_hz": 1000.0, "spot_tau": 0.1})
        j_h, j_u1 = 6, 7
        d = gw.lockin_cfg["demods"]
        check_true("demodulator 8 on U1, demodulator 7 on U2 with its ratio to 8",
                   d[j_u1]["on"] and d[j_h]["on"] and d[j_h]["ratio_to"] == j_u1 and d[j_h]["a"] == 1 and
                   d[j_u1]["a"] == 0, str((d[j_h], d[j_u1])))
        check_true("the tone plays", gw.tone["on"])
        f1 = np.array([1000.0])
        fx1 = fx  # the same fixture at 1 kHz, from the interpolated steps
        h1 = complex(np.interp(np.log(1000.0), np.log(f), readings["device"].real) +
                     1j * np.interp(np.log(1000.0), np.log(f), readings["device"].imag))
        demods = [{"enabled": False, "settled": False, "overload": False, "ref_missing": False, "x": 0, "y": 0, "r": 0,
                   "phase": 0, "mean_x": 0, "mean_y": 0, "std_x": 0, "std_y": 0, "ref_hz": 0} for _ in range(8)]
        demods[j_h].update(enabled=True, settled=True, x=h1.real, y=h1.imag, mean_x=h1.real, mean_y=h1.imag,
                           std_x=1e-6, std_y=1e-6, ref_hz=1000.0)
        got = []
        orig = gw._broadcast

        async def capture(data, view=None, sockets=None):
            if view == "impedance":
                got.append(json.loads(data))
            await orig(data, view, sockets)
        gw._broadcast = capture
        await svc.on_lockin({"demods": demods})
        gw._broadcast = orig
        msg = next((g for g in got if g.get("type") == "impedance_spot"), None)
        res = IM.correct(mode, f1, np.array([h1]), {s: {"f": f, "h": readings[s]} for s in IM.STEPS}, fx1.r_spec,
                         std_spec, "line")
        check_true("a spot message is sent", msg is not None)
        if msg:
            check("spot |Z| against the sweep's correction at 1 kHz", msg["mean"]["abs"], float(abs(res["z"][0])), 1e-9)
            check_true("the spread is stated", msg["spread_ohm"] is not None and msg["spread_ohm"] > 0,
                       str(msg["spread_ohm"]))
        await svc.handle({"action": "spot_stop"})
        check_true("spot stopped: demodulators off, tone off", not d[j_h]["on"] and not d[j_u1]["on"] and
                   not gw.tone["on"])
        for s in IM.STEPS + ("device",):
            await svc.handle({"action": "clear", "role": s})

    print()
    print("FAILED: " + ", ".join(FAILED) if FAILED else "All impedance service checks passed.")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # the stated parameters carry Ω and °
    sys.exit(asyncio.run(run()))
