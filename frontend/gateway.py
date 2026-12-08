"""Gateway between the engine's shared memory and the page (notes/framework/interfaces.md, Section 8).

It finds the engine, reads its input stream, computes the scope, the spectrum and the spectrogram rows, serves the page, and passes the
page's tone settings to the engine as commands. Run it after the engine:

    python frontend/gateway.py [--host 127.0.0.1] [--port 8765]

and open http://127.0.0.1:8765/ in a browser."""
import argparse
import asyncio
import json
import math
import os
import pathlib
import struct
import time
from collections import deque

import numpy as np
from aiohttp import WSMsgType, web

from scm_client import layout as L
from scm_client.accent import read_accent
from scm_client.engine import Engine, EngineGone, StreamMapping
from scm_client.processing import AVERAGE_MODES, CROSS_KINDS, LENGTHS, WINDOWS, Scope, Spectrogram, Spectrum
from scm_client.reader import StreamReader

WEB = pathlib.Path(__file__).resolve().parent / "web"
HEADER = struct.Struct("<IIIIdd")  # kind, channels, points, flags, x0, dx (interfaces.md, Section 8)
SGRAM = struct.Struct("<IIdd")  # spectrogram extension: rows, channel, row interval, time of the first row
KIND_SCOPE, KIND_SPECTRUM, KIND_SPECTROGRAM = 1, 2, 3
VIEWS = ("scope", "spectrum", "spectrogram")
FLAG_MINMAX = 1
FLAG_CROSS = 2  # spectrum: the last row is the cross-spectrum of the pair
SCOPE_KEYS = ("span", "mode", "level", "channel", "slope", "position", "holdoff")


def _text(b):
    return bytes(b).split(b"\0", 1)[0].decode("utf-8", errors="replace")


def _stream_info(slot, s):
    return {
        "slot": slot, "direction": "input" if int(s["direction"]) == 0 else "output",
        "device": _text(s["device_name"]), "state": L.STREAM_STATES.get(int(s["stream_state"]), "?"),
        "share_mode": "exclusive" if int(s["share_mode"]) == 0 else "shared",
        "wait_mode": "event" if int(s["wait_mode"]) == 0 else "timer",
        "rate": int(s["sample_rate"]), "channels": int(s["channels"]),
        "format": L.FORMATS.get(int(s["device_format"]), "?"), "buffer_frames": int(s["buffer_frames"]),
        "measured_rate_hz": float(s["measured_rate_hz"]), "session": int(s["session"]),
        "counters": {k: int(s[k]) for k in ("packets", "gap_events", "gap_frames", "refused_packets", "discontinuities",
                                             "timestamp_errors", "silent_packets", "repeated_packets",
                                             "position_corrections", "clipped_samples", "time_mismatches")},
        # Windows' processing of a shared-mode input (interfaces.md Section 17).
        "processing": {
            "raw_supported": bool(s["raw_supported"]), "raw_active": bool(s["raw_active"]),
            "effects_known": bool(s["effects_known"]), "effects_on": L.effect_names(int(s["effects_on"])),
            "effects_fixed": L.effect_names(int(s["effects_fixed"])),
            "switched_off": L.effect_names(int(s["effects_switched_off"])),
            "sysfx": {-1: "not set", 0: "on", 1: "off"}.get(int(s["sysfx_value"]), "?"),
            "sysfx_changed": bool(s["sysfx_changed"]),
            "mode": "exclusive" if int(s["share_mode"]) == 0 else ("raw" if int(s["processing_mode"]) == 0 else "default")},
    }


class Gateway:
    def __init__(self, fps):
        self.period = 1.0 / fps
        self.engine = None
        self.stream = None  # input StreamMapping
        self.stream_key = None
        self.reader = self.scope = self.spectrum = self.spectrogram = None
        self.sockets = set()
        self.views = {}  # socket -> the views it shows
        self.running = True
        self.scope_cfg = {"span": 0.01, "mode": "auto", "level": 0.0, "channel": 0, "slope": "rising",
                          "position": 0.1, "holdoff": 0.0, "pixels": 1200}
        self.sgram_cfg = {"nfft": 2048, "window": "hann", "overlap": 0.75, "channel": 0}
        self.spec_cfg = {"nfft": 8192, "window": "flattop", "average": "linear", "length_by": "unbounded",
                         "count": 100, "seconds": 1.0, "cross": "off", "pair": [0, 1]}
        self.tone = {"on": False, "freq_hz": 1000.0, "dbfs": -20.0, "channels": 0, "applied_dbfs": None,
                     "message": ""}
        self.input_message = ""  # the engine's reply to the last request about the input's processing
        self.sysfx_by_us = False  # this gateway asked the engine to switch the enhancements off
        self.status, self.level = "looking for the engine", "error"
        self.state = None
        self.events = deque(maxlen=30)
        self.event_next = None
        self.accent = read_accent()
        self.sent_scope = None
        self.sent_spec = None
        self.state_dirty = True

    # ---- engine connection ----------------------------------------------------------------------------------------

    def _connect(self):
        try:
            self.engine = Engine("gateway").connect()
        except EngineGone as e:
            self.engine = None
            self._set_status(f"no engine running ({e})", "error")
            return
        self.event_next = max(0, self.engine.event_count() - 30)
        self._set_status("engine found", "ok")

    def _disconnect(self, why):
        self._close_stream()
        if self.engine is not None:
            try:
                self.engine.close()
            except Exception:
                pass
        self.engine = None
        self.state = None
        self.tone.update(on=False, applied_dbfs=None, message="")
        self._set_status(why, "error")

    def _close_stream(self):
        if self.stream is not None:
            self.reader = None
            self.stream.close()
        self.stream = self.stream_key = self.scope = self.spectrum = self.spectrogram = None

    def _set_status(self, text, level):
        if (text, level) != (self.status, self.level):
            self.status, self.level = text, level
            self.state_dirty = True

    def _input_slot(self):
        for i in range(int(self.state["stream_count"]) if self.state is not None else 0):
            s = self.state["streams"][i]
            if int(s["in_use"]) and int(s["direction"]) == 0:
                return i, s
        return None, None

    def _output_slot(self):
        for i in range(int(self.state["stream_count"]) if self.state is not None else 0):
            s = self.state["streams"][i]
            if int(s["in_use"]) and int(s["direction"]) == 1:
                return i, s
        return None, None

    def _check_stream(self):
        st = self.engine.state()
        if st is None:
            return
        self.state = st
        slot, s = self._input_slot()
        if slot is None:
            self._close_stream()
            self._set_status("the engine has no input stream", "warning")
            return
        key = (_text(s["stream_mapping"]), int(s["generation"]))
        if key != self.stream_key:
            self._close_stream()
            self.stream = StreamMapping(key[0])
            self.stream_key = key
            self.reader = StreamReader(self.stream, self.stream.rate)
            self.scope = Scope(self.stream.rate, self.stream.channels)
            self.scope.configure(**{k: self.scope_cfg[k] for k in SCOPE_KEYS})
            self.spectrum = Spectrum(self.stream.rate, self.stream.channels)
            self._configure_spectrum()
            self.spectrogram = Spectrogram(self.stream.rate, self.stream.channels)
            self._configure_spectrogram()
            self.sent_scope = self.sent_spec = None
            self.state_dirty = True
        state = L.STREAM_STATES.get(int(s["stream_state"]), "?")
        c = s
        # The first packet of every session carries the driver's discontinuity flag in shared mode, so only
        # discontinuities beyond one per session count as breaks.
        extra_disc = max(0, int(c["discontinuities"]) - max(1, int(c["session"])))
        warn = int(c["gap_events"]) + extra_disc + int(c["repeated_packets"]) + int(c["time_mismatches"]) + \
            int(c["refused_packets"])
        if state != "running":
            self._set_status(f"input stream {state}", "warning")
        elif warn:
            self._set_status("running, with breaks in the input (see the counters)", "warning")
        else:
            self._set_status("running", "ok")

    def _read(self):
        for _ in range(4):  # catch up if more than a second is waiting
            r = self.reader.poll()
            if len(r.data):
                self.scope.feed(r.first_index, r.data, r.pieces)
                self.spectrum.feed(r.first_index, r.data, r.pieces)
                self.spectrogram.feed(r.first_index, r.data, r.pieces)
            if len(r.data) < self.reader.max_frames:
                break

    def _read_events(self):
        evs, count = self.engine.events(self.event_next)
        self.event_next = count
        if evs:
            self.events.extend(evs)
            self.state_dirty = True

    # ---- messages to the page ---------------------------------------------------------------------------------------

    def _configure_spectrum(self):
        c = self.spec_cfg
        sp = self.spectrum
        sp.configure(nfft=c["nfft"], window_kind=c["window"], mode=c["average"], length_by=c["length_by"],
                     count=c["count"], seconds=c["seconds"], cross=c["cross"], pair=c["pair"])
        c.update(nfft=sp.nfft, window=sp.window_kind, average=sp.mode, length_by=sp.length_by, count=sp.count,
                 seconds=sp.seconds, cross=sp.cross, pair=list(sp.pair))

    def _configure_spectrogram(self):
        c = self.sgram_cfg
        self.spectrogram.configure(c["nfft"], c["window"], c["overlap"], c["channel"])
        c.update(nfft=self.spectrogram.nfft, window=self.spectrogram.window_kind, overlap=self.spectrogram.overlap,
                 channel=self.spectrogram.channel)

    def _wanted(self, view):
        return [ws for ws in self.sockets if view in self.views.get(ws, ())]

    async def _broadcast(self, data, view=None):
        dead = []
        for ws in (list(self.sockets) if view is None else self._wanted(view)):
            try:
                if isinstance(data, bytes):
                    await ws.send_bytes(data)
                else:
                    await ws.send_str(data)
            except (ConnectionError, RuntimeError):
                dead.append(ws)
        for ws in dead:
            self.sockets.discard(ws)

    async def _send_traces(self):
        tr = self.scope.trace(int(self.scope_cfg["pixels"]))
        if tr is not None and tr is not self.sent_scope and self._wanted("scope"):
            self.sent_scope = tr
            x0, dx, v, mm = tr
            ch, pts = v.shape
            await self._broadcast(HEADER.pack(KIND_SCOPE, ch, pts, FLAG_MINMAX if mm else 0, x0, dx) +
                                  np.ascontiguousarray(v, dtype="<f4").tobytes(), "scope")
        key = (self.spectrum.version, self.spectrum.total)
        if self.spectrum.segments and key != self.sent_spec and self._wanted("spectrum"):
            self.sent_spec = key
            db, cross = self.spectrum.dbfs()
            ch, pts = db.shape
            await self._broadcast(HEADER.pack(KIND_SPECTRUM, ch, pts, FLAG_CROSS if cross else 0, 0.0,
                                              self.spectrum.rate / self.spectrum.nfft) +
                                  np.ascontiguousarray(db, dtype="<f4").tobytes(), "spectrum")
        rows = self.spectrogram.take()  # taken even without a viewer, so that rows do not pile up
        if rows is not None and self._wanted("spectrogram"):
            r, flags, t0 = rows
            sg = self.spectrogram
            pad = (-len(flags)) % 4
            await self._broadcast(HEADER.pack(KIND_SPECTROGRAM, 1, sg.bins, 0, 0.0, sg.rate / sg.nfft) +
                                  SGRAM.pack(len(flags), sg.channel, sg.row_interval, t0) + flags.tobytes() +
                                  bytes(pad) + np.ascontiguousarray(r, dtype="<f4").tobytes(), "spectrogram")

    def _readout(self):
        out = {"type": "readout", "peaks": [], "triggered": False, "missed_frames": 0, "segments": 0}
        if self.spectrum is not None:
            p = self.spectrum.power()
            sp = self.spectrum
            out.update(segments=sp.segments, target=sp.target, complete=sp.complete, hold=sp.hold,
                       data_seconds=sp.data_seconds)
            if p is not None:
                for c in range(p.shape[0]):
                    pk = self.spectrum.peak(p, c)
                    if pk:
                        out["peaks"].append({"channel": c, **pk})
        if self.scope is not None:
            out["triggered"] = bool(self.scope.triggered)
            out["run_state"] = self.scope.run_state
        if self.reader is not None:
            out["missed_frames"] = int(self.reader.missed_total)
        return json.dumps(out)

    def _state_message(self):
        m = {"type": "state", "status": self.status, "level": self.level, "running": self.running,
             "engine": None, "input": None, "output": None, "tone": self.tone, "scope": dict(self.scope_cfg),
             "spectrum": dict(self.spec_cfg), "spectrogram": dict(self.sgram_cfg), "events": list(self.events)[-12:], "accent_source": self.accent["source"],
             "input_message": self.input_message}
        if self.engine is not None:
            m["engine"] = {"pid": self.engine.pid, "heartbeat_ms": self.engine.heartbeat_ms}
        if self.state is not None:
            i, s = self._input_slot()
            if i is not None:
                m["input"] = _stream_info(i, s)
            o, s = self._output_slot()
            if o is not None:
                m["output"] = _stream_info(o, s)
            if int(self.state["last_error"]):
                m["last_error"] = _text(self.state["last_error_text"])
        if self.spectrum is not None:
            m["spectrum"].update(bin_hz=self.spectrum.rate / self.spectrum.nfft, target=self.spectrum.target,
                                 hold=self.spectrum.hold, complete=self.spectrum.complete)
        if self.scope is not None:
            m["scope"]["run_state"] = self.scope.run_state
        if self.spectrogram is not None:
            sg = self.spectrogram
            m["spectrogram"].update(bin_hz=sg.rate / sg.nfft, bins=sg.bins, row_interval_s=sg.row_interval,
                                    rows_averaged=sg.average)
        return json.dumps(m)

    # ---- the loop ---------------------------------------------------------------------------------------------------

    async def pump(self):
        t_retry = t_state = t_readout = t_check = 0.0
        while True:
            t = time.monotonic()
            try:
                if self.engine is None:
                    if t >= t_retry:
                        t_retry = t + 1.0
                        self._connect()
                if self.engine is not None:
                    if not self.engine.alive():
                        raise EngineGone("the engine stopped (its heartbeat stopped)")
                    if t >= t_check:
                        t_check = t + 0.25
                        self._check_stream()
                        self._read_events()
                    if self.reader is not None:
                        self._read()
                        if self.running and self.sockets:
                            await self._send_traces()
                        if self.sockets and t >= t_readout:
                            t_readout = t + 0.2
                            await self._broadcast(self._readout())
            except (EngineGone, FileNotFoundError, ValueError) as e:
                self._disconnect(str(e))
            if self.sockets and (self.state_dirty or t >= t_state):
                t_state = t + 1.0
                self.state_dirty = False
                await self._broadcast(self._state_message())
            await asyncio.sleep(max(0.0, self.period - (time.monotonic() - t)))

    # ---- messages from the page ---------------------------------------------------------------------------------------

    async def handle(self, m):
        kind = m.get("type")
        if kind == "scope":
            for k in ("span", "level", "position", "holdoff"):
                if k in m:
                    self.scope_cfg[k] = float(m[k])
            if m.get("mode") in ("auto", "normal", "free"):
                self.scope_cfg["mode"] = m["mode"]
            if m.get("slope") in ("rising", "falling"):
                self.scope_cfg["slope"] = m["slope"]
            if "channel" in m:
                self.scope_cfg["channel"] = int(m["channel"])
            if "pixels" in m:
                self.scope_cfg["pixels"] = int(min(max(int(m["pixels"]), 100), 4000))
            if self.scope is not None:
                sc = self.scope
                sc.configure(**{k: self.scope_cfg[k] for k in SCOPE_KEYS})
                action = m.get("action")
                if action == "run":
                    sc.run()
                elif action == "stop":
                    sc.stop()
                elif action == "single":
                    sc.single()
                if sc.run_state == "running" and action is None:
                    sc.last = None  # new settings: the next trace follows them
                self.scope_cfg.update(span=sc.span, level=sc.level, channel=sc.channel, position=sc.position,
                                      holdoff=sc.holdoff)
        elif kind == "spectrogram":
            for k in ("nfft", "channel"):
                if k in m:
                    self.sgram_cfg[k] = int(m[k])
            if m.get("window") in WINDOWS:
                self.sgram_cfg["window"] = m["window"]
            if "overlap" in m:
                self.sgram_cfg["overlap"] = float(m["overlap"])
            if self.spectrogram is not None:
                self._configure_spectrogram()
        elif kind == "views":
            ws = m.get("_socket")
            if ws is not None:
                self.views[ws] = {v for v in VIEWS if m.get(v, True)}
                self.sent_scope = self.sent_spec = None
        elif kind == "spectrum":
            c = self.spec_cfg
            if "nfft" in m:
                c["nfft"] = int(m["nfft"])
            if m.get("window") in WINDOWS:
                c["window"] = m["window"]
            if m.get("average") in AVERAGE_MODES:
                c["average"] = m["average"]
            if m.get("length_by") in LENGTHS:
                c["length_by"] = m["length_by"]
            if "count" in m:
                c["count"] = int(m["count"])
            if "seconds" in m:
                c["seconds"] = float(m["seconds"])
            if m.get("cross") in CROSS_KINDS:
                c["cross"] = m["cross"]
            if "pair" in m:
                c["pair"] = [int(m["pair"][0]), int(m["pair"][1])]
            if self.spectrum is not None:
                self._configure_spectrum()
                action = m.get("action")
                if action == "restart":
                    self.spectrum.clear()
                elif action == "stop":
                    self.spectrum.hold = True
                elif action == "continue":
                    self.spectrum.hold = False
        elif kind == "tone":
            await self._tone(m)
        elif kind == "input":
            await self._input(m)
        elif kind == "run":
            self.running = bool(m.get("running", True))
        self.state_dirty = True

    async def _tone(self, m):
        t = self.tone
        if "freq_hz" in m:
            t["freq_hz"] = float(m["freq_hz"])
        if "dbfs" in m:
            t["dbfs"] = float(m["dbfs"])
        if "channels" in m:
            t["channels"] = int(m["channels"])
        on = bool(m.get("on", t["on"]))
        if self.engine is None:
            t["message"] = "no engine"
            return
        if not (math.isfinite(t["freq_hz"]) and math.isfinite(t["dbfs"])):
            t["message"] = "frequency or level is not a number"
            return
        eng = self.engine
        if on:
            call = lambda: eng.command(L.CMD_TONE_SET, target=0, args=(t["freq_hz"], 10.0 ** (t["dbfs"] / 20.0)),
                                       iargs=(t["channels"],))
        elif t["on"]:
            call = lambda: eng.command(L.CMD_TONE_OFF, target=0)
        else:
            return
        try:
            r = await asyncio.get_running_loop().run_in_executor(None, call)
        except Exception as e:  # the engine went away during the command
            t["message"] = f"command failed: {e}"
            return
        if r["status"] == L.CS_DONE and r["result_code"] == 0:
            t["on"] = on
            t["applied_dbfs"] = 20.0 * math.log10(r["results"][1]) if on and r["results"][1] > 0 else None
            t["message"] = r["reply"]
        else:
            t["message"] = r["reply"] or f"status {r['status']}"

    async def _input(self, m):
        """The page's requests about Windows' processing of the input (interfaces.md Section 17.3)."""
        action = m.get("action")
        if action == "open_settings":  # Windows' sound settings, on the engine's computer
            try:
                os.startfile("ms-settings:sound")
                self.input_message = "Windows' sound settings opened on the engine's computer"
            except OSError as e:
                self.input_message = f"could not open the sound settings: {e}"
            return
        if self.engine is None:
            self.input_message = "no engine"
            return
        eng = self.engine
        if action in ("raw", "default", "exclusive"):
            mode = {"raw": L.INPUT_SHARED_RAW, "default": L.INPUT_SHARED_DEFAULT, "exclusive": L.INPUT_EXCLUSIVE}[action]
            call = lambda: eng.command(L.CMD_INPUT_REOPEN, target=0, iargs=(mode,), timeout=10.0)
        elif action == "sysfx_off":
            if m.get("consent") is not True:  # the page asks the user first; without the answer, nothing happens
                self.input_message = "switching the enhancements off needs your consent"
                return
            call = lambda: eng.command(L.CMD_SYSFX_DISABLE, target=0, iargs=(1,), timeout=10.0)
        elif action == "sysfx_restore":
            call = lambda: eng.command(L.CMD_SYSFX_RESTORE, target=0, timeout=10.0)
        else:
            return
        try:
            r = await asyncio.get_running_loop().run_in_executor(None, call)
        except Exception as e:  # the engine went away during the command
            self.input_message = f"command failed: {e}"
            return
        ok = r["status"] == L.CS_DONE and r["result_code"] == 0
        if action == "sysfx_off":
            self.sysfx_by_us = ok
        elif action == "sysfx_restore" and ok:
            self.sysfx_by_us = False
        self.input_message = r["reply"] or f"status {r['status']}"

    async def shutdown(self):
        if self.engine is not None and self.sysfx_by_us:  # put Windows' setting back before the gateway goes
            try:
                await asyncio.get_running_loop().run_in_executor(
                    None, lambda: self.engine.command(L.CMD_SYSFX_RESTORE, target=0, timeout=5.0))
            except Exception:
                pass  # the engine restores it when this client's heartbeat stops, or at its next start
        if self.engine is not None and self.tone["on"]:
            try:
                await asyncio.get_running_loop().run_in_executor(
                    None, lambda: self.engine.command(L.CMD_TONE_OFF, target=0, timeout=1.0))
            except Exception:
                pass
        self._disconnect("gateway stopped")


def make_app(gw):
    async def index(request):
        return web.FileResponse(WEB / "index.html", headers={"Cache-Control": "no-store"})

    async def theme(request):
        a = gw.accent
        css = ("/* The user's Windows accent, read with UISettings.GetColorValue when the gateway started\n"
               "   (interfaces.md, Section 9, [U2]); fallback #0F6CBD, Fluent 2 brandWeb 80 [U3].\n"
               f"   Source of these values: {a['source']}. */\n"
               ":root {\n"
               f"    --accent: {a['Accent']};\n"
               f"    --accent-dark1: {a['AccentDark1']};  /* AccentFillColorDefault in the light theme [U1] */\n"
               f"    --accent-dark2: {a['AccentDark2']};  /* AccentTextFillColorPrimary in the light theme [U1] */\n"
               "}\n")
        return web.Response(text=css, content_type="text/css", headers={"Cache-Control": "no-store"})

    async def ws_handler(request):
        ws = web.WebSocketResponse(heartbeat=10.0, max_msg_size=1 << 16)
        await ws.prepare(request)
        gw.sockets.add(ws)
        gw.views[ws] = set(VIEWS)
        gw.state_dirty = True
        gw.sent_scope = gw.sent_spec = None
        try:
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    try:
                        m = json.loads(msg.data)
                    except ValueError:
                        continue
                    if isinstance(m, dict):
                        m["_socket"] = ws
                        try:
                            await gw.handle(m)
                        except (TypeError, ValueError):
                            pass
        finally:
            gw.sockets.discard(ws)
            gw.views.pop(ws, None)
        return ws

    @web.middleware
    async def no_cache(request, handler):
        resp = await handler(request)
        if request.path.startswith("/static/"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    app = web.Application(middlewares=[no_cache])
    app.router.add_get("/", index)
    app.router.add_get("/theme.css", theme)
    app.router.add_get("/favicon.ico", lambda request: web.Response(status=204))  # no icon; spares a 404
    app.router.add_get("/ws", ws_handler)
    app.router.add_static("/static/", WEB)

    async def start(app):
        app["pump"] = asyncio.create_task(gw.pump())

    async def stop(app):
        app["pump"].cancel()
        try:
            await app["pump"]
        except asyncio.CancelledError:
            pass
        await gw.shutdown()

    app.on_startup.append(start)
    app.on_cleanup.append(stop)
    return app


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--fps", type=float, default=30.0, help="trace updates per second")
    a = ap.parse_args()
    gw = Gateway(a.fps)
    print(f"accent {gw.accent['AccentDark1']} ({gw.accent['source']}); open http://{a.host}:{a.port}/")
    web.run_app(make_app(gw), host=a.host, port=a.port, print=None)


if __name__ == "__main__":
    main()
