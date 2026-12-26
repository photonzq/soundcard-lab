"""Live check of the presets (notes/framework/interfaces.md, Section 36; framework_plan.md, Sections 86.15, step 4,
and 86.17). It starts an engine (both streams in shared mode, so other programs keep their devices) and a gateway on
its own port, and then does what the gear's Presets section and the Files page do:

- seeds the settings the pages keep in the gateway (the Sweeps page's form, the Meters page's layout, the main page's
  spectrum views) as a first page would, takes the current settings (GET /api/preset/current.json) as preset A, and
  saves it with the `preset` message `save` (a second save of the name answered "exists", a third with `replace`
  saved); the saved file holds A's sections;
- changes every tool by loading preset B, a copy of A with fields changed in every section, and compares the current
  settings with B, section by section; then loads the saved A back by its file and compares the current settings with
  A: the save, change every tool, load, compare of Section 86.15;
- loads Section 86.9's example (harmonics 1 to 8 of tone 1 on the lock-in, tone 1 at 997 Hz on outputs 1 and 2; its
  level lowered to --dbfs, -30 dBFS by default, since it plays through the outputs) and reads the eight demodulators
  in the lock-in's snapshot (GET /api/trace/lockin.csv): each on, at its harmonic of the tone, its reference present;
- loads a preset that names an input not present, a tone above half the output's rate and a demodulator on a
  Generator tone whose harmonic lies above half the input's rate, and reads the report: each skipped with its reason,
  the input left as it was; loads the input's own name as a pattern (`?` for its first character), and, when the
  first device the pattern `*` finds is the one in use, `*` itself, whose report names the others;
- takes a snapshot, finds its preset.json in the list (GET /api/presets) and reads it, then deletes the snapshot;
- deletes preset A with the `preset` message `delete`, sees a snapshot's preset refused, checks that every report
  line reached the gateway's console, and leaves the data folder's presets folder as it found it.

The tone of the example plays on outputs 1 and 2 for a few seconds; nothing else plays.

    python frontend/checks/preset_live_check.py [--port 8793] [--dbfs -30]

The engine is the one scm_client.programs finds (SCM_ENGINE_BIN, or the preset build), the gateway the one
gateway_cmd.py finds (SCM_GATEWAY_BIN, or the preset build)."""
import argparse
import asyncio
import copy
import csv
import io
import json
import math
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

from aiohttp import ClientSession, WSMsgType

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from gateway_cmd import gateway_command, gateway_name  # noqa: E402

FAILED = []
NAME_A = "preset-live-check-A"
FILE_A = f"presets/{NAME_A}.json"


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


def check_text(name, value, reference):
    ok = value == reference
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value!r}, reference {reference!r}")


def check_yes(name, cond, detail=""):
    if not cond:
        FAILED.append(name)
    print(f"  {'ok  ' if cond else 'FAIL'} {name}{': ' + str(detail) if detail else ''}")


def differences(want, have, path=""):
    """The fields of `want` (a section of a file) that `have` (the same section of the current settings) does not
    hold equal, as "path: file value, current value"; numbers equal within 1e-9 of their size."""
    out = []
    if isinstance(want, dict):
        if not isinstance(have, dict):
            return [f"{path or '/'}: file {json.dumps(want)[:80]}, current {json.dumps(have)[:80]}"]
        for k, v in want.items():
            if k not in have:
                out.append(f"{path}/{k}: in the file, not in the current settings")
            else:
                out += differences(v, have[k], f"{path}/{k}")
        return out
    if isinstance(want, list):
        if not isinstance(have, list) or len(have) != len(want):
            return [f"{path}: file {json.dumps(want)[:80]}, current {json.dumps(have)[:80]}"]
        for i, (a, b) in enumerate(zip(want, have)):
            out += differences(a, b, f"{path}/{i}")
        return out
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)  # noqa: E731
    if num(want) and num(have):
        ok = want == have or abs(want - have) <= 1e-9 * max(abs(want), abs(have))
    else:
        ok = want == have and type(want) is type(have) or (want is None and have is None)
    return [] if ok else [f"{path}: file {json.dumps(want)}, current {json.dumps(have)}"]


def alt(cur, a, b):
    """a, unless the current value is a already: then b."""
    return b if cur == a else a


def perturb(preset):
    """A copy of `preset` with fields changed in every section (each to a value the pages offer), and the list of the
    changes, as "section/field: old -> new"."""
    p = copy.deepcopy(preset)
    s = p["sections"]
    changes = []

    def put(sec, d, key, new, where=""):
        if isinstance(d, dict) and key in d and d[key] != new:
            changes.append(f"{sec}{where}/{key}: {json.dumps(d[key])} -> {json.dumps(new)}")
            d[key] = new

    if "scope" in s:
        x = s["scope"]
        put("scope", x, "span", alt(x.get("span"), 0.02, 0.05))
        put("scope", x, "level", alt(x.get("level"), 0.1, 0.2))
        put("scope", x, "holdoff", alt(x.get("holdoff"), 0.001, 0.002))
        put("scope", x, "position", alt(x.get("position"), 0.25, 0.4))
    if "spectrum" in s:
        x = s["spectrum"]
        put("spectrum", x, "nfft", alt(x.get("nfft"), 32768, 16384))
        put("spectrum", x, "window", alt(x.get("window"), "hann", "hft144d"))
        put("spectrum", x, "overlap", alt(x.get("overlap"), 0.75, 0.5))
        put("spectrum", x, "units", alt(x.get("units"), "density", "power"))
        ob = x.get("octave_bands") or {}
        put("spectrum", x, "octave_bands", {"on": not ob.get("on", False), "bands": alt(ob.get("bands"), 3, 6)})
        bp = x.get("band_power") or {}
        put("spectrum", x, "band_power", {"on": not bp.get("on", False), "lo_hz": alt(bp.get("lo_hz"), 200.0, 300.0),
                                          "hi_hz": alt(bp.get("hi_hz"), 2000.0, 3000.0)})
    if "spectrogram" in s:
        x = s["spectrogram"]
        put("spectrogram", x, "nfft", alt(x.get("nfft"), 4096, 8192))
        put("spectrogram", x, "overlap", alt(x.get("overlap"), 0.5, 0.75))
        put("spectrogram", x, "window", alt(x.get("window"), "hann", "hft144d"))
    if "measurements" in s:
        x = s["measurements"]
        put("measurements", x, "f_lo", alt(x.get("f_lo"), 30.0, 40.0))
        put("measurements", x, "f_hi", alt(x.get("f_hi"), 15000.0, 16000.0))
        put("measurements", x, "harmonics", alt(x.get("harmonics"), 7, 6))
    if "generator" in s:
        sig = s["generator"].get("signals", {})
        if "Tone 1" in sig:
            t = sig["Tone 1"]
            put("generator", t, "freq_hz", alt(t.get("freq_hz"), 1234.5, 1500.0), "/signals/Tone 1")
            put("generator", t, "dbfs", alt(t.get("dbfs"), -33.0, -34.0), "/signals/Tone 1")
            put("generator", t, "lock_fft_bin", False, "/signals/Tone 1")
            put("generator", t, "phase_deg", alt(t.get("phase_deg"), 10.0, 20.0), "/signals/Tone 1")
        for k in ("Tone 2", "Tone 3", "Tone 4"):
            if k in sig:
                t = sig[k]
                put("generator", t, "freq_hz", alt(t.get("freq_hz"), 2345.0, 2500.0), f"/signals/{k}")
                put("generator", t, "dbfs", alt(t.get("dbfs"), -35.0, -36.0), f"/signals/{k}")
    if "lockin" in s:
        x = s["lockin"]
        put("lockin", x, "stats_window", alt(x.get("stats_window"), 20, 40))
        for i, d in enumerate((x.get("demods") or [])[:2]):
            if isinstance(d, dict):
                put("lockin", d, "tau", alt(d.get("tau"), 0.2, 0.3), f"/demods/{i}")
                put("lockin", d, "harmonic", alt(d.get("harmonic"), 2, 3), f"/demods/{i}")
                put("lockin", d, "phase_deg", alt(d.get("phase_deg"), 15.0, 25.0), f"/demods/{i}")
                put("lockin", d, "freq_hz", alt(d.get("freq_hz"), 1500.0, 1600.0), f"/demods/{i}")
                put("lockin", d, "poles", alt(d.get("poles"), 2, 3), f"/demods/{i}")
    if "meters" in s:
        x = s["meters"]
        put("meters", x, "interval_s", alt(x.get("interval_s"), 0.5, 1.0))
        if x.get("panels"):
            put("meters", x["panels"][0], "digits", alt(x["panels"][0].get("digits"), 3, 2), "/panels/0")
        if isinstance(x.get("histogram"), dict):
            h = x["histogram"]
            put("meters", h, "bins", alt(h.get("bins"), 128, 256), "/histogram")
            put("meters", h, "window_s", alt(h.get("window_s"), 5.0, 10.0), "/histogram")
    if "fra" in s:
        x = s["fra"]
        put("fra", x, "points", alt(x.get("points"), 25, 30))
        put("fra", x, "low_hz", alt(x.get("low_hz"), 200.0, 150.0))
        put("fra", x, "high_hz", alt(x.get("high_hz"), 8000.0, 9000.0))
        put("fra", x, "level_dbfs", alt(x.get("level_dbfs"), -30.0, -32.0))
        put("fra", x, "settle_ms", alt(x.get("settle_ms"), 80.0, 90.0))
        if isinstance(x.get("gate"), dict):
            put("fra", x["gate"], "start_ms", alt(x["gate"].get("start_ms"), -3.0, -4.0), "/gate")
            put("fra", x["gate"], "end_ms", alt(x["gate"].get("end_ms"), 40.0, 45.0), "/gate")
    if "sweeps" in s:
        x = s["sweeps"]
        put("sweeps", x, "settle_ms", alt(x.get("settle_ms"), 350, 400))
        put("sweeps", x, "dwell_ms", alt(x.get("dwell_ms"), 600, 700))
        put("sweeps", x, "harmonics", alt(x.get("harmonics"), 8, 9))
        if isinstance(x.get("levels"), dict):
            put("sweeps", x["levels"], "start_dbfs", alt(x["levels"].get("start_dbfs"), -50, -55), "/levels")
    if "impedance" in s:
        x = s["impedance"]
        put("impedance", x, "points", alt(x.get("points"), 30, 40))
        put("impedance", x, "low_hz", alt(x.get("low_hz"), 30.0, 40.0))
        put("impedance", x, "settle_ms", alt(x.get("settle_ms"), 150.0, 200.0))
        put("impedance", x, "spot_hz", alt(x.get("spot_hz"), 1200.0, 1300.0))
    p["name"] = "live check B: every tool changed"
    return p, changes


def pattern_matches(pattern, name):
    """The gateway's pattern (preset_match_device): ? one character, * any run, without regard to case."""
    import fnmatch
    return fnmatch.fnmatchcase(name.lower(), pattern.lower().replace("[", "[[]"))


class Page:
    """The gear's side of the WebSocket: the newest state, the page's number and every preset_report."""

    def __init__(self, ws):
        self.ws = ws
        self.state = None
        self.states = 0
        self.page_id = None
        self.reports = []

    async def send(self, **m):
        await self.ws.send_str(json.dumps(m))

    async def pump(self):
        async for msg in self.ws:
            if msg.type == WSMsgType.TEXT:
                m = json.loads(msg.data)
                if m.get("type") == "state":
                    self.state = m
                    self.states += 1
                elif m.get("type") == "page":
                    self.page_id = m.get("id")
                elif m.get("type") == "preset_report":
                    self.reports.append(m)

    async def wait(self, cond, timeout, what):
        t0 = time.monotonic()
        while not cond():
            if time.monotonic() - t0 > timeout:
                raise TimeoutError(what)
            await asyncio.sleep(0.05)

    async def fresh_state(self, timeout=5, count=1):
        n = self.states
        await self.wait(lambda: self.states >= n + count, timeout, "a new state message")
        return self.state

    def reply(self):
        p = (self.state or {}).get("presets") or {}
        return p.get("message", ""), p.get("level", "")

    async def ask(self, **m):
        """A `preset` save or delete: the reply in the states after it."""
        await self.send(type="preset", **m)
        await self.fresh_state(count=2)
        return self.reply()

    async def load(self, timeout=60, **m):
        """A `preset` load: the report that comes when it ends."""
        n = len(self.reports)
        await self.send(type="preset", action="load", **m)
        await self.wait(lambda: len(self.reports) > n, timeout, "the load's report")
        await self.fresh_state(count=2)
        return self.reports[-1]


async def get(http, url):
    async with http.get(url) as r:
        return r.status, await r.read()


async def get_json(http, url):
    st, body = await get(http, url)
    return st, (json.loads(body) if st == 200 else body.decode("utf-8", "replace"))


def lines_of(report, kind=None):
    return [ln for ln in report.get("lines", []) if kind is None or ln.get("kind") == kind]


def show_report(report):
    print(f"  report of {report.get('name')!r}: {len(report.get('lines', []))} lines, {report.get('skipped')} skipped, "
          f"{report.get('notes')} notes")
    for ln in report.get("lines", []):
        print(f"    {ln.get('kind')}: {ln.get('text')}")


def compare_sections(title, want, have):
    """One check per section of `want`: the fields of the file that the current settings do not hold equal."""
    for key, sec in want["sections"].items():
        d = differences(sec, have["sections"].get(key))
        for line in d[:12]:
            print(f"      {key}{line}")
        check(f"{title}: {key}, fields that differ (count)", len(d), 0, 0)


async def run(args, run_state):
    url = f"http://127.0.0.1:{args.port}"
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                ws = await http.ws_connect(url + "/ws")
                break
            except OSError:
                if time.monotonic() - t0 > 15:
                    raise
                await asyncio.sleep(0.2)
        page = Page(ws)
        task = asyncio.create_task(page.pump())
        await page.send(type="views", scope=False, spectrum=False, spectrogram=False, readout=False, lockin=True)
        print(f"{gateway_name()} and the gear's Presets section")
        await page.wait(lambda: page.state is not None and page.state.get("input") is not None and
                        page.state.get("output") is not None and page.page_id is not None and
                        "presets" in page.state, 15, "a state with the streams and the presets")
        st = page.state
        inp, out = st["input"], st["output"]
        in_rate, out_rate = float(inp["rate"]), float(out["rate"])
        folder = Path(st["record"]["settings"]["dir"])
        run_state.folder = folder
        run_state.presets_existed = (folder / "presets").is_dir()
        run_state.snapshots_existed = (folder / "snapshots").is_dir()
        print(f"  input {inp['device']!r}, {in_rate:g} Hz, {inp['channels']} channels; output {out['device']!r}, "
              f"{out_rate:g} Hz, {out['channels']} channels; data folder {folder}")

        # ---- the settings the pages keep in the gateway, seeded as a first page seeds them --------------------------
        if st.get("spectrum_view") is None:
            await page.send(type="spectrum_view", units="power", octave_bands={"on": False, "bands": 3},
                            band_power={"on": False, "lo_hz": 20.0, "hi_hz": 20000.0})
        if st.get("meters_layout") is None:
            await page.send(type="meters", layout={
                "panels": [{"reading": "rms", "ch": 0, "unit": "dBFS", "digits": 2, "history": True},
                           {"reading": "level", "ch": 0, "weighting": "a", "time": "f", "unit": "dBFS", "digits": 1,
                            "history": True}],
                "trend": {"span": 60, "traces": [{"reading": "rms", "ch": 0, "unit": "dBFS"}]},
                "harmonics": {"on": False, "tone": 0, "window": "hann"}})
        if st.get("sweep_settings") is None:
            await page.send(type="sweep", action="settings", settings={
                "stimulus": "tone", "outputs": 3, "response": 0, "reference": None, "input": "raw",
                "levels": {"start_dbfs": -60, "stop_dbfs": 0, "step_db": 2},
                "freqs": {"mode": "one", "start_hz": 1000, "stop_hz": 10000, "per_decade": 3},
                "order": "levels_inner", "settle_ms": 300, "dwell_ms": 500, "window": "periods", "harmonics": 10,
                "thdn_target_pct": 1,
                "stops": {"load_ohm": 32, "thdn_db": {"on": False, "value": -40},
                          "compression_db": {"on": False, "value": 1}, "max_vrms": {"on": False, "value": 2},
                          "max_w": {"on": False, "value": 1}}})
        st = await page.fresh_state(count=2)
        check_yes("the pages' settings kept by the gateway after a first page (spectrum_view, meters_layout, "
                  "sweep_settings)", all(st.get(k) is not None for k in ("spectrum_view", "meters_layout",
                                                                          "sweep_settings")))

        # ---- A: the current settings, saved --------------------------------------------------------------------------
        print("preset A: the current settings, saved")
        code, a0 = await get_json(http, url + "/api/preset/current.json")
        check("GET /api/preset/current.json (HTTP status)", code, 200, 0)
        check_text("  its format and version", (a0.get("format"), a0.get("version")), ("soundcard-preset", 1))
        print(f"  program {a0.get('program')!r}, sections {list(a0.get('sections', {}))}")
        check("  sections, all but paths (count)", len(a0.get("sections", {})), 13 if "input_controls" in
              a0.get("sections", {}) else 12, 0)
        _, listed = await get_json(http, url + "/api/presets")
        run_state.had_a = any(i["file"] == FILE_A for i in listed.get("items", []))
        msg, level = await page.ask(action="save", name=NAME_A, note="live check", replace=run_state.had_a)
        run_state.saved_a = True
        check_text("save: the reply", (msg, level), (f"Saved {FILE_A}.", "ok"))
        msg, level = await page.ask(action="save", name=NAME_A, note="live check", replace=False)
        check_yes("save again without replace: the reply says that it exists", "exists" in msg and level == "warning",
                  msg)
        msg, level = await page.ask(action="save", name=NAME_A, note="live check", replace=True)
        check_text("save with replace: the reply", (msg, level), (f"Saved {FILE_A}.", "ok"))
        _, listed = await get_json(http, url + "/api/presets")
        item = next((i for i in listed.get("items", []) if i["file"] == FILE_A), None)
        check_yes("the list holds it, from the presets folder, with its size", item and item["source"] == "preset" and
                  item.get("bytes", 0) > 0, item)
        code, saved = await get_json(http, url + "/api/preset/file/" + FILE_A)
        check("GET /api/preset/file/... (HTTP status)", code, 200, 0)
        if code == 200:
            check_text("  its name and note", (saved.get("name"), saved.get("note")), (NAME_A, "live check"))
            compare_sections("the saved file against A", a0, saved)

        # ---- B: every tool changed, then A loaded back ---------------------------------------------------------------
        b, changes = perturb(a0)
        print(f"preset B: A with {len(changes)} fields changed")
        for c in changes:
            print(f"    {c}")
        per_section = {k: sum(1 for c in changes if c.startswith(k + "/")) for k in b["sections"]}
        check_yes("B changes a field in every section but the interface, the input's controls and filter",
                  all(n > 0 for k, n in per_section.items() if k not in ("audio_interface", "input_controls",
                                                                        "input_filter")), per_section)
        report = await page.load(preset=b, start_outputs=True)
        show_report(report)
        check("loading B: items skipped (count)", report.get("skipped", -1), 0, 0)
        _, now = await get_json(http, url + "/api/preset/current.json")
        compare_sections("after loading B, the current settings against B", b, now)
        report = await page.load(file=FILE_A, start_outputs=True)
        show_report(report)
        check("loading A back by its file: items skipped (count)", report.get("skipped", -1), 0, 0)
        check_text("  the report's name is the file's", report.get("name"), FILE_A)
        _, now = await get_json(http, url + "/api/preset/current.json")
        compare_sections("after loading A back, the current settings against A", a0, now)
        msg, level = page.reply()
        check_text("  the reply line", (msg, level), (f"Loaded {FILE_A}.", "ok"))

        # ---- Section 86.9's example: the eight demodulators ---------------------------------------------------------
        print(f"Section 86.9's example, tone 1 at 997 Hz and {args.dbfs:g} dBFS on outputs 1 and 2")
        demods = [{"on": True, "input": "single", "a": 1, "ref": "generator", "ref_index": 1, "harmonic": k,
                   "poles": 4, "tau": 0.1, "ratio_to": None if k == 1 else 1} for k in range(1, 9)]
        example = {"format": "soundcard-preset", "version": 1,
                   "name": "THD on the lock-in, harmonics 2 to 8 of tone 1",
                   "note": "Response on input 1. Tone 1 at 997 Hz, so that no mains harmonic falls on a tone harmonic.",
                   "sections": {"generator": {"signals": {"Tone 1": {"freq_hz": 997, "dbfs": args.dbfs,
                                                                     "outputs": [1, 2], "on": True}}},
                                "lockin": {"rate": 100, "means": 2, "stats_window": 30,
                                           "plls": [{"on": False}, {"on": False}], "demods": demods}}}
        run_state.tone_on = True
        report = await page.load(preset=example, start_outputs=True)
        show_report(report)
        check("loading the example: items skipped (count)", report.get("skipped", -1), 0, 0)
        st = page.state
        tone_hz = float(st["tone"].get("freq_hz", 0))
        check_yes("  tone 1 plays on outputs 1 and 2", st["tone"].get("on") and st["tone"].get("channels") == 3,
                  {k: st["tone"].get(k) for k in ("on", "freq_hz", "dbfs", "channels")})
        lk = st["lockin"]["demods"]
        check_yes("  the state: demodulators 1 to 8 on, at harmonics 1 to 8 of tone 1 (from 0: ref_index 0)",
                  all(lk[k]["on"] and lk[k]["harmonic"] == k + 1 and lk[k]["ref"] == "generator" and
                      lk[k]["ref_index"] == 0 for k in range(8)))
        check_yes("  the state: demodulator 1 with no ratio, 2 to 8 to demodulator 1 (from 0: -1, then 0)",
                  lk[0]["ratio_to"] == -1 and all(lk[k]["ratio_to"] == 0 for k in range(1, 8)),
                  [lk[k]["ratio_to"] for k in range(8)])
        await asyncio.sleep(3.0)  # 4 poles of 0.1 s settle within about a second
        code, body = await get(http, url + "/api/trace/lockin.csv")
        check("GET /api/trace/lockin.csv (HTTP status)", code, 200, 0)
        rows = [r for r in csv.reader(io.StringIO(body.decode("utf-8"))) if r and not r[0].startswith("#")]
        head, rows = rows[0], rows[1:9]
        col = {k: head.index(k) for k in head}
        def yes(v):  # the CSV's flags: 1.0 and 0.0 (files.cpp, cell_bool), or true and false
            v = v.strip().lower()
            return v == "true" or (v not in ("", "false", "nan") and float(v) != 0.0)
        check("  the snapshot's demodulators (rows)", len(rows), 8, 0)
        r1 = None
        for k, r in enumerate(rows):
            f, rr = float(r[col["ref_hz"]]), float(r[col["r"]])
            r1 = rr if k == 0 else r1
            rel = 20 * math.log10(rr / r1) if r1 and rr > 0 else float("nan")
            print(f"    demodulator {k + 1}: enabled {r[col['enabled']]}, reference {f:.4f} Hz, R "
                  f"{20 * math.log10(rr) if rr > 0 else float('nan'):.1f} dBFS ({rel:.1f} dB to harmonic 1), "
                  f"reference missing {r[col['ref_missing']]}, settled {r[col['settled']]}")
        check_yes("  each enabled, its reference present", all(yes(r[col["enabled"]]) and not yes(r[col["ref_missing"]])
                                                                 for r in rows))
        check("  each at its harmonic of tone 1's frequency (largest error, Hz)",
              max(abs(float(r[col["ref_hz"]]) - (k + 1) * tone_hz) for k, r in enumerate(rows)), 0.0, 1e-6 * 8 * tone_hz)
        await page.send(type="tone", on=False)
        await page.fresh_state(count=2)
        run_state.tone_on = not (page.state["tone"].get("on") is False)
        check_yes("tone 1 off again", not run_state.tone_on)

        # ---- what a load skips, and the names as patterns ---------------------------------------------------------
        print("a device not present, a tone above half the rate, a harmonic above half the rate")
        harm = math.ceil(in_rate / 2 / 3000.0)
        bad = {"format": "soundcard-preset", "version": 1, "name": "live check: what is skipped", "sections": {
            "audio_interface": {"input": {"name": "No such input (preset live check)", "mode": "default", "rate": 0}},
            "generator": {"signals": {"Tone 1": {"freq_hz": 3000, "on": False},
                                      "Tone 2": {"freq_hz": 0.6 * out_rate, "dbfs": -40, "on": False}}},
            "lockin": {"demods": [None] * 7 + [{"on": True, "ref": "generator", "ref_index": 1, "harmonic": harm,
                                                "a": 1}]}}}
        tone2_before = page.state["tones"][0].get("freq_hz")
        d8_before = dict(page.state["lockin"]["demods"][7])
        report = await page.load(preset=bad, start_outputs=True)
        show_report(report)
        skipped = [ln["text"] for ln in lines_of(report, "skipped")]
        check_yes("the input not present: the interface skipped, named",
                  any("No such input (preset live check)" in t and "is not present" in t for t in skipped))
        check_yes("Tone 2 at 0.6 of the output's rate: skipped, not below half the rate",
                  any(t.startswith("Generator: Tone 2 skipped") and "not below half the rate" in t for t in skipped))
        check_yes(f"demodulator 8 at harmonic {harm} of Tone 1's 3 kHz: skipped, not below half the rate",
                  any(f"demodulator 8 skipped: harmonic {harm} of Tone 1's 3 kHz" in t for t in skipped))
        check_text("  the input left as it was", page.state["input"]["device"], inp["device"])
        check_text("  Tone 2's frequency left as it was", page.state["tones"][0].get("freq_hz"), tone2_before)
        check_text("  demodulator 8's harmonic left as it was", page.state["lockin"]["demods"][7].get("harmonic"),
                   d8_before.get("harmonic"))
        mode = a0["sections"]["audio_interface"]["input"]["mode"]
        # The gateway looks for a preset's device among the ASIO drivers for the mode "asio" and among the system's
        # endpoints for the others (load_audio in gateway/src/preset.cpp); the patterns are matched against those.
        names = [d["name"] for d in page.state["devices"]["inputs"]
                 if (d.get("backend", "system") == "asio") == (mode == "asio")]
        pat = "?" + inp["device"][1:]
        found = [n for n in names if pattern_matches(pat, n)]
        print(f"the input's name as a pattern: {pat!r} finds {found}")
        if found and found[0] == inp["device"]:
            report = await page.load(preset={"format": "soundcard-preset", "version": 1, "name": "live check: pattern",
                                             "sections": {"audio_interface": {"input": {"name": pat, "mode": mode}}}})
            show_report(report)
            check_yes("  the input found by the pattern, already open as the preset has it",
                      any("already open" in ln["text"] for ln in lines_of(report, "set")) and report.get("skipped") == 0)
        else:
            print("  not loaded: the pattern's first device is not the one in use")
        star = [n for n in names if pattern_matches("*", n)]
        if len(star) > 1 and star[0] == inp["device"]:
            report = await page.load(preset={"format": "soundcard-preset", "version": 1, "name": "live check: *",
                                             "sections": {"audio_interface": {"input": {"name": "*", "mode": mode}}}})
            show_report(report)
            check_yes("the pattern * finds every input: the first taken, the others named in a note",
                      any("also matches" in ln["text"] and "was taken" in ln["text"]
                          for ln in lines_of(report, "note")) and report.get("skipped") == 0)
        else:
            why = ("only one input of the mode's kind is listed" if len(star) <= 1 else
                   f"the first input listed, {star[0]!r}, is not the one in use")
            print(f"  * not loaded: {why} ({len(star)} inputs)")
        check_text("the input in use after the patterns", page.state["input"]["device"], inp["device"])

        # ---- a snapshot's preset ---------------------------------------------------------------------------------------
        print("a snapshot's preset.json")
        async with http.post(url + "/api/snapshot") as r:
            code, answer = r.status, await r.json(content_type=None)
        check("POST /api/snapshot (HTTP status)", code, 200, 0)
        st = await page.fresh_state(count=2)
        items = st["files"].get("items", [])
        newest = items[0] if items else {}
        if newest and not newest.get("saved"):
            await page.send(type="files", action="save", id=newest["id"])
            st = await page.fresh_state(count=3)
            items = st["files"].get("items", [])
            newest = items[0] if items else {}
        snap = newest.get("name", "")
        if newest.get("saved"):
            run_state.snapshots.add(snap)
        print(f"  answer {answer}; snapshot {snap!r}, saved {newest.get('saved')}")
        _, listed = await get_json(http, url + "/api/presets")
        sfile = f"snapshots/{snap}/preset.json"
        item = next((i for i in listed.get("items", []) if i["file"] == sfile), None)
        check_yes("the list holds the snapshot's preset, marked as a snapshot's", item and item["source"] == "snapshot",
                  item)
        code, sp = await get_json(http, url + "/api/preset/file/" + sfile)
        check("GET its preset.json (HTTP status)", code, 200, 0)
        if code == 200:
            check_text("  its format and name", (sp.get("format"), sp.get("name")),
                       ("soundcard-preset", f"snapshot {snap}"))
        msg, level = await page.ask(action="delete", file=sfile)
        check_yes("the preset message's Delete refuses a snapshot's preset", msg.startswith("Not deleted") and
                  level == "error", msg)
        await page.send(type="files", action="delete_snapshot", name=snap)
        await page.fresh_state(count=2)
        _, listed = await get_json(http, url + "/api/presets")
        check_yes("the snapshot deleted with the Files page's Delete: its preset leaves the list",
                  not any(i["file"] == sfile for i in listed.get("items", [])))
        if not (folder / "snapshots" / snap).exists():
            run_state.snapshots.discard(snap)

        # ---- Delete ------------------------------------------------------------------------------------------------
        print("Delete")
        msg, level = await page.ask(action="delete", file=FILE_A)
        check_text("delete A: the reply", (msg, level), (f"Deleted {FILE_A}.", "ok"))
        _, listed = await get_json(http, url + "/api/presets")
        check_yes("  A leaves the list", not any(i["file"] == FILE_A for i in listed.get("items", [])))
        run_state.saved_a = (folder / "presets" / f"{NAME_A}.json").exists()
        run_state.lines += sum(len(r.get("lines", [])) for r in page.reports)
        task.cancel()
        await ws.close()


class RunState:
    def __init__(self):
        self.folder = None
        self.presets_existed = True
        self.snapshots_existed = True
        self.saved_a = False
        self.had_a = False
        self.snapshots = set()
        self.tone_on = False
        self.lines = 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8793)
    ap.add_argument("--dbfs", type=float, default=-30.0, help="the example's tone level (the file's is -10 dBFS)")
    args = ap.parse_args()
    if programs.engines_running():
        print("an engine runs already: this check starts its own, and a gateway attaches to any engine; stop it first")
        sys.exit(2)
    bindir = programs.engine_dir()
    logdir = Path(tempfile.mkdtemp(prefix="scm-presets-"))
    print(f"engine {bindir / programs.ENGINE}; gateway {gateway_name()}; logs in {logdir}")
    run_state = RunState()
    elog = open(logdir / "engine.txt", "w")
    glog = open(logdir / "gateway.txt", "w")
    eng = subprocess.Popen([str(bindir / programs.ENGINE), "--capture-shared", "--render-shared"], stdout=elog,
                           stderr=subprocess.STDOUT)
    gw = None
    try:
        t0 = time.monotonic()
        while True:  # the engine is up once its directory names it
            pid = None
            try:
                probe = Engine("presets-probe").connect()
                pid = probe.pid
                probe.close()
            except EngineGone:
                pass
            if pid == eng.pid:
                break
            if eng.poll() is not None or time.monotonic() - t0 > 10:
                raise RuntimeError(f"the engine did not start; see {logdir / 'engine.txt'}")
            time.sleep(0.2)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog, stderr=subprocess.STDOUT)
        try:
            asyncio.run(run(args, run_state))
        except Exception as e:  # a failed check; the cleanup below still runs
            FAILED.append(f"the run stopped: {e!r}")
            print(f"  FAIL the run stopped early: {e!r}")
            traceback.print_exc()
    finally:
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("presets-stop").connect()
            r = e.command(L.CMD_SHUTDOWN)
            print(f"engine: {r['reply']}")
            e.close()
            eng.wait(10)
        except Exception as ex:
            print(f"engine did not stop by command ({ex}); terminating it")
            eng.terminate()
        elog.close()
        glog.close()
    # the report in the gateway's console (gw_log: 'preset "NAME": KIND: TEXT')
    logged = sum(1 for ln in (logdir / "gateway.txt").read_text(errors="replace").splitlines() if 'preset "' in ln)
    check("the report's lines in the gateway's console (lines, at least those the page got)",
          min(logged, run_state.lines), run_state.lines, 0)
    # the data folder as it was: this run's preset, snapshot and folders removed
    f = run_state.folder
    if f is not None:
        if run_state.saved_a and not run_state.had_a and (f / "presets" / f"{NAME_A}.json").exists():
            (f / "presets" / f"{NAME_A}.json").unlink()
        for snap in run_state.snapshots:
            shutil.rmtree(f / "snapshots" / snap, ignore_errors=True)
        for sub, existed in (("presets", run_state.presets_existed), ("snapshots", run_state.snapshots_existed)):
            p = f / sub
            if not existed and p.is_dir() and not any(p.iterdir()):
                p.rmdir()
        check_yes("the data folder's presets and snapshots folders as they were",
                  (f / "presets").is_dir() == run_state.presets_existed and
                  (f / "snapshots").is_dir() == run_state.snapshots_existed)
    print(f"{len(FAILED)} checks failed: {'; '.join(FAILED)}" if FAILED else "all checks passed")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
