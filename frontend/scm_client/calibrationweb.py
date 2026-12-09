"""The gateway's calibration (notes/framework/interfaces.md, Section 22): the calibration files in the data folder's
`calibration` folder, the procedures of the Calibration page, the IIR equaliser of each input channel that the
gateway loads with the input filter, the factors and offsets the pages convert with, the correction of FRA results and
lock-in values on the raw input, and the routes /calibration, its CSV parts and its JSON files. Created by the
gateway: CalibrationService(gateway); the calculations are in calibration.py."""
import asyncio
import json
import math
import re
import time
from pathlib import Path

import numpy as np
from aiohttp import web

from . import calibration as C
from . import levelsweep as LS
from .reader import copy_range

NAME_RE = re.compile(r"^[A-Za-z0-9 ._-]{1,60}$")
CURRENT = "current.txt"  # the name of the file in force


def _text(b):
    return bytes(b).split(b"\0", 1)[0].decode("utf-8", errors="replace")


def _num(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


class CalibrationService:
    def __init__(self, gw):
        self.gw = gw
        self.cal = C.new_file()
        self.message = ""
        self.reading = None  # the last read: input, freq_hz, x_rms_fs, level_dbfs, at
        self.eq = {}  # input channel -> the equaliser's design (calibration.design_equaliser) and its "fs"
        self._load_current()

    # ---- files ------------------------------------------------------------------------------------------------------
    @property
    def folder(self):
        return Path(self.gw.files.folder) / "calibration"

    def _path(self, name):
        if not NAME_RE.match(name or "") or name.strip(" .") != name:
            raise ValueError("a name of letters, digits, spaces, dots, dashes and underscores, up to 60 characters")
        return self.folder / f"{name}.json"

    def _files(self):
        out = []
        try:
            for p in sorted(self.folder.glob("*.json")):
                try:
                    if json.loads(p.read_text(encoding="utf-8")).get("format") == C.FORMAT:
                        out.append(p.stem)
                except (OSError, ValueError):
                    continue
        except OSError:
            pass
        return out

    def _load_current(self):
        try:
            name = (self.folder / CURRENT).read_text(encoding="utf-8").strip()
            self.cal = C.check_file(json.loads(self._path(name).read_text(encoding="utf-8")))
            self._restore_eq()
        except (OSError, ValueError):
            self.cal = C.new_file()

    def _save(self, name):
        p = self._path(name)
        p.parent.mkdir(parents=True, exist_ok=True)
        self.cal["name"] = name
        p.write_text(json.dumps(self.cal, indent=1), encoding="utf-8")
        (self.folder / CURRENT).write_text(name, encoding="utf-8")

    def _restore_eq(self):
        """The equalisers kept in the file, valid at the rate they were designed for."""
        self.eq = {}
        for e in self.cal["inputs"]:
            c = e.get("curve") or {}
            if c.get("sos"):
                self.eq[e["channel"]] = {"sos": np.array(c["sos"], dtype=float), "max_error_db": c.get("max_error_db"),
                                         "fs": c.get("fs"), "f": None}

    # ---- what the rest of the gateway uses ------------------------------------------------------------------------
    def _entry(self, kind, ch):
        for e in self.cal["outputs" if kind == "output" else "inputs"]:
            if e["channel"] == ch:
                return e
        return None

    def k(self, kind, ch):
        e = self._entry(kind, ch)
        return e.get("k_v_per_fs") if e else None

    def fs_spl(self, ch):
        e = self._entry("input", ch)
        return e.get("fs_spl_db") if e else None

    def compensation_on(self):
        return bool(self.cal["compensation"]["on"])

    def _fs(self):
        return float(self.gw.stream.rate) if self.gw.stream is not None else 0.0

    def eq_rows(self, ch):
        """The equaliser's sections of an input channel for the filter's load (code 90 rows), or [] when the
        compensation is off or the channel has none at the input's rate."""
        d = self.eq.get(ch)
        if not self.compensation_on() or d is None or abs((d.get("fs") or 0.0) - self._fs()) > 0.5:
            return []
        return [(float(s[0]), float(s[1]), float(s[2]), float(s[4]), float(s[5])) for s in d["sos"]]

    def _stale(self):
        """Input channels with a curve whose equaliser was designed for another rate, or not yet."""
        fs = self._fs()
        return [e["channel"] for e in self.cal["inputs"] if e.get("curve") and
                abs(((self.eq.get(e["channel"]) or {}).get("fs") or 0.0) - fs) > 0.5]

    def needs_reload(self):
        """True when the compensation is on and an equaliser must be designed for the input's present rate."""
        return self.compensation_on() and self._fs() > 0 and bool(self._stale())

    async def refresh_for_rate(self):
        """Design again every equaliser made for another rate (the gateway loads them next)."""
        if not self.compensation_on() or self._fs() <= 0:
            return
        for ch in self._stale():
            try:
                await self._design(ch, reload=False)
            except ValueError as e:
                self.message = str(e)

    def eq_response(self, ch, f):
        f = np.atleast_1d(np.asarray(f, dtype=float))
        rows = self.eq_rows(ch)
        if not rows:
            return np.ones(f.shape, dtype=complex)
        return C.response(self.eq[ch]["sos"], f, self._fs())

    def lockin_factor(self, ch, f_hz):
        """[re, im] of K_in H_eq(f): turns a demodulator's X + iY in FS into compensated volts (Section 22.6)."""
        k = self.k("input", ch)
        if k is None or not (f_hz and f_hz > 0):
            return None
        h = complex(self.eq_response(ch, [f_hz])[0]) * k
        return [h.real, h.imag]

    def eq_sos(self, ch):
        """The input channel's equaliser as loaded in the engine (an (n, 6) array), or None."""
        return self.eq[ch]["sos"] if self.eq_rows(ch) else None

    def compensate(self, ch, y, pre):
        """A block of the raw input made as the compensated input reads it (Section 22.2): run through the channel's
        equaliser from the steady state of its first frame, the first `pre` frames (a pre-roll taken from before the
        block, in which the start fades) then dropped. Without an equaliser the block from `pre` on as it is."""
        sos = self.eq_sos(ch)
        y = np.asarray(y, dtype=np.float64)
        if sos is None or y.size == 0:
            return y[pre:]
        from scipy import signal
        out, _ = signal.sosfilt(sos, y, zi=signal.sosfilt_zi(sos) * y[0])
        return out[pre:]

    def gate_correct(self, result, filtered):
        """A gated response of the swept measurement's impulse on the raw input times H_eq,response / H_eq,reference
        (H_eq,reference = 1 against the generator), as fra_correct does for the stepped sine; one on the filtered input
        already holds the equaliser."""
        response, ref = int(result.get("response", -1)), int(result.get("reference", -1))
        if filtered or response < 0 or (not self.eq_rows(response) and (ref < 0 or not self.eq_rows(ref))):
            return result
        f = np.asarray(result["rows"][0], dtype=float)
        h = self.eq_response(response, f) / (self.eq_response(ref, f) if ref >= 0 else 1.0)
        db = 20 * np.log10(np.maximum(np.abs(h), 1e-300))
        deg = np.degrees(np.angle(h))

        def shift(row, wrap):
            out = []
            for v, d in zip(row, deg):
                if v is None:
                    out.append(None)
                else:
                    out.append(float((v + d + 180.0) % 360.0 - 180.0) if wrap else float(v + d))
            return out
        rows = [result["rows"][0], (np.asarray(result["rows"][1], dtype=float) + db).tolist(),
                shift(result["rows"][2], True)]
        return {**result, "rows": rows, "unwrapped_phase_deg": shift(result["unwrapped_phase_deg"], False),
                "equaliser_corrected": True}

    def filter_compensation(self):
        """The state's filter.compensation (Section 22.2): per input channel with an equaliser, whether it is loaded,
        its biquads and its largest error."""
        return {str(c): {"on": bool(self.eq_rows(c)), "biquads": len(d["sos"]),
                         "max_error_db": d.get("max_error_db")} for c, d in sorted(self.eq.items())}

    def lockin_cal(self, demods, cfg):
        """Per demodulator of the lock-in snapshot, the factor [re, im] that turns its X + iY in FS rms into V rms,
        K_in H_eq(h f_r) at its frequency `ref_hz` (Section 22.6), or None: for a demodulator the gateway has not set
        (one on since before the gateway started, whose input it does not know), for a ratio, for an input without K,
        and for the difference of two inputs whose factors differ by more than 1 % (their difference has no single
        scale)."""
        out = []
        for d, c in zip(demods, cfg):
            f = d.get("ref_hz")
            if not c.get("on") or int(c.get("ratio_to", -1)) >= 0:
                out.append(None)
                continue
            a = self.lockin_factor(int(c.get("a", 0)), f)
            if c.get("input") == "difference" and a is not None:
                b = self.lockin_factor(int(c.get("b", 1)), f)
                ha, hb = complex(*a), complex(*b) if b is not None else None
                if hb is None or abs(ha - hb) > 0.01 * abs(ha):
                    a = None
                else:
                    h = (ha + hb) / 2
                    a = [h.real, h.imag]
            out.append(a)
        return out

    def fra_correct(self, rows, response, ref, filtered):
        """An FRA result on the raw input times H_eq,response / H_eq,reference; its harmonic levels by
        |H_eq(k f)| / |H_eq(f)| (Section 22.2). A result on the filtered input already holds the equaliser."""
        if filtered or not self.compensation_on() or (not self.eq_rows(response) and
                                                     (ref < 0 or not self.eq_rows(ref))):
            return rows
        f = np.asarray(rows[0], dtype=float)
        ok = np.isfinite(f) & (f > 0)
        fv = np.where(ok, f, 1.0)
        h = self.eq_response(response, fv) / (self.eq_response(ref, fv) if ref >= 0 else 1.0)
        out = np.array(rows, dtype=float)
        db = 20 * np.log10(np.maximum(np.abs(h), 1e-300))
        deg = np.degrees(np.angle(h))
        for g_row, p_row in ((1, 2), (3, 4)):
            if g_row < len(out):
                out[g_row] = np.where(ok, out[g_row] + db, out[g_row])
                out[p_row] = np.where(ok, (out[p_row] + deg + 180.0) % 360.0 - 180.0, out[p_row])
        fs = self._fs()
        for k, r in ((2, 7), (3, 8), (4, 9)):
            if r < len(out):
                hk = self.eq_response(response, np.minimum(k * fv, 0.4999 * fs))
                corr = 20 * np.log10(np.maximum(np.abs(hk), 1e-300)) - db
                out[r] = np.where(ok & (k * fv < 0.5 * fs), out[r] + corr, out[r])
        return out

    def _volume_now(self):
        out = {}
        for kind, slot in (("input", self.gw._input_slot()), ("output", self.gw._output_slot())):
            i, s = slot
            if i is not None and int(s["volume_known"]):
                out[kind] = {"db": round(float(s["volume_db"]), 3), "mute": bool(s["volume_mute"])}
        return out

    def _devices_now(self):
        out = {}
        for kind, slot in (("input", self.gw._input_slot()), ("output", self.gw._output_slot())):
            i, s = slot
            if i is not None:
                out[kind] = {"id": _text(s["device_id"]), "name": _text(s["device_name"]), "rate": int(s["sample_rate"])}
        return out

    def volume_status(self):
        """(ok, message): whether Windows' volume settings are those the calibration was made at."""
        now, then = self._volume_now(), self.cal.get("volume") or {}
        diffs = []
        for kind in ("input", "output"):
            a, b = then.get(kind), now.get(kind)
            if a is None or b is None:
                continue
            if abs(a["db"] - b["db"]) > 0.01 or a["mute"] != b["mute"]:
                diffs.append(f"{kind} {b['db']:+.2f} dB{' muted' if b['mute'] else ''} (calibrated at "
                             f"{a['db']:+.2f} dB{' muted' if a['mute'] else ''})")
        if not diffs:
            return True, ""
        return False, "Windows' volume differs from the calibration's: " + "; ".join(diffs)

    def _stamp(self):
        """Record the date, the Windows volume settings and the devices with a measurement."""
        self.cal["volume"] = self._volume_now()
        self.cal["devices"] = self._devices_now()
        return time.strftime("%Y-%m-%d %H:%M:%S")

    # ---- state and view -------------------------------------------------------------------------------------------
    def state(self):
        ok, vmsg = self.volume_status()
        inputs = []
        for e in self.cal["inputs"]:
            c = e.get("curve")
            d = self.eq.get(e["channel"])
            inputs.append({"channel": e["channel"], "k_v_per_fs": e.get("k_v_per_fs"), "fs_spl_db": e.get("fs_spl_db"),
                           "date": e.get("date"),
                           "curve": None if not c else {
                               "source": c.get("source"), "file": c.get("file"), "points": len(c.get("points") or []),
                               "f_lo": c["points"][0][0] if c.get("points") else None,
                               "f_hi": c["points"][-1][0] if c.get("points") else None,
                               "range_rule": c.get("range_rule"), "boost_limit_db": c.get("boost_limit_db"),
                               "biquads": len(d["sos"]) if d is not None else None,
                               "max_error_db": d.get("max_error_db") if d is not None else None,
                               "fs": d.get("fs") if d is not None else None}})
        outputs = [{"channel": e["channel"], "k_v_per_fs": e.get("k_v_per_fs"), "date": e.get("date")}
                   for e in self.cal["outputs"]]
        loaded = sorted(c for c in self.eq if self.eq_rows(c))
        return {"name": self.cal.get("name", ""), "note": self.cal.get("note", ""), "f_cal_hz": self.cal["f_cal_hz"],
                "instruments": self.cal.get("instruments", ""), "files": self._files(), "outputs": outputs,
                "inputs": inputs, "compensation": {**self.cal["compensation"], "loaded": loaded},
                "volume_ok": ok, "volume_message": vmsg, "volume": self.cal.get("volume") or {},
                "devices": self.cal.get("devices") or {}, "message": self.message, "reading": self.reading}

    def view(self):
        """The Calibration page's plot: per input with a curve, the target and the equaliser's realised response."""
        fs = self._fs()
        out = {"type": "calibration_view", "fs": fs, "inputs": []}
        for e in self.cal["inputs"]:
            c = e.get("curve")
            if not c or not c.get("points") or fs <= 0:
                continue
            f = np.geomspace(10.0, 0.45 * fs, 200)
            t = C.target_db(c["points"], f, self.cal["f_cal_hz"], c.get("range_rule", "taper"), c.get("boost_limit_db"))
            d = self.eq.get(e["channel"])
            real = None
            if d is not None and abs((d.get("fs") or 0.0) - fs) <= 0.5:
                real = (20 * np.log10(np.abs(C.response(d["sos"], f, fs)))).round(4).tolist()
            out["inputs"].append({"channel": e["channel"], "f": f.round(3).tolist(), "target_db": t.round(4).tolist(),
                                  "realised_db": real, "curve_f": [p[0] for p in c["points"]],
                                  "curve_db": [p[1] for p in c["points"]]})
        return out

    async def _send_view(self, sockets=None):
        await self.gw._broadcast(json.dumps(self.view(), allow_nan=False), "calibration" if sockets is None else None,
                                 sockets=sockets)

    async def page_opened(self, ws):
        await self._send_view([ws])

    # ---- the page's requests ----------------------------------------------------------------------------------
    async def handle(self, m):
        action = m.get("action")
        try:
            say = await self._do(action, m)
        except (ValueError, KeyError, TypeError) as e:
            say = f"refused: {e}"
        self.message = say or ""
        self.gw.state_dirty = True
        if action in ("curve_from_fra", "curve_csv", "curve_settings", "compensation", "file"):
            await self._send_view()

    async def _do(self, action, m):
        gw = self.gw
        if action == "tone":
            out = int(m["output"])
            on = m.get("on", True) is not False
            msg = {"on": on, "channels": 1 << out}
            if on:
                msg.update(freq_hz=float(m.get("freq_hz") or self.cal["f_cal_hz"]), dbfs=float(m["dbfs"]))
            if getattr(gw, "level_task", None) is not None:
                return "the level sweep is using the tone"
            await gw._tone(msg)
            return gw.tone.get("message") or ("tone on" if on else "tone off")
        if action == "read":
            return await self._read(int(m["input"]), float(m.get("freq_hz") or self.cal["f_cal_hz"]),
                                    float(m.get("seconds") or 1.0))
        if action == "set_output":
            v, a = float(m["v_dmm"]), float(m["a_fs"])
            if not (v > 0 and 0 < a <= 1):
                raise ValueError("the DMM's reading must be above 0 and the tone's peak in 0 to 1 FS")
            e = C.channel_entry(self.cal["outputs"], int(m["output"]), C.OUTPUT_DEFAULTS)
            e.update(k_v_per_fs=C.k_output(v, a), v_dmm=v, a_fs=a, date=self._stamp())
            return f"output {e['channel'] + 1}: K = {e['k_v_per_fs']:.6g} V/FS"
        if action == "set_input":
            v = float(m["v_dmm"])
            x = _num(m.get("x_rms_fs")) or (self.reading or {}).get("x_rms_fs")
            if not (v > 0 and x and x > 0):
                raise ValueError("needs the DMM's reading and a reading of the tone on the input")
            e = C.channel_entry(self.cal["inputs"], int(m["input"]), C.INPUT_DEFAULTS)
            e.update(k_v_per_fs=C.k_input(v, x), v_dmm=v, x_rms_fs=x, date=self._stamp())
            return f"input {e['channel'] + 1}: K = {e['k_v_per_fs']:.6g} V/FS"
        if action == "set_spl":
            l_cal = float(m["l_cal_db"])
            lv = _num(m.get("level_dbfs"))
            if lv is None:
                lv = (self.reading or {}).get("level_dbfs")
            if lv is None:
                raise ValueError("needs a reading of the calibrator on the input")
            e = C.channel_entry(self.cal["inputs"], int(m["input"]), C.INPUT_DEFAULTS)
            e.update(fs_spl_db=C.fs_spl_from_calibrator(l_cal, lv), l_cal_db=l_cal, date=self._stamp())
            return f"input {e['channel'] + 1}: a full-scale sine is {e['fs_spl_db']:.2f} dB SPL"
        if action == "set_sensitivity":
            s = float(m["s_v_per_pa"])
            ch = int(m["input"])
            k = self.k("input", ch)
            if not (s > 0 and k):
                raise ValueError("needs the sensitivity and the input's factor K")
            e = C.channel_entry(self.cal["inputs"], ch, C.INPUT_DEFAULTS)
            e.update(fs_spl_db=C.fs_spl_from_sensitivity(k, s), s_v_per_pa=s, date=self._stamp())
            return f"input {ch + 1}: a full-scale sine is {e['fs_spl_db']:.2f} dB SPL"
        if action == "curve_from_fra":
            return await self._curve_from_fra(int(m["input"]))
        if action == "curve_csv":
            ch = int(m["input"])
            got = C.read_curve(str(m["text"]))
            e = C.channel_entry(self.cal["inputs"], ch, C.INPUT_DEFAULTS)
            old = e.get("curve") or {}
            e["curve"] = {"source": m.get("source") if m.get("source") in ("csv", "mic") else "csv",
                          "file": str(m.get("file") or "")[:120], "points": got["points"],
                          "range_rule": old.get("range_rule", "taper"), "boost_limit_db": old.get("boost_limit_db"),
                          "sensitivity_dbfs": got["sensitivity_dbfs"], "sens_factor_db": got["sens_factor_db"]}
            extra = ""
            if got["sensitivity_dbfs"] is not None:
                e["fs_spl_db"] = 93.98 - got["sensitivity_dbfs"]
                extra = (f"; its sensitivity line gives a full-scale sine of {e['fs_spl_db']:.2f} dB SPL, valid at the "
                         f"gain it was found at")
            elif got["sens_factor_db"] is not None:
                extra = "; its Sens Factor is kept but not used (it holds for its own USB microphone's input volume)"
            await self._design(ch)
            return f"input {ch + 1}: curve of {len(got['points'])} points read" + extra
        if action == "curve_settings":
            ch = int(m["input"])
            e = C.channel_entry(self.cal["inputs"], ch, C.INPUT_DEFAULTS)
            if m.get("clear"):
                e["curve"] = None
                self.eq.pop(ch, None)
                await self._reload()
                return f"input {ch + 1}: curve removed"
            if not e.get("curve"):
                raise ValueError("the input has no curve")
            if m.get("range_rule") in ("taper", "hold"):
                e["curve"]["range_rule"] = m["range_rule"]
            if "boost_limit_db" in m:
                b = _num(m.get("boost_limit_db"))
                e["curve"]["boost_limit_db"] = b if b is not None and b > 0 else None
            await self._design(ch)
            return f"input {ch + 1}: curve settings applied"
        if action == "compensation":
            comp = self.cal["compensation"]
            if "tolerance_db" in m:
                tol = _num(m.get("tolerance_db"))
                if not (tol and 0.005 <= tol <= 3.0):
                    raise ValueError("the tolerance must be 0.005 to 3 dB")
                comp["tolerance_db"] = tol
            comp["on"] = m.get("on", comp["on"]) is True
            for e in self.cal["inputs"]:
                if e.get("curve") and comp["on"]:
                    await self._design(e["channel"], reload=False)
            return await self._reload()
        if action == "import_csv":
            part, text = m.get("part"), str(m["text"])
            if part == "factors":
                for r in C.read_factors(text):
                    defaults = C.OUTPUT_DEFAULTS if r["kind"] == "output" else C.INPUT_DEFAULTS
                    e = C.channel_entry(self.cal["outputs" if r["kind"] == "output" else "inputs"], r["channel"],
                                        defaults)
                    e.update(k_v_per_fs=r["k_v_per_fs"], date=r["date"] or self._stamp())
                return "factors imported"
            if part == "spl":
                for r in C.read_spl(text):
                    e = C.channel_entry(self.cal["inputs"], r["channel"], C.INPUT_DEFAULTS)
                    e.update(fs_spl_db=r["fs_spl_db"], l_cal_db=r["l_cal_db"], date=r["date"] or self._stamp())
                return "sound-pressure offsets imported"
            raise ValueError("part must be factors or spl")
        if action == "file":
            return await self._file(m)
        raise ValueError(f"unknown action {action!r}")

    async def _read(self, ch, freq, seconds):
        s = self.gw.stream
        if s is None:
            raise ValueError("no input stream")
        if not 0 <= ch < s.channels:
            raise ValueError("no such input")
        n = int(round(min(max(seconds, 0.2), 5.0) * s.rate))
        end = s.write_count()
        x = copy_range(s, end - n, end)
        if x is None:
            raise ValueError("the input's frames were not available")
        y = np.asarray(x[:, ch], dtype=np.float64)
        # Only the tone's level is wanted, so the band is the third of an octave round it: hum, a fan or a louder line
        # elsewhere in the spectrum cannot be taken for the tone (the level sweep's band is the whole audio band).
        band = 2 ** (1 / 6)
        m = await asyncio.to_thread(LS.measure_point, y, float(s.rate), freq, max(freq / band, 1.0),
                                    min(freq * band, 0.49 * s.rate), 1)
        if m is None or m["level_dbfs"] is None:
            raise ValueError(f"no tone near {freq:g} Hz on input {ch + 1}")
        lv = float(m["level_dbfs"])
        self.reading = {"input": ch, "freq_hz": freq, "level_dbfs": lv, "x_rms_fs": 10 ** (lv / 20) / math.sqrt(2),
                        "f1_hz": m["f1_hz"], "thdn_db": m["thdn_db"], "clipped": bool(np.max(np.abs(y)) >= 0.999),
                        "at": time.strftime("%H:%M:%S")}
        return (f"input {ch + 1}: {lv:.3f} dBFS at {m['f1_hz']:.2f} Hz, rms {self.reading['x_rms_fs']:.6g} FS" +
                ("; the input clipped" if self.reading["clipped"] else ""))

    async def _curve_from_fra(self, ch):
        gw = self.gw
        cands = []
        for raw in (gw.fra_result, gw.fra_gated):
            if raw is None:
                continue
            d = json.loads(raw) if isinstance(raw, str) else raw
            if d.get("rows"):
                cands.append(d)
        if not cands:
            raise ValueError("no FRA result yet")
        d = max(cands, key=lambda r: r.get("run", 0))
        if d.get("reference", -1) >= 0:
            raise ValueError("the latest FRA result is a two-channel one; measure the loopback with a single channel")
        rows = d["rows"]
        pts = [[float(f), float(g)] + ([float(p)] if p is not None else []) for f, g, p in zip(rows[0], rows[1], rows[2])
               if f is not None and g is not None and f > 0]
        if len(pts) < 2:
            raise ValueError("the FRA result has too few points")
        e = C.channel_entry(self.cal["inputs"], ch, C.INPUT_DEFAULTS)
        old = e.get("curve") or {}
        e["curve"] = {"source": "loopback", "file": f"FRA run {d.get('run')}", "points": pts,
                      "range_rule": old.get("range_rule", "taper"), "boost_limit_db": old.get("boost_limit_db")}
        await self._design(ch)
        note = "" if d.get("response") == ch else f" (measured on input {d.get('response', 0) + 1})"
        return f"input {ch + 1}: loopback curve from FRA run {d.get('run')}{note}, {len(pts)} points"

    async def _design(self, ch, reload=True):
        """Design the channel's equaliser at the input's rate, keep it in the file and load it when the compensation
        is on."""
        e = self._entry("input", ch)
        c = (e or {}).get("curve")
        fs = self._fs()
        if not c or fs <= 0:
            return
        cfg = self.gw.filt_applied.get(ch)
        used = 0
        if cfg:
            from . import input_filter as IF
            d = IF.design(cfg, fs)
            used = len(d["sos"]) + len(d["par"])
        left = C.MAX_SECTIONS - used
        if left < 2:
            self.eq.pop(ch, None)
            raise ValueError(f"input {ch + 1}: the input filter leaves no room for the equaliser")
        tol = self.cal["compensation"]["tolerance_db"]
        d = await asyncio.to_thread(C.design_equaliser, c["points"], fs, self.cal["f_cal_hz"],
                                    c.get("range_rule", "taper"), c.get("boost_limit_db"), tol, left)
        d["fs"] = fs
        self.eq[ch] = d
        c["sos"] = d["sos"].tolist()
        c["max_error_db"] = d["max_error_db"]
        c["fs"] = fs
        if reload:
            await self._reload()

    async def _reload(self):
        """Load every input channel's filter and equaliser again (the gateway's input filter path)."""
        self.gw.filt_problems = []
        await self.gw._filter_reload_all()
        problems = "; ".join(getattr(self.gw, "filt_problems", None) or [])  # only what went wrong, kept short
        comp = self.cal["compensation"]
        if not comp["on"]:
            return "compensation off" + (f"; {problems}" if problems else "")
        parts = [f"input {c + 1}, {len(self.eq[c]['sos'])} biquads, ±{self.eq[c]['max_error_db']:.3f} dB"
                 for c in sorted(self.eq) if self.eq_rows(c)]
        return ("compensation on: " + ("; ".join(parts) if parts else "no curves")) + \
            (f"; {problems}" if problems else "")

    async def _file(self, m):
        op = m.get("op")
        if op == "new":
            self.cal = C.new_file(f_cal_hz=_num(m.get("f_cal_hz")) or 1000.0)
            self.eq = {}
            await self._reload()
            return "a new calibration"
        if op == "save":
            for key in ("note", "instruments"):
                if key in m:
                    self.cal[key] = str(m[key])[:2000]
            if _num(m.get("f_cal_hz")):
                self.cal["f_cal_hz"] = _num(m["f_cal_hz"])
            name = str(m.get("name") or self.cal.get("name") or "")
            self._save(name)
            return f"saved {name}"
        if op == "load":
            name = str(m["name"])
            self.cal = C.check_file(json.loads(self._path(name).read_text(encoding="utf-8")))
            (self.folder / CURRENT).write_text(name, encoding="utf-8")
            self._restore_eq()
            for e in self.cal["inputs"]:
                if e.get("curve") and abs((e["curve"].get("fs") or 0) - self._fs()) > 0.5:
                    await self._design(e["channel"], reload=False)
            await self._reload()
            return f"loaded {name}"
        if op == "delete":
            name = str(m["name"])
            self._path(name).unlink()
            return f"deleted {name}"
        if op == "settings":
            if _num(m.get("f_cal_hz")):
                self.cal["f_cal_hz"] = _num(m["f_cal_hz"])
            for key in ("note", "instruments"):
                if key in m:
                    self.cal[key] = str(m[key])[:2000]
            return "settings kept (save to write the file)"
        raise ValueError("op must be new, save, load, delete or settings")

    # ---- routes ---------------------------------------------------------------------------------------------------
    def csv_part(self, part):
        if part == "outputs":
            return C.write_rows(C.FACTOR_COLUMNS, [{**e, "kind": "output", "f_cal_hz": self.cal["f_cal_hz"]}
                                                   for e in self.cal["outputs"]])
        if part == "inputs":
            return C.write_rows(C.FACTOR_COLUMNS, [{**e, "kind": "input", "f_cal_hz": self.cal["f_cal_hz"]}
                                                   for e in self.cal["inputs"] if e.get("k_v_per_fs")])
        if part == "spl":
            return C.write_rows(C.SPL_COLUMNS, [{**e, "f_cal_hz": self.cal["f_cal_hz"]}
                                                for e in self.cal["inputs"] if e.get("fs_spl_db") is not None])
        m = re.fullmatch(r"curve-(\d+)", part or "")
        if m:
            e = self._entry("input", int(m.group(1)))
            if e and e.get("curve"):
                return C.write_curve(e["curve"]["points"], f"input {int(m.group(1)) + 1} curve, "
                                                           f"{e['curve'].get('source')}")
        return None

    def add_routes(self, app, web_dir):
        async def page(request):
            return web.FileResponse(Path(web_dir) / "calibration.html", headers={"Cache-Control": "no-store"})

        async def part(request):
            text = self.csv_part(request.match_info["part"])
            if text is None:
                raise web.HTTPNotFound(text="no such part")
            return web.Response(text=text, content_type="text/csv", headers={
                "Content-Disposition": f'attachment; filename="calibration-{request.match_info["part"]}.csv"'})

        async def file(request):
            try:
                p = self._path(request.match_info["name"])
            except ValueError:
                raise web.HTTPNotFound()
            if not p.exists():
                raise web.HTTPNotFound()
            return web.FileResponse(p, headers={"Content-Disposition": f'attachment; filename="{p.name}"'})

        app.router.add_get("/calibration", page)
        app.router.add_get("/calibration/file/{name}.json", file)
        app.router.add_get("/calibration/{part}.csv", part)
