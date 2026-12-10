"""The gateway's side of the Files page (notes/framework/interfaces.md, Section 8.2): the measurement results as traces,
CSV downloads of each, snapshots and their history, and the data folder's listing, downloads (single files, a zip of a
recording or a snapshot, a recording's WAV export) and deletions.

It reads the gateway's own results (the engine's scope and spectrum or the reference code's, the readout's
measurements, the generator page's preview, the frequency response, the lock-in's snapshot), so it lives beside the
gateway and is created by it: `FilesService(gateway)`. The data folder is the recorder's folder."""
import asyncio
import json
import time
from pathlib import Path

import numpy as np
from aiohttp import web

from recorder import export as X
from scm_client import calexport as CX
from scm_client import datafiles as DF
from scm_client import layout as L
from scm_client import meters as MT
from scm_client.reader import copy_range

TRACES = ("scope", "spectrum", "measurements", "out_scope", "out_spectrum", "fra", "fra_impulse", "fra_gated", "lockin",
          "lockin_stream", "meters", "impedance")
WINDOW_NAMES = {0: "rect", 1: "hann", 2: "blackmanharris", 3: "flattop", 4: "blackmanharris7"}
# The stepped-sine result's columns (engine/src/results_layout.h, kFraRows), named as the FRA page's Export CSV names
# them: H1 and H2 with a reference input, the gain relative to 1 kHz when normalized, the plain gain otherwise; the
# harmonics are hd2 to hd4, so that "h2" means only the H2 estimator.
FRA_DIST_COLUMNS = ["thd_dbc", "hd2_dbc", "hd3_dbc", "hd4_dbc"]


def fra_columns(dual, normalized):
    if dual:
        head = ["frequency_hz", "h1_db", "h1_phase_deg", "h2_db", "h2_phase_deg", "coherence"]
    elif normalized:
        head = ["frequency_hz", "relative_gain_db", "relative_phase_deg", "unused_db", "unused_deg", "unused"]
    else:
        head = ["frequency_hz", "gain_db", "phase_deg", "unused_db", "unused_deg", "unused"]
    return head + FRA_DIST_COLUMNS
WAVEFORM_ROWS = [("mean", "DC", "FS"), ("rms", "RMS", "FS"), ("rms_dbfs", "RMS", "dBFS"), ("ac_rms", "AC RMS", "FS"),
                 ("max", "maximum", "FS"), ("min", "minimum", "FS"), ("pp", "peak to peak", "FS"),
                 ("crest", "crest factor", ""), ("freq_hz", "frequency", "Hz")]
SPECTRUM_ROWS = [("f1_hz", "fundamental", "Hz"), ("level_dbfs", "fundamental level", "dBFS"), ("thd_pct", "THD", "%"),
                 ("thd_db", "THD", "dB"), ("thdn_pct", "THD+N", "%"), ("thdn_db", "THD+N", "dB"),
                 ("sinad_db", "SINAD", "dB"), ("snr_db", "SNR", "dB"), ("enob", "ENOB", "bits"),
                 ("noise_dbfs", "noise in band", "dBFS"), ("noise_density_db", "noise density", "dB re FS^2/Hz")]


# The rows of the meters' table (interfaces.md, Section 19): the decoded scalars, the levels (IEC 61672-1 symbols, dB
# re a full-scale sine) and the flags.
METER_ROWS = [("rms", "rms", "FS"), ("mean", "DC", "FS"), ("ac_rms", "AC rms", "FS"), ("peak", "peak", "FS"),
              ("max", "maximum", "FS"), ("min", "minimum", "FS"), ("pkpk", "peak to peak", "FS"),
              ("crest", "crest factor", ""), ("peak_hold", "peak hold since the reset", "FS"),
              ("max_hold", "maximum hold since the reset", "FS"), ("min_hold", "minimum hold since the reset", "FS"),
              ("leq_seconds", "time integrated since the reset", "s"), ("interval_s", "length of the interval", "s")]
METER_LEVELS = [("zf", "L_ZF"), ("zs", "L_ZS"), ("af", "L_AF"), ("as", "L_AS"), ("cf", "L_CF"), ("cs", "L_CS"),
                ("zeq", "L_Zeq since the reset"), ("aeq", "L_Aeq since the reset"), ("ceq", "L_Ceq since the reset"),
                ("zfmax", "L_ZFmax since the reset"), ("afmax", "L_AFmax since the reset"),
                ("cfmax", "L_CFmax since the reset")]
# The harmonic readings (interfaces.md, Section 26.6), when the engine's rows hold them: empty without a reading of the
# interval (the tone off or changing, or the readings off).
METER_HARMONICS = [("reading", "harmonics: a reading of this interval", None),
                   ("freq_hz", "harmonics: the tone's frequency", "Hz"),
                   ("level_dbfs", "harmonics: the fundamental, coherent", "dB re a full-scale sine"),
                   ("phase_deg", "harmonics: the fundamental's phase against the tone", "deg"),
                   ("thd_db", "harmonics: THD", "dB"), ("thd_pct", "harmonics: THD", "%")] + \
                  [(k, f"harmonics: harmonic {k + 2}", "dBc") for k in range(4)] + \
                  [("periods", "harmonics: periods used (0 for Hann)", None)]


def _chan(n, prefix="ch"):
    return [f"{prefix}{c + 1}" for c in range(n)]


class FilesService:
    def __init__(self, gw):
        self.gw = gw
        self.history = DF.History()
        # The lock-in stream's newest frames (X and Y of the eight demodulators, interleaved), filled by the gateway
        # whenever the engine has results, whether or not a page shows the lock-in.
        self.lockin_history = DF.StreamHistory(DF.LOCKIN_HISTORY_S, 16, DF.LOCKIN_HISTORY_MAX_FRAMES)
        self.message, self.level = "", "ok"

    @property
    def folder(self):
        return Path(self.gw.recordings.cfg["dir"])

    def _say(self, text, level="ok"):
        self.message, self.level = text, level

    # ---- the results as traces ----------------------------------------------------------------------------------

    def _scope(self):
        gw = self.gw
        if gw.results is not None:
            r = gw.scope_res
            if r is None or gw.stream is None:
                return None
            x = copy_range(gw.stream, int(r.first_index), int(r.end_index))
            if x is None:
                return None
            rate, x0 = gw.stream.rate, float(r.x0)
            info = {"source": "engine", "first_index": int(r.first_index), "triggered": bool(r.flag_set & L.RESF_TRIGGERED)}
        else:
            sc = gw.scope
            if sc is None or sc.last_raw is None or sc.last is None:
                return None
            x, x0, rate = sc.last_raw, float(sc.last[0]), sc.rate
            info = {"source": "gateway", "triggered": bool(sc.triggered)}
        info.update(sample_rate=rate, settings=dict(gw.scope_cfg))
        return {"kind": "time", "title": "Scope: the input's samples of the trace shown, time from the trigger",
                "unit": "FS", "x0": x0, "dx": 1.0 / rate, "columns": _chan(x.shape[1]),
                "values": np.asarray(x, dtype=np.float64).T, "info": info}

    def _spectrum(self):
        gw = self.gw
        if gw.results is not None:
            r = gw.spec_res
            if r is None:
                return None
            v, cross = np.asarray(r.values, dtype=np.float64), bool(r.flag_set & L.RESF_CROSS)
            x0, dx = float(r.x0), float(r.dx)
            info = {"source": "engine", "nfft": int(r.nfft), "window": WINDOW_NAMES.get(int(r.window), str(r.window)),
                    "segments": int(r.segments), "enbw_bins": float(r.enbw_bins), "sample_rate": float(r.sample_rate)}
        else:
            sp = gw.spectrum
            if sp is None:
                return None
            db, cross = sp.dbfs()
            if db is None:
                return None
            v, x0, dx = np.asarray(db, dtype=np.float64), 0.0, sp.rate / sp.nfft
            info = {"source": "gateway", "nfft": sp.nfft, "window": sp.window_kind, "segments": sp.segments,
                    "enbw_bins": float(sp.enbw_bins), "sample_rate": sp.rate}
        info["settings"] = dict(gw.spec_cfg)
        cols = _chan(v.shape[0] - (1 if cross else 0)) + (["cross"] if cross else [])
        return {"kind": "frequency", "title": "Spectrum: one-sided power of the input in dBFS (a full-scale sine reads "
                "0 dBFS); a cross row holds the cross-spectrum of the pair; -300 stands for a value that is not positive",
                "unit": "dBFS", "x0": x0, "dx": dx, "columns": cols, "values": v, "info": info}

    def _measurements(self):
        m = json.loads(self.gw._readout()).get("measurements", {})
        w, s = m.get("waveform") or [], m.get("spectrum") or []
        n = max(len(w), len(s))
        if n == 0:
            return None
        rows = []
        for key, name, unit in WAVEFORM_ROWS:
            rows.append([f"{name} ({unit})" if unit else name] + [(w[c] or {}).get(key) if c < len(w) else None
                                                                  for c in range(n)])
        for key, name, unit in SPECTRUM_ROWS:
            rows.append([f"{name} ({unit})"] + [(s[c] or {}).get(key) if c < len(s) and s[c] else None
                                                for c in range(n)])
        for k in range(2, 11):
            rows.append([f"H{k} (dBc)"] + [next((h["dbc"] for h in (s[c] or {}).get("harmonics", []) if h["n"] == k), None)
                                          if c < len(s) and s[c] else None for c in range(n)])
        return {"kind": "table", "title": "Measurements of the input (interfaces.md, Section 18)", "unit": "",
                "columns": ["quantity"] + _chan(n), "rows": rows, "info": {"band": dict(self.gw.meas_cfg)}}

    def _out_scope(self):
        mon = self.gw.outmon
        if mon is None or mon.scope.last_raw is None or mon.scope.last is None:
            return None
        x = mon.scope.last_raw
        return {"kind": "time", "title": "Output: the samples given to the output device, time from the preview's "
                "trigger", "unit": "FS", "x0": float(mon.scope.last[0]), "dx": 1.0 / mon.rate,
                "columns": _chan(x.shape[1], "out"), "values": np.asarray(x, dtype=np.float64).T,
                "info": {"sample_rate": mon.rate, "settings": dict(self.gw.prev_cfg)}}

    def _out_spectrum(self):
        mon = self.gw.outmon
        if mon is None:
            return None
        db, _ = mon.spectrum.dbfs()
        if db is None:
            return None
        return {"kind": "frequency", "title": "Output spectrum in dBFS", "unit": "dBFS", "x0": 0.0,
                "dx": mon.rate / mon.spectrum.nfft, "columns": _chan(db.shape[0], "out"),
                "values": np.asarray(db, dtype=np.float64),
                "info": {"sample_rate": mon.rate, "nfft": mon.spectrum.nfft, "window": mon.spectrum.window_kind,
                         "segments": mon.spectrum.segments, "settings": dict(self.gw.prev_cfg)}}

    def _fra(self):
        if self.gw.fra_result is None:
            return None
        r = json.loads(self.gw.fra_result)
        rows = [list(p) for p in zip(*r["rows"])]
        info = {k: v for k, v in r.items() if k not in ("rows", "type")}
        cols = fra_columns(r.get("reference", -1) >= 0, bool(r.get("normalized")))
        return {"kind": "table", "title": f"Frequency response, stepped sine, run {r.get('run')}: frequency, gain and "
                "phase (H1 and H2 with a reference input, with the coherence), THD and harmonics in dBc; empty where "
                "the engine has no value", "unit": "", "columns": cols[:len(r["rows"])], "rows": rows, "info": info}

    def _fra_impulse(self):
        """The impulse response of the newest swept measurement (scm_client.fra.ImpulseResponse), time from the
        reference origin."""
        imp = self.gw.impulse
        if imp is None:
            return None
        info = {k: v for k, v in imp.message().items() if k != "type"}
        return {"kind": "time", "title": f"Impulse response, swept measurement, run {imp.run}: time from the "
                "reference origin", "unit": "FS", "x0": imp.first / imp.rate, "dx": 1.0 / imp.rate,
                "columns": ["impulse"], "values": np.asarray(imp.samples, dtype=np.float64)[np.newaxis, :], "info": info}

    def _fra_gated(self):
        """The frequency response of the newest gate a page applied to that impulse."""
        g = self.gw.fra_gated
        if g is None:
            return None
        rows = [list(p) for p in zip(*(g["rows"] + [g["unwrapped_phase_deg"]]))]
        info = {k: v for k, v in g.items() if k not in ("rows", "unwrapped_phase_deg", "type")}
        return {"kind": "table", "title": f"Frequency response, gated impulse, run {g.get('run')}, gate "
                f"{g.get('start_ms'):.3f} to {g.get('end_ms'):.3f} ms: frequency, gain, phase and unwrapped phase",
                "unit": "", "columns": ["frequency_hz", "gain_db", "phase_deg", "unwrapped_phase_deg"], "rows": rows,
                "info": info}

    def _impedance(self):
        """The impedance page's corrected sweep, naming the calibration set and the skipped steps
        (scm_client.impedanceweb)."""
        return self.gw.impedance.trace()

    def _meters(self):
        """The newest interval of the engine's meters, read without changing what the gateway sends the Meters page
        (ResultsMapping.read keeps no reader state)."""
        gw = self.gw
        if gw.results is None or "meters" not in gw.results.slots:
            return None
        r = gw.results.read("meters", 0)
        if r is None:
            return None
        d = MT.decode(r)
        chans = d["channels"]
        rows = [[f"{name} ({unit})" if unit else name] + [c[key] for c in chans] for key, name, unit in METER_ROWS]
        rows += [[f"{name} (dB re a full-scale sine)"] + [c["levels"][key] for c in chans] for key, name in METER_LEVELS]
        rows += [[flag] + [int(c[flag]) for c in chans] for flag in ("valid", "break", "clipped")]
        if any(c.get("harmonics") is not None for c in chans):
            def value(c, key):
                h = c.get("harmonics") or {}
                v = h.get("hd_dbc", [None] * 4)[key] if isinstance(key, int) else h.get(key)
                return int(v) if isinstance(v, bool) else v
            rows += [[f"{name} ({unit})" if unit else name] + [value(c, key) for c in chans]
                     for key, name, unit in METER_HARMONICS]
        return {"kind": "table", "title": "Meters: the newest interval of the engine's meters (interfaces.md, Section 19); "
                "an empty level is no signal", "unit": "", "columns": ["quantity"] + _chan(len(chans)), "rows": rows,
                "info": {k: d[k] for k in ("first_index", "end_index", "sample_rate", "interval_s")}}

    def set_lockin_history(self, seconds):
        """The length of the lock-in history in seconds, held within LOCKIN_HISTORY_RANGE_S."""
        lo, hi = DF.LOCKIN_HISTORY_RANGE_S
        self.lockin_history.set_seconds(min(max(float(seconds), lo), hi))

    def lockin_history_state(self):
        """For the state's `lockin` record: the length asked for, the frames the ring holds at the stream's rate
        (0 before the rate is known), the frames kept so far, and whether the frame cap shortened the history."""
        h = self.lockin_history
        return {"history_s": h.seconds, "history_frames": h.capacity, "history_kept": h.n,
                "history_capped": bool(h.rate) and h.capacity < round(h.seconds * h.rate)}

    def _lockin_snapshot(self):
        """The newest lock-in snapshot the gateway has read (Lockin.snapshot). read_snapshot is the gateway's own
        "is there a newer one" reader, so it is used only before the first snapshot has been read."""
        gw = self.gw
        if gw.results is None or "lockin" not in gw.results.slots:
            return None
        snap = gw.lockin.snapshot
        return snap if snap is not None else gw.lockin.read_snapshot(gw.results)

    def _lockin(self):
        gw = self.gw
        snap = self._lockin_snapshot()
        if not snap:
            return None
        demods = snap.get("demods") or []
        if not demods:
            return None
        keys = [k for k in demods[0].keys() if not isinstance(demods[0][k], (dict, list))]
        rows = [[d.get(k) for k in keys] for d in demods]
        return {"kind": "table", "title": "Lock-in: the newest snapshot of the eight demodulators (interfaces.md, "
                "Section 16.3)", "unit": "FS rms, rad", "columns": keys, "rows": rows,
                "info": {"plls": snap.get("plls"), "rate": snap.get("rate")}}

    def _lockin_stream(self):
        h = self.lockin_history
        if h.n == 0:
            return None
        idx, v = h.frames()
        snap = self._lockin_snapshot()
        demods = (snap or {}).get("demods") or []
        on = [j for j, d in enumerate(demods) if d.get("enabled")] if demods else list(range(8))
        cols, rows = [], []
        for j in on:
            cols += [f"X{j + 1}", f"Y{j + 1}"]
            rows += [2 * j, 2 * j + 1]
        info = {"sample_rate": h.rate, "frames": int(h.n), "kept_at_most": h.capacity,
                "first_index": int(idx[0]), "last_index": int(idx[-1]),
                "demodulators": {f"{j + 1}": {k: demods[j].get(k) for k in ("ref_hz", "tau", "poles", "enbw")}
                                 for j in on} if demods else "the snapshot was not available: all eight shown"}
        return {"kind": "time", "title": "Lock-in history: X and Y of the demodulators that are on, in FS rms; the time "
                "is the lock-in frame's index divided by the output rate", "unit": "FS rms",
                "x": idx / h.rate, "x0": float(idx[0] / h.rate), "dx": 1.0 / h.rate, "columns": cols,
                "values": v[:, rows].T, "info": info}

    def traces(self, keys=TRACES):
        out = {}
        for k in keys:
            try:
                t = getattr(self, "_" + k)()
            except (ValueError, KeyError, TypeError, AttributeError):
                t = None
            if t is not None:
                cal = getattr(self.gw, "calibration", None)
                if cal is not None:
                    CX.annotate(cal, k, t)
                out[k] = t
        return out

    # ---- messages from the page ------------------------------------------------------------------------------------

    def state(self):
        s = self.history.state()
        s.update(message=self.message, level=self.level, available=sorted(self.traces_available()))
        return s

    def traces_available(self):
        """The traces a CSV can be made of now (cheap tests only: no copying)."""
        gw, out = self.gw, set()
        if (gw.scope_res is not None) if gw.results is not None else (gw.scope is not None and gw.scope.last_raw is not None):
            out.add("scope")
        if (gw.spec_res is not None) if gw.results is not None else (gw.spectrum is not None and gw.spectrum.segments):
            out.add("spectrum")
            out.add("measurements")
        if gw.outmon is not None:
            out.update(("out_scope", "out_spectrum"))
        if gw.fra_result is not None:
            out.add("fra")
        if getattr(gw, "impulse", None) is not None:  # the newest swept measurement's impulse response
            out.add("fra_impulse")
        if getattr(gw, "fra_gated", None) is not None:  # the newest gate a page applied to it
            out.add("fra_gated")
        if gw.results is not None and "lockin" in gw.results.slots and gw.lockin.snapshot is not None:
            out.add("lockin")
        if self.lockin_history.n:
            out.add("lockin_stream")
        if gw.impedance.result_arrays is not None:
            out.add("impedance")
        if gw.results is not None and "meters" in gw.results.slots and gw.results.published("meters") > 0:
            out.add("meters")
        return out

    async def handle(self, m):
        action = m.get("action")
        h = self.history
        try:
            if action == "snapshot":
                st = json.loads(self.gw._state_message())
                st.pop("events", None)
                item = h.add(st, self.traces())
                if not item["snap"]["traces"]:
                    h.discard(item["id"])
                    self._say("Nothing to take: no trace has arrived yet.", "error")
                    return
                text = f"Took {item['snap']['name']} ({', '.join(sorted(item['snap']['traces']))})"
                if h.autosave:
                    d = h.save(self.folder, item)
                    text += f", saved to {d}"
                self._say(text + ".")
            elif action == "save":
                item = h.find(m.get("id", -1))
                if item is None:
                    self._say("That snapshot is no longer in the history.", "error")
                    return
                self._say(f"Saved {item['snap']['name']} to {h.save(self.folder, item)}.")
            elif action == "save_all":
                n = 0
                for item in list(h.items):
                    if not item["saved"]:
                        h.save(self.folder, item)
                        n += 1
                self._say(f"Saved {n} snapshot{'s' if n != 1 else ''}.")
            elif action == "discard":
                self._say("Discarded." if h.discard(m.get("id", -1)) else "That snapshot is no longer in the history.")
            elif action == "options":
                if "autosave" in m:
                    h.autosave = bool(m["autosave"])
                if isinstance(m.get("formats"), list):
                    f = [x for x in m["formats"] if x in DF.FORMATS and (x != "hdf5" or DF.h5py is not None)]
                    h.formats = f or ["csv"]
            elif action == "delete_recording":
                running = {r["name"] for r in self.gw.recordings.running() if r["alive"]}
                n = DF.delete_recording(self.folder, m.get("name", ""), running)
                self._say(f"Deleted recording {m.get('name')} ({n} files).")
            elif action == "delete_snapshot":
                DF.delete_snapshot(self.folder, m.get("name", ""))
                self._say(f"Deleted snapshot {m.get('name')}.")
        except (OSError, ValueError) as e:
            self._say(str(e), "error")

    # ---- HTTP: listing and downloads ---------------------------------------------------------------------------------

    def add_routes(self, app, web_dir):
        async def page(request):
            return web.FileResponse(web_dir / "files.html", headers={"Cache-Control": "no-store"})

        async def files(request):
            running = {r["name"] for r in self.gw.recordings.running() if r["alive"]}
            return web.json_response(DF.listing(self.folder, running), headers={"Cache-Control": "no-store"})

        def attachment(name):
            return {"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"}

        async def trace(request):
            key = request.match_info["key"]
            if key not in TRACES:
                raise web.HTTPNotFound(text=f"no trace {key}")
            t = self.traces((key,)).get(key)
            if t is None:
                raise web.HTTPNotFound(text=f"no {key} result yet")
            name = f"{key}-{time.strftime('%Y%m%d-%H%M%S')}.csv"
            return web.Response(text=DF.trace_csv(t), content_type="text/csv", headers=attachment(name))

        async def download(request):
            p = DF.inside(self.folder, request.match_info["rel"])
            if p is None or not p.is_file():
                raise web.HTTPNotFound(text="no such file in the data folder")
            return web.FileResponse(p, headers=attachment(p.name))

        async def zipped(request):
            what, name = request.match_info["what"], request.match_info["name"]
            if what == "recording":
                paths = [(p, p.name) for p in DF.recording_files(self.folder, name)]
            elif what == "snapshot":
                d = DF.inside(self.folder, f"snapshots/{name}")
                paths = [(p, f"{name}/{p.name}") for p in sorted(d.iterdir()) if p.is_file()] if d and d.is_dir() else []
            else:
                paths = []
            if not paths:
                raise web.HTTPNotFound(text=f"no {what} {name} in the data folder")
            resp = web.StreamResponse(headers=attachment(f"{name}.zip"))
            resp.content_type = "application/zip"
            await resp.prepare(request)
            async for chunk in DF.zip_chunks(paths, asyncio.get_running_loop()):
                await resp.write(chunk)
            await resp.write_eof()
            return resp

        async def wav(request):
            """A recording's stream as WAV (RF64 past 4 GB), exported first if it has not been."""
            side = DF.inside(self.folder, request.match_info["sidecar"])
            m = DF.STREAM_RE.match(side.name) if side else None
            if side is None or not side.is_file() or not m or m["ext"] != "json":
                raise web.HTTPNotFound(text="no such recording in the data folder")
            meta = json.loads(side.read_text(encoding="utf-8"))
            if meta.get("phase") != "ended":
                raise web.HTTPConflict(text="the recording has not ended")
            out = side.with_name(meta["files"]["samples"]).with_suffix(".wav")
            # a WAV older than the recording's sidecar belongs to an earlier recording of the same name: export again
            if not out.exists() or out.stat().st_mtime < side.stat().st_mtime:
                await asyncio.get_running_loop().run_in_executor(None, X.export, str(side), None, "auto")
            return web.FileResponse(out, headers={**attachment(out.name), "Content-Type": "audio/wav"})

        async def h5(request):
            """A recording's stream as HDF5 (datafiles.export_hdf5), exported first if it has not been."""
            if DF.h5py is None:
                raise web.HTTPNotImplemented(text="h5py is not installed where the gateway runs")
            side = DF.inside(self.folder, request.match_info["sidecar"])
            m = DF.STREAM_RE.match(side.name) if side else None
            if side is None or not side.is_file() or not m or m["ext"] != "json":
                raise web.HTTPNotFound(text="no such recording in the data folder")
            meta = json.loads(side.read_text(encoding="utf-8"))
            if meta.get("phase") != "ended":
                raise web.HTTPConflict(text="the recording has not ended")
            out = side.with_name(meta["files"]["samples"]).with_suffix(".h5")
            if not out.exists() or out.stat().st_mtime < side.stat().st_mtime:
                await asyncio.get_running_loop().run_in_executor(None, DF.export_hdf5, str(side))
            return web.FileResponse(out, headers=attachment(out.name))

        async def snapshot(request):
            """The Snapshot buttons of the pages (save.js): take one, and answer with the message."""
            await self.handle({"action": "snapshot"})
            self.gw.state_dirty = True
            return web.json_response({"message": self.message, "level": self.level})

        app.router.add_post("/api/snapshot", snapshot)
        app.router.add_get("/files", page)
        app.router.add_get("/api/files", files)
        app.router.add_get(r"/api/trace/{key}.csv", trace)
        app.router.add_get(r"/api/download/{rel:.+}", download)
        app.router.add_get(r"/api/zip/{what}/{name}", zipped)
        app.router.add_get(r"/api/wav/{sidecar}", wav)
        app.router.add_get(r"/api/h5/{sidecar}", h5)
