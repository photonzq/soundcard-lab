"""The gateway's side of the impedance page, /impedance (notes/framework/impedance_plan.md, Sections 8 and 8.1 to 8.2;
interfaces.md, Section 13.1): the fixture's settings, the calibration steps measured as stepped sines and stored with
their settings, the device's sweep corrected with them (scm_client.impedance), the spot mode on two lock-in
demodulators, the calibration sets in the data folder, and the result as CSV, ZMA and a Files-page trace.

The gateway creates it as `ImpedanceService(gateway)` and calls `handle` for each page message of type "impedance",
`on_fra_result` and `on_fra_status` from its poll of the FRA slot, and `on_lockin` with each lock-in snapshot."""
import json
import math
import re
import time
from pathlib import Path

import numpy as np
from aiohttp import web

from scm_client import impedance as IM
from scm_client import layout as L

ROLES = ("device",) + IM.STEPS
SPOT_DEMODS = (6, 7)  # demodulators 7 and 8 of the lock-in: U2 with its ratio to U1, and U1
SET_FORMAT = "soundcard-impedance-calibration"
SET_VERSION = 1
NAME_RE = re.compile(r"^[A-Za-z0-9._ -]{1,60}$")
# what each step belongs to (Section 5.7): the thru to the interface, the standards also to the fixture
INTERFACE_KEYS = ("sample_rate", "input_device", "u1", "u2", "input_type")
FIXTURE_KEYS = INTERFACE_KEYS + ("mode", "r")
KEY_NAMES = {"sample_rate": "the sample rate", "input_device": "the input device", "u1": "the input used as U1",
             "u2": "the input used as U2", "input_type": "input 2's type", "mode": "the mode", "r": "R"}


def _num(v, default):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    return f if math.isfinite(f) else default


def _list(a):
    """A float array as a JSON list, NaN and infinity as null."""
    return [float(v) if np.isfinite(v) else None for v in np.asarray(a, dtype=float)]


def _spec(m, old):
    """An entered R or load standard (Eq. 30): {"ohm", "extra": none | c | l, "c_pf", "l_nh"}."""
    if not isinstance(m, dict):
        return old
    out = dict(old)
    out["ohm"] = max(1e-3, _num(m.get("ohm"), old["ohm"]))
    if m.get("extra") in ("none", "c", "l"):
        out["extra"] = m["extra"]
    out["c_pf"] = max(0.0, _num(m.get("c_pf"), old["c_pf"]))
    out["l_nh"] = max(0.0, _num(m.get("l_nh"), old["l_nh"]))
    return out


def spec_text(s):
    t = IM._ohm(s["ohm"])
    if s.get("extra") == "c":
        t += f" || {s['c_pf']:g} pF"
    elif s.get("extra") == "l":
        t += f" + {s['l_nh']:g} nH"
    return t


class ImpedanceService:
    def __init__(self, gw):
        self.gw = gw
        self.cfg = {"mode": "series", "u1": 0, "u2": 1, "input_type": "line", "outputs": 1, "dbfs": -20.0,
                    "low_hz": 20.0, "high_hz": 20000.0, "points": 31, "settle_ms": 70.0, "dwell_ms": 240.0,
                    "r": {"ohm": 100.0, "extra": "none", "c_pf": 0.0, "l_nh": 0.0},
                    "std": {"ohm": 100.0, "extra": "none", "c_pf": 0.0, "l_nh": 0.0},
                    "skip": {s: False for s in IM.STEPS}, "interp": "linear",
                    "spot_hz": 1000.0, "spot_tau": 0.1, "set_name": "", "set_comment": ""}
        self.steps = {s: None for s in IM.STEPS}   # each: f, h (complex array), coherence, measured_at, settings, check
        self.device = None                         # the device's sweep: f, h, coherence, measured_at, settings, run
        self.pending = None                        # {"run", "role"} of the stepped sine started from this page
        self.result = None                         # the corrected sweep as sent to the page (a dict)
        self.result_arrays = None                  # its arrays, for the files
        self.spot = {"on": False, "tone_was_on": False, "message": ""}
        self.spot_last = None
        self.last_status = None
        self.message, self.level = "", "ok"
        self.sets = []
        self.sets_listed = False

    # ---- settings and state ----------------------------------------------------------------------------------------

    def _settings_now(self):
        """The settings a measurement belongs to (Section 5.7)."""
        st = self.gw.input_info()
        return {"mode": self.cfg["mode"], "u1": self.cfg["u1"], "u2": self.cfg["u2"],
                "input_type": self.cfg["input_type"], "r": dict(self.cfg["r"]), "outputs": self.cfg["outputs"],
                "dbfs": self.cfg["dbfs"], "sample_rate": st.get("rate"), "input_device": st.get("device"),
                "output_device": st.get("output_device")}

    def _differs(self, step, settings):
        now = self._settings_now()
        keys = INTERFACE_KEYS if step == "thru" else FIXTURE_KEYS
        out = []
        for k in keys:
            a, b = settings.get(k), now.get(k)
            if k == "r":
                if a is None or b is None or spec_text(a) != spec_text(b):
                    out.append(f"R was {spec_text(a) if a else 'unknown'}")
            elif a != b:
                out.append(f"{KEY_NAMES[k]} was {a}")
        return out

    def _used(self):
        """The steps that enter the correction: measured and not skipped."""
        return [s for s in IM.STEPS if not self.cfg["skip"][s] and self.steps[s] is not None]

    def state(self):
        if not self.sets_listed:
            self._list_sets()
        steps = {}
        for s in IM.STEPS:
            r = self.steps[s]
            steps[s] = {"measured": r is not None, "skipped": self.cfg["skip"][s],
                        "measured_at": r["measured_at"] if r else None,
                        "points": int(len(r["f"])) if r else 0,
                        "f_lo": float(np.nanmin(r["f"])) if r else None, "f_hi": float(np.nanmax(r["f"])) if r else None,
                        "check": r.get("check", "") if r else "", "differs": self._differs(s, r["settings"]) if r else [],
                        "found": r.get("found", "") if r else ""}
        return {"cfg": self.cfg, "steps": steps, "used": self._used(),
                "pending": self.pending["role"] if self.pending else None,
                "device": {"measured_at": self.device["measured_at"], "run": self.device["run"],
                           "differs": self._device_differs()} if self.device else None,
                "spot": {"on": self.spot["on"], "message": self.spot["message"], "demods": [j + 1 for j in SPOT_DEMODS]},
                "sets": self.sets, "message": self.message, "level": self.level,
                "input_types": IM.INPUT_TYPES, "limits": IM.LIMITS}

    def _device_differs(self):
        if not self.device:
            return []
        a, b = self.device["settings"], self._settings_now()
        return [f"{KEY_NAMES[k]} was {a.get(k)}" for k in ("sample_rate", "mode", "u1", "u2", "input_type")
                if a.get(k) != b.get(k)]

    def _say(self, text, level="ok"):
        self.message, self.level = text, level
        self.gw.state_dirty = True

    # ---- messages from the page ------------------------------------------------------------------------------------

    async def handle(self, m):
        act = m.get("action")
        try:
            if act == "settings":
                self._settings(m)
                await self._recompute()
            elif act == "measure":
                await self._measure(m.get("role"))
            elif act == "cancel":
                r = await self.gw._cmd(L.CMD_FRA_CANCEL)
                self._say(r["reply"], "ok" if self.gw._ok(r) else "error")
            elif act == "clear":
                role = m.get("role")
                if role in IM.STEPS:
                    self.steps[role] = None
                    self._say(f"The {role} reading was cleared.")
                elif role == "device":
                    self.device = None
                    self._say("The device's sweep was cleared.")
                await self._recompute()
            elif act == "spot_start":
                self._settings(m)
                await self._spot_start()
            elif act == "spot_stop":
                await self._spot_stop()
            elif act == "set_save":
                self._set_save(str(m.get("name", "")).strip(), str(m.get("comment", "")))
            elif act == "set_load":
                self._set_load(str(m.get("name", "")), bool(m.get("keep_thru")))
                await self._recompute()
            elif act == "set_delete":
                self._set_delete(str(m.get("name", "")))
            elif act == "set_import":
                self._set_import(m.get("data"), str(m.get("name", "")).strip())
            elif act == "hello":
                await self._send_result(sockets=[m.get("_socket")])
        except (OSError, ValueError, KeyError, TypeError) as e:
            self._say(f"{act}: {e}", "error")
        self.gw.state_dirty = True

    def _settings(self, m):
        c = self.cfg
        if m.get("mode") in IM.MODES:
            c["mode"] = m["mode"]
        for k in ("u1", "u2", "points"):
            if k in m:
                c[k] = int(_num(m[k], c[k]))
        c["points"] = int(min(max(c["points"], 2), 127))
        if m.get("input_type") in IM.INPUT_TYPES:
            c["input_type"] = m["input_type"]
        if "outputs" in m:
            mask = int(_num(m["outputs"], c["outputs"])) & 0xFFFFFFFF
            if mask:
                c["outputs"] = mask
        for k, lo, hi in (("dbfs", -75.0, 0.0), ("low_hz", 1.0, 1e6), ("high_hz", 1.0, 1e6), ("settle_ms", 10.0, 2000.0),
                          ("dwell_ms", 50.0, 2000.0), ("spot_hz", 1.0, 1e6), ("spot_tau", 1e-3, 100.0)):
            if k in m:
                c[k] = min(max(_num(m[k], c[k]), lo), hi)
        if "r" in m:
            c["r"] = _spec(m["r"], c["r"])
        if "std" in m:
            c["std"] = _spec(m["std"], c["std"])
        if isinstance(m.get("skip"), dict):
            for s in IM.STEPS:
                if s in m["skip"]:
                    c["skip"][s] = bool(m["skip"][s])
        if m.get("interp") in ("linear", "pchip"):
            c["interp"] = m["interp"]

    # ---- the stepped sine ------------------------------------------------------------------------------------------

    async def _measure(self, role):
        gw, c = self.gw, self.cfg
        if role not in ROLES:
            raise ValueError("no such step")
        if self.spot["on"]:
            self._say("Stop the spot measurement first: it plays the tone on the fixture.", "error")
            return
        if c["u1"] == c["u2"]:
            self._say("U1 and U2 must be different inputs.", "error")
            return
        if c["low_hz"] >= c["high_hz"]:
            self._say("The stop frequency must be above the start frequency.", "error")
            return
        mask = c["outputs"] & 0xFFFFFFFF
        lowest = (mask & -mask).bit_length() - 1
        packed = (mask << 32) | lowest
        if packed >= 1 << 63:
            packed -= 1 << 64
        args = (c["low_hz"], c["high_hz"], c["dbfs"], c["settle_ms"] / 1000, c["dwell_ms"] / 1000, 0.0)
        # input 1 of the fixture (U1) is the stepped sine's reference, U2 its response: H1 = U2/U1 (Section 8)
        iargs = (c["points"], packed, c["u2"], c["u1"])
        r = await gw._cmd(L.CMD_FRA_START, args=args, iargs=iargs)
        if gw._ok(r):
            self.pending = {"run": int(r["results"][0]), "role": role, "settings": self._settings_now()}
            gw.fra_outputs = mask
            warning = gw._fra_warning(mask)
            what = "the device" if role == "device" else f"the {role}"
            self._say(f"Measuring {what}: {int(r['results'][1])} steps." + (" " + warning if warning else ""))
        else:
            self._say(f"The sweep was refused: {r['reply']}", "error")

    async def on_fra_status(self, status):
        """The FRA's status as the gateway polls it; forwarded to the impedance page with the role."""
        p = self.pending
        if p is not None and status.get("run") == p["run"] and status.get("phase") in ("failed", "cancelled"):
            self.pending = None
            self._say(f"The {p['role']} sweep {status['phase']}: {status.get('message', '')}",
                      "error" if status["phase"] == "failed" else "ok")
        msg = dict(status, type="impedance_status", role=p["role"] if p and p["run"] == status.get("run") else None)
        self.last_status = msg
        await self.gw._broadcast(json.dumps(msg), "impedance")

    async def on_fra_result(self, run, rows, info):
        """A stepped-sine result read from the FRA slot: stored when this page started it."""
        p = self.pending
        if p is None or run != p["run"]:
            return
        self.pending = None
        if info.get("reference") != p["settings"]["u1"] or info.get("response") != p["settings"]["u2"]:
            self._say("The result's inputs are not the ones asked for; it was not used.", "error")
            return
        f, h, coh = IM.from_fra_rows(rows)
        reading = {"f": f, "h": h, "coherence": coh, "measured_at": time.time(), "settings": p["settings"], "run": run}
        role = p["role"]
        if role == "device":
            self.device = reading
            missing = int(np.sum(~np.isfinite(h)))
            self._say(f"The device's sweep is in (run {run})" + (f"; {missing} points had too little signal." if missing
                                                                   else "."))
        else:
            other = {"open": "short", "short": "open"}.get(role)
            if other and self.steps[other] is not None and self.steps[other]["settings"]["mode"] == self.cfg["mode"]:
                o, s = (reading, self.steps["short"]) if role == "open" else (self.steps["open"], reading)
                reason = IM.swap_check(self.cfg["mode"], o["h"], s["h"])
                if reason:  # Section 5.6: refused, with the reason
                    self._say(f"The {role} was refused: {reason}", "error")
                    await self._recompute()
                    return
            self.steps[role] = reading
            self.cfg["skip"][role] = False
            self._say(f"The {role} is in (run {run}).")
        await self._recompute()

    # ---- the correction --------------------------------------------------------------------------------------------

    def _correct(self, f, h_m):
        used = self._used()
        steps = {s: ({"f": self.steps[s]["f"], "h": self.steps[s]["h"]} if s in used else None) for s in IM.STEPS}
        c = self.cfg
        return IM.correct(c["mode"], f, h_m, steps, c["r"], c["std"], c["input_type"], c["interp"]), used

    def _step_findings(self):
        """Each measured step's parameter at 1 kHz (Table 2), and the checks of Section 5.7, with the steps in use."""
        grids = [self.steps[s]["f"] for s in IM.STEPS if self.steps[s] is not None]
        for s in IM.STEPS:
            if self.steps[s] is not None:
                self.steps[s]["found"] = ""
                self.steps[s]["check"] = ""
        if not grids:
            return
        f = np.array([1000.0])
        res, used = self._correct(f, np.ones(1, complex))
        w = 2 * np.pi * 1000.0
        found = {}
        h_thru = complex(res["h_thru"][0])
        found["thru"] = (f"gain ratio {20 * math.log10(abs(h_thru)):+.3f} dB, phase "
                         f"{math.degrees(math.atan2(h_thru.imag, h_thru.real)):+.3f}°")
        y = complex(res["y"][0])
        name = "Y_sh" if self.cfg["mode"] == "series" else "Y_p"
        found["open"] = (f"{name}: {IM._ohm(1 / y.real) if y.real > 0 else 'no conductance'} in parallel with "
                         f"{y.imag / w * 1e12:.4g} pF")
        zl = complex(res["z_l"][0])
        found["short"] = f"Z_L: {IM._ohm(zl.real)} with {zl.imag / w * 1e9:.4g} nH"
        rp = complex(res["r_eff"][0])
        found["load"] = f"R': {IM._ohm(abs(rp))} at {math.degrees(math.atan2(rp.imag, rp.real)):+.3f}°"
        not_physical = "thru" not in used and "load" in used
        for s in used:
            self.steps[s]["found"] = found[s] + (" at 1 kHz" if not not_physical or s == "thru"
                                                 else " at 1 kHz (not physical: the thru is skipped)")
        # the checks over each step's own range
        fg = np.unique(np.concatenate([np.asarray(g, float) for g in grids]))
        fg = fg[np.isfinite(fg) & (fg > 0)]
        if len(fg):
            res_g, used_g = self._correct(fg, np.ones(fg.shape, complex))
            checks = {} if not_physical else IM.step_checks(self.cfg["mode"], res_g, self.cfg["r"],
                                                            self.cfg["input_type"], used_g)
            for s, text in checks.items():
                self.steps[s]["check"] = text

    async def _recompute(self):
        self._step_findings()
        if self.device is None:
            self.result = self.result_arrays = None
        else:
            f, h, coh = self.device["f"], self.device["h"], self.device["coherence"]
            res, used = self._correct(f, h)
            rate = self.device["settings"].get("sample_rate")
            bits = IM.flags(self.cfg["mode"], f, res, self.cfg["r"]["ohm"], coherence=coh, sample_rate=rate,
                            steps_used=used)
            rep = IM.representations(f, res["z"])
            skipped = [s for s in IM.STEPS if s not in used]
            self.result_arrays = {"f": f, "z": res["z"], "h": h, "coherence": coh, "flags": bits, "used": used,
                                  "skipped": skipped}
            self.result = {
                "type": "impedance_result", "run": self.device["run"], "measured_at": self.device["measured_at"],
                "mode": self.cfg["mode"], "r": self.cfg["r"], "std": self.cfg["std"], "used": used, "skipped": skipped,
                "set_name": self.cfg["set_name"], "f": _list(f), "z_re": _list(res["z"].real),
                "z_im": _list(res["z"].imag), "raw_re": _list(res["z_raw"].real), "raw_im": _list(res["z_raw"].imag),
                "coherence": _list(coh), "flags": [int(b) for b in bits], "h_re": _list(h.real), "h_im": _list(h.imag),
                "rep": {k: _list(v) for k, v in rep.items()},
                "params": {"r_eff_re": _list(res["r_eff"].real), "r_eff_im": _list(res["r_eff"].imag),
                           "y_re": _list(res["y"].real), "y_im": _list(res["y"].imag),
                           "z_l_re": _list(res["z_l"].real), "z_l_im": _list(res["z_l"].imag),
                           "h_thru_re": _list(res["h_thru"].real), "h_thru_im": _list(res["h_thru"].imag)},
                "flag_names": {str(k): v for k, v in IM.FLAG_NAMES.items()}}
        await self._send_result()
        self.gw.state_dirty = True

    async def _send_result(self, sockets=None):
        msg = self.result if self.result is not None else {"type": "impedance_result", "f": []}
        data = json.dumps(msg, allow_nan=False)
        if sockets is None:
            await self.gw._broadcast(data, "impedance")
        else:
            await self.gw._broadcast(data, sockets=[s for s in sockets if s is not None])

    # ---- the spot mode: two lock-in demodulators and the tone (Section 8, item 2) --------------------------------

    async def _spot_start(self):
        gw, c = self.gw, self.cfg
        if self.pending is not None or gw.fra_phase in ("aligning", "measuring"):
            self._say("A sweep is running: wait for it or cancel it first.", "error")
            return
        if c["u1"] == c["u2"]:
            self._say("U1 and U2 must be different inputs.", "error")
            return
        self.spot["tone_was_on"] = bool(gw.tone.get("on"))
        await gw._tone({"freq_hz": c["spot_hz"], "dbfs": c["dbfs"], "channels": c["outputs"], "lock_fft_bin": False,
                        "on": True})
        if not gw.tone.get("on"):
            self._say(f"The tone did not start: {gw.tone.get('message', '')}", "error")
            return
        base = {"input": "single", "ref": "generator", "ref_index": 0, "harmonic": 1, "phase_deg": 0.0, "poles": 4,
                "tau": c["spot_tau"], "periods": 0}
        j_h, j_u1 = SPOT_DEMODS
        await gw._lockin_message({"action": "set", "index": j_u1, "settings": dict(base, a=c["u1"], ratio_to=-1)})
        await gw._lockin_message({"action": "set", "index": j_h, "settings": dict(base, a=c["u2"], ratio_to=j_u1)})
        d = gw.lockin_cfg["demods"]
        if d[j_h]["on"] and d[j_u1]["on"]:
            self.spot.update(on=True, message=f"Demodulators {j_h + 1} and {j_u1 + 1} of the lock-in measure "
                                              f"U2/U1 at {gw.tone['freq_hz']:.6g} Hz; the tone plays on the outputs "
                                              "chosen.")
            self.spot_last = None
            self._say("Spot measurement started.")
        else:
            self.spot["message"] = gw.lockin_cfg.get("message", "")
            self._say(f"The lock-in refused the spot measurement: {self.spot['message']}", "error")
            await self._spot_stop(quiet=True)

    async def _spot_stop(self, quiet=False):
        gw = self.gw
        for j in SPOT_DEMODS:
            if gw.lockin_cfg["demods"][j]["on"]:
                await gw._lockin_message({"action": "off", "index": j})
        if gw.tone.get("on") and not self.spot["tone_was_on"]:
            await gw._tone({"on": False})
        self.spot["on"] = False
        if not quiet:
            self._say("Spot measurement stopped.")

    async def on_lockin(self, snap):
        """A lock-in snapshot: with the spot mode on, the ratio U2/U1 of demodulator 7 corrected as a sweep point."""
        if not self.spot["on"] or snap is None:
            return
        d = snap["demods"][SPOT_DEMODS[0]]
        if not d["enabled"]:
            return
        f = d["ref_hz"]
        h_now = complex(d["x"], d["y"])
        h_mean = complex(d["mean_x"], d["mean_y"])
        sd = math.hypot(d["std_x"], d["std_y"])
        fa = np.array([f, f], dtype=float)
        res, used = self._correct(fa, np.array([h_now, h_mean], complex))
        z = res["z"]
        # the spread of Z from the spread of the ratio, to first order: |dZ/dH_m| times the ratio's standard deviation
        eps = max(abs(h_mean), 1e-12) * 1e-6
        z_eps = self._correct(fa[:1], np.array([h_mean + eps], complex))[0]["z"][0]
        dzdh = abs((z_eps - z[1]) / eps)
        rep = IM.representations(fa, z)
        bits = IM.flags(self.cfg["mode"], fa, res, self.cfg["r"]["ohm"], sample_rate=self.gw.input_info().get("rate"))
        msg = {"type": "impedance_spot", "freq_hz": f, "settled": d["settled"], "overload": d["overload"],
               "ref_missing": d["ref_missing"], "now": {k: _list(v[:1])[0] for k, v in rep.items()},
               "mean": {k: _list(v[1:2])[0] for k, v in rep.items()},
               "z_re": float(z[0].real) if np.isfinite(z[0]) else None,
               "z_im": float(z[0].imag) if np.isfinite(z[0]) else None,
               "spread_ohm": float(dzdh * sd) if np.isfinite(dzdh * sd) else None,
               "window_s": self.gw.lockin_cfg.get("stats_window"), "flags": int(bits[1]), "used": used,
               "time": time.time()}
        self.spot_last = msg
        await self.gw._broadcast(json.dumps(msg, allow_nan=False), "impedance")

    # ---- calibration sets (Section 8.2) ----------------------------------------------------------------------------

    @property
    def folder(self):
        return Path(self.gw.files.folder) / "impedance_sets"

    def _path(self, name):
        if not NAME_RE.match(name) or name.strip(" .") != name:
            raise ValueError("a name of letters, digits, spaces, dots, dashes and underscores, up to 60 characters")
        return self.folder / f"{name}.json"

    def _list_sets(self):
        out = []
        try:
            for p in sorted(self.folder.glob("*.json")):
                try:
                    d = json.loads(p.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                if d.get("format") != SET_FORMAT:
                    continue
                out.append({"name": p.stem, "comment": d.get("comment", ""), "saved_at": d.get("saved_at"),
                            "mode": d.get("cfg", {}).get("mode"),
                            "steps": [s for s in IM.STEPS if (d.get("steps") or {}).get(s)]})
        except OSError:
            pass
        self.sets = out
        self.sets_listed = True

    def set_record(self, name, comment):
        steps = {}
        for s in IM.STEPS:
            r = self.steps[s]
            steps[s] = None if r is None else {
                "f": _list(r["f"]), "re": _list(r["h"].real), "im": _list(r["h"].imag), "coherence": _list(r["coherence"]),
                "measured_at": r["measured_at"], "settings": r["settings"], "run": r.get("run")}
        keep = ("mode", "u1", "u2", "input_type", "outputs", "dbfs", "low_hz", "high_hz", "points", "settle_ms",
                "dwell_ms", "r", "std", "skip", "interp")
        return {"format": SET_FORMAT, "version": SET_VERSION, "name": name, "comment": comment,
                "saved_at": time.time(), "settings": self._settings_now(),
                "cfg": {k: self.cfg[k] for k in keep}, "steps": steps}

    def _set_save(self, name, comment):
        p = self._path(name)
        if not any(self.steps[s] is not None for s in IM.STEPS):
            raise ValueError("no step has been measured")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self.set_record(name, comment), indent=1, allow_nan=False), encoding="utf-8")
        self.cfg["set_name"], self.cfg["set_comment"] = name, comment
        self._list_sets()
        self._say(f"Saved the calibration set {name}.")

    def _apply(self, d, keep_thru):
        if d.get("format") != SET_FORMAT or int(d.get("version", 0)) > SET_VERSION:
            raise ValueError("not a calibration set of this program")
        c = d.get("cfg", {})
        self._settings({k: v for k, v in c.items() if k != "skip"} | {"skip": c.get("skip", {})})
        for s in IM.STEPS:
            if s == "thru" and keep_thru:
                continue
            r = (d.get("steps") or {}).get(s)
            if not r:
                self.steps[s] = None
                continue
            f = np.array([np.nan if v is None else v for v in r["f"]], float)
            re_ = np.array([np.nan if v is None else v for v in r["re"]], float)
            im_ = np.array([np.nan if v is None else v for v in r["im"]], float)
            coh = np.array([np.nan if v is None else v for v in (r.get("coherence") or [None] * len(f))], float)
            if not (len(f) == len(re_) == len(im_)):
                raise ValueError(f"the {s} reading is incomplete")
            self.steps[s] = {"f": f, "h": re_ + 1j * im_, "coherence": coh, "measured_at": r.get("measured_at"),
                             "settings": r.get("settings") or {}, "run": r.get("run")}

    def _set_load(self, name, keep_thru):
        d = json.loads(self._path(name).read_text(encoding="utf-8"))
        self._apply(d, keep_thru)
        self.cfg["set_name"], self.cfg["set_comment"] = name, d.get("comment", "")
        self._say(f"Loaded the calibration set {name}" + (", keeping the present thru." if keep_thru else ".") +
                  " Settings that differ from the present ones are marked at each step.")

    def _set_delete(self, name):
        p = self._path(name)
        p.unlink()
        self._list_sets()
        self._say(f"Deleted the calibration set {name}.")

    def _set_import(self, data, name):
        if not isinstance(data, dict) or data.get("format") != SET_FORMAT:
            raise ValueError("the file is not a calibration set of this program")
        name = name or str(data.get("name", "")) or "imported"
        base, k = name, 2
        while self._path(name).exists():
            name, k = f"{base}-{k}", k + 1
        data = dict(data, name=name)
        self._path(name).parent.mkdir(parents=True, exist_ok=True)
        self._path(name).write_text(json.dumps(data, indent=1), encoding="utf-8")
        self._list_sets()
        self._say(f"Imported the calibration set as {name}; load it to use it.")

    # ---- the result as files ---------------------------------------------------------------------------------------

    def header_lines(self):
        a, c = self.result_arrays, self.cfg
        t = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(self.device["measured_at"]))
        return [f"impedance sweep, run {self.device['run']}, measured {t}",
                f"mode: {c['mode']}; R: {spec_text(c['r'])}; load standard: {spec_text(c['std'])}; "
                f"input 2: {c['input_type']}; U1 input {c['u1'] + 1}, U2 input {c['u2'] + 1}",
                f"calibration set: {c['set_name'] or '(not saved)'}; steps used: {', '.join(a['used']) or 'none'}; "
                f"skipped: {', '.join(a['skipped']) or 'none'}",
                f"interpolation: {c['interp']}; flags: " + "; ".join(f"{k}={v}" for k, v in IM.FLAG_NAMES.items())]

    def csv(self):
        a = self.result_arrays
        return IM.csv_text(a["f"], a["z"], a["h"], a["coherence"], a["flags"], self.header_lines())

    def zma(self):
        a = self.result_arrays
        return IM.zma_text(a["f"], a["z"])

    def trace(self):
        """The corrected sweep as a Files-page trace (a table), naming the set and the skipped steps."""
        a = self.result_arrays
        if a is None:
            return None
        rep = IM.representations(a["f"], a["z"])
        cols = ["frequency_hz", "re_ohm", "im_ohm", "abs_ohm", "phase_deg", "rs_ohm", "xs_ohm", "cs_f", "ls_h",
                "gp_s", "bp_s", "cp_f", "lp_h", "rp_ohm", "q", "d", "coherence", "flags"]
        keys = ["rs", "xs", "cs", "ls", "gp", "bp", "cp", "lp", "rp", "q", "d"]
        rows = []
        for i, f in enumerate(a["f"]):
            z = complex(a["z"][i])
            rows.append([float(f), z.real, z.imag, float(rep["abs"][i]), float(rep["phase_deg"][i])] +
                        [float(rep[k][i]) for k in keys] + [float(a["coherence"][i]), int(a["flags"][i])])
        c = self.cfg
        info = {"mode": c["mode"], "r": spec_text(c["r"]), "load_standard": spec_text(c["std"]),
                "input_type": c["input_type"], "u1": c["u1"], "u2": c["u2"], "calibration_set": c["set_name"],
                "steps_used": a["used"], "steps_skipped": a["skipped"], "run": self.device["run"],
                "flags": {str(k): v for k, v in IM.FLAG_NAMES.items()}, "interpolation": c["interp"]}
        return {"kind": "table", "title": f"Impedance, run {self.device['run']}, {c['mode']} mode, corrected with "
                f"{', '.join(a['used']) or 'no step'}" + (f" (skipped: {', '.join(a['skipped'])})" if a["skipped"] else "")
                + f", calibration set {c['set_name'] or '(not saved)'}", "unit": "", "columns": cols, "rows": rows,
                "info": info}

    def add_routes(self, app, web_dir):
        async def page(request):
            return web.FileResponse(Path(web_dir) / "impedance.html", headers={"Cache-Control": "no-store"})

        def stamp():
            return time.strftime("%Y%m%d-%H%M%S", time.localtime(self.device["measured_at"]))

        async def result_csv(request):
            if self.result_arrays is None:
                raise web.HTTPNotFound(text="No impedance sweep yet.")
            return web.Response(text=self.csv(), content_type="text/csv", headers={
                "Content-Disposition": f'attachment; filename="impedance-{stamp()}.csv"'})

        async def result_zma(request):
            if self.result_arrays is None:
                raise web.HTTPNotFound(text="No impedance sweep yet.")
            return web.Response(text=self.zma(), content_type="text/plain", headers={
                "Content-Disposition": f'attachment; filename="impedance-{stamp()}.zma"'})

        async def set_file(request):
            name = request.match_info["name"]
            try:
                p = self._path(name)
            except ValueError:
                raise web.HTTPNotFound()
            if not p.exists():
                raise web.HTTPNotFound()
            return web.Response(body=p.read_bytes(), content_type="application/json", headers={
                "Content-Disposition": f'attachment; filename="impedance-set-{name}.json"'})

        async def current_set(request):
            name = self.cfg["set_name"] or "unsaved"
            return web.Response(text=json.dumps(self.set_record(name, self.cfg["set_comment"]), indent=1,
                                                allow_nan=False), content_type="application/json", headers={
                "Content-Disposition": f'attachment; filename="impedance-set-{name}.json"'})

        app.router.add_get("/impedance", page)
        app.router.add_get("/impedance/result.csv", result_csv)
        app.router.add_get("/impedance/result.zma", result_zma)
        app.router.add_get("/impedance/set/current.json", current_set)
        app.router.add_get("/impedance/sets/{name}.json", set_file)

    async def page_opened(self, ws):
        """A page asked for the impedance view: the latest result at once."""
        await self._send_result(sockets=[ws])
        if self.last_status is not None:
            await self.gw._broadcast(json.dumps(self.last_status), sockets=[ws])
        if self.spot_last is not None:
            await self.gw._broadcast(json.dumps(self.spot_last, allow_nan=False), sockets=[ws])

