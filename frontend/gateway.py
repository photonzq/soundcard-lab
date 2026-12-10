"""Gateway between the engine's shared memory and the page (notes/framework/interfaces.md, Section 8).

It finds the engine, sets the engine's live oscilloscope and spectrum with commands and forwards their results
(Sections 10 and 11), computes the spectrogram rows and the measurements (Section 15), serves the page, and passes
the page's tone and signal-source settings to the engine. With an engine that publishes no results mapping it computes
the scope and the spectrum itself, with the reference code of scm_client.processing. Run it after the engine:

    python frontend/gateway.py [--host 127.0.0.1] [--port 8765]

and open http://127.0.0.1:8765/ in a browser; the lock-in has its own page, http://127.0.0.1:8765/lockin."""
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
from scm_client import delta as delta_est
from scm_client import genfilter as GF
from scm_client import input_filter as IF
from scm_client import lockin as LK
from scm_client.impedanceweb import ImpedanceService
from scm_client.calibrationweb import CalibrationService
from scm_client import meters as MT
from scm_client import measure
from scm_client import levelsweep as LS
from scm_client.accent import read_accent
from scm_client.engine import DeviceList, Engine, EngineGone, StreamMapping
from scm_client.fra import ImpulseResponse
from scm_client.monitor import OutputMonitor
from scm_client.processing import (AVERAGE_MODES, CROSS_KINDS, LENGTHS, LOBE_HALF_WIDTH, WINDOWS, Scope, Spectrogram,
                                   Spectrum, hop_from_overlap, segments_for_seconds, snap_to_fft_bin, window_enbw_bins)
from scm_client.reader import StreamReader, copy_range
from scm_client.filesweb import FilesService
from scm_client.recordings import Recordings
from scm_client.results import ResultsMapping

WEB = pathlib.Path(__file__).resolve().parent / "web"
HEADER = struct.Struct("<IIIIdd")  # kind, channels, points, flags, x0, dx (interfaces.md, Section 8)
SGRAM = struct.Struct("<IIdd")  # spectrogram extension: rows, channel, row interval, time of the first row
KIND_SCOPE, KIND_SPECTRUM, KIND_SPECTROGRAM, KIND_LOCKIN = 1, 2, 3, 4
KIND_OUT_SCOPE, KIND_OUT_SPECTRUM = 5, 6  # the generator page's preview (kind 4 is the lock-in's)
KIND_PERSIST = 7  # the scope's persistence picture (interfaces.md, Section 24.4)
PERSIST_HEAD = struct.Struct("<IIIIdd")  # after HEADER: width, height, generation, flags, traces counted, page's number
PERSIST_RATE_HZ = 10.0  # pictures per second of capture, at most
VIEWS = ("scope", "spectrum", "spectrogram", "out_scope", "out_spectrum", "lockin", "fra", "meters", "impedance", "filter", "calibration", "persist")
DEFAULT_VIEWS = ("scope", "spectrum", "spectrogram")  # what a page gets until it says otherwise
OUT_VIEWS = ("out_scope", "out_spectrum")
FRA_INFO = struct.Struct("<QddddIIiI")  # metadata in the results header at byte 152
FRA_STATES = ("idle", "aligning", "measuring", "complete", "cancelled", "failed", "analyzing")
FLAG_MINMAX = 1
FLAG_CROSS = 2  # spectrum: the last row is the cross-spectrum of the pair
SCOPE_KEYS = ("span", "mode", "level", "channel", "slope", "position", "holdoff")  # the Python reference's settings
SCOPE_POINTS = 8192  # the engine's scope slot holds this many values per channel
AUTO_TIMEOUT_S = 0.25
SPECTRUM_PUBLISH_S = 1.0 / 30.0  # the shortest time between two spectra the engine publishes
SOURCE_SLOTS = 8
# The inputs' rows of the Generator page (interfaces.md, Section 25.5): the last source slots are kept for the
# pass-through of inputs 1 and 2, one each, and neither Add nor the offset measurement takes them.
INPUT_ROWS = 2
INPUT_SLOT0 = SOURCE_SLOTS - INPUT_ROWS  # source 6 (0-based) plays input 1, source 7 input 2
# The offset's measurement (framework_plan.md, Table 44: the cases chosen for the first version)
DELTA_WINDOWS_S = (0.25, 1.0)  # search round the coarse offset, widened when the peak lies at the edge
DELTA_GUARD_S = 0.002  # lags within this of the peak belong to it: through the room the same sound arrives again
# 0.5 to 1 ms later (a loudspeaker's ringing, a reflection a few tens of centimetres longer), which a narrower guard
# would count as a competing peak; a cable gives one clean peak either way
# The peak over the next peak, at least. Lowered from 3 to 2 by the user's decision for a noisy room: through the room
# correct measurements (each 5 to 9 ms beyond the time stamps, repeatable within 0.1 frame in one session) had ratios
# 2.07, 2.15, 2.21 and 3.62, and the one wrong measurement (668 ms before the time stamps) 1.01. A loopback cable gives
# ratios far above either.
DELTA_ACCEPT_RATIO = 2.0
DELTA_SEED = 4321
RMS_KINDS = ("white", "pink", "periodic")  # their level is an rms value; the others' a peak value
SEND_QUEUE = 64  # messages waiting for one page, about two seconds of its traces; beyond that it misses messages
SEND_TIMEOUT_S = 5.0  # a page that takes longer than this to take one message is closed


def _log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] [gateway] {msg}", flush=True)


class PageSender:
    """The messages waiting for one page and the task that writes them to its WebSocket.

    A send waits while the page's connection does not take data (the TCP window is full), so a page that stops
    reading, such as a frozen tab, would hold up whoever sends to it. Here the gateway only puts messages in the
    page's queue and never waits; this page's own task waits. A full queue drops the newest message for this page
    only (the next state message, at most a second later, carries every setting again; the next trace replaces the
    missed one; spectrogram rows that are dropped leave a gap in that page's history). A page that takes longer than
    SEND_TIMEOUT_S to take one message is dropped from the gateway and its connection is closed, or aborted if the
    close is not taken within a second."""

    def __init__(self, ws, on_close, transport=None):
        self.ws = ws
        self.queue = asyncio.Queue(maxsize=SEND_QUEUE)
        self.dropped = 0
        self.on_close = on_close  # called with the socket when it is given up
        self.transport = transport
        self.task = asyncio.ensure_future(self._write())

    def put(self, data):
        try:
            self.queue.put_nowait(data)
        except asyncio.QueueFull:
            self.dropped += 1

    async def _write(self):
        ws = self.ws
        try:
            while True:
                data = await self.queue.get()
                send = ws.send_bytes(data) if isinstance(data, bytes) else ws.send_str(data)
                await asyncio.wait_for(send, SEND_TIMEOUT_S)
        except (TimeoutError, ConnectionError, RuntimeError):
            self.on_close(ws)
            try:
                await asyncio.wait_for(ws.close(), 1.0)
            except (TimeoutError, ConnectionError, RuntimeError):
                if self.transport is not None:
                    self.transport.abort()

    def stop(self):
        self.task.cancel()


def _text(b):
    return bytes(b).split(b"\0", 1)[0].decode("utf-8", errors="replace")


def _stream_info(slot, s):
    return {
        "slot": slot, "direction": "input" if int(s["direction"]) == 0 else "output",
        "device": _text(s["device_name"]), "device_id": _text(s["device_id"]), "state": L.STREAM_STATES.get(int(s["stream_state"]), "?"),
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
        # Windows' volume settings of the endpoint (interfaces.md Section 22.1).
        "volume": {"known": bool(s["volume_known"]), "mute": bool(s["volume_mute"]),
                   "db": float(s["volume_db"]) if s["volume_known"] else None,
                   "scalar": float(s["volume_scalar"]) if s["volume_known"] else None,
                   "hardware": bool(s["volume_hardware"]), "changes": int(s["volume_changes"])},
    }


def _num(v, default):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return default
    return v if math.isfinite(v) else default


def _source_defaults():
    return {"kind": "wave", "sub": 0, "freq": 1000.0, "freq2": 10000.0, "level_db": -20.0, "value": 0.0,
            "duty": 0.5, "phase_deg": 0.0, "seed": 1, "period": 65536, "order": 16, "length": 1.0, "fade_ms": 10.0,
            "repeat": 0.0, "ramp_ms": 10.0, "tones": [[1000.0, -20.0]], "channels": 0, "on": False,
            # the pass-through (kind "pass": sub is the ring, 0 filtered, 1 raw) and the control outputs (kind
            # "control": sub is the quantity, 0 X, 1 Y, 2 R, 3 phase, 4 the controller's value); Section 23
            "gain_db": 0.0, "input": 0, "demod": 0, "scale": 1.0, "offset": 0.0,
            "burst_period": 0.0, "burst_on": 0.0, "applied_db": None, "info": None, "message": ""}


def _pass_defaults():
    """The pass-through's settings as the engine starts with them (interfaces.md, Section 23.2), and its status."""
    return {"margin_ms": 2.0, "latency_ms": 0.0, "gain_limit_db": 0.0, "message": "", "state": "off", "L": None,
            "D": None, "latency_now_ms": None, "missing": 0, "least": None, "headroom_ms": None,
            "headroom_min_ms": None, "drift": None, "delta_measured": False, "acoustic": False}


def _thd_follows(measured, corrected):
    """Row 6 of an FRA result (THD, dB) after rows 7 to 9 (HD2 to HD4, dBc) were corrected for a filter or an
    equaliser: in the sum of the harmonics' power ratios, 10^(THD/10) = sum over k of 10^(HD_k/10), the corrected 2nd
    to 4th replace the measured ones; the 5th harmonic, which the result does not keep apart, stays as measured."""
    out = np.array(corrected, dtype=float)
    if out.shape[0] <= 9:
        return out
    thd = np.asarray(measured[6], dtype=float)
    p = np.power(10.0, thd / 10.0)
    changed = np.zeros(thd.shape, dtype=bool)
    for r in (7, 8, 9):
        a, b = np.asarray(measured[r], dtype=float), out[r]
        ok = np.isfinite(a) & np.isfinite(b)
        p = np.where(ok, p - np.power(10.0, a / 10.0) + np.power(10.0, b / 10.0), p)
        changed |= ok & (a != b)
    p = np.maximum(p, 1e-20)  # float32 rounding of the rows can leave a tiny negative rest
    out[6] = np.where(np.isfinite(thd) & changed, 10.0 * np.log10(p), out[6])
    return out


def _renormalize(rows, h1k):
    """An FRA result's H1 and H2 rows divided by a correction's value at 1 kHz, so that a result normalized there keeps
    0 dB and 0 degrees at 1 kHz after the correction."""
    out = np.array(rows, dtype=float)
    db, deg = 20.0 * math.log10(max(abs(h1k), 1e-300)), math.degrees(np.angle(h1k))
    for g_row, p_row in ((1, 2), (3, 4)):
        if p_row < out.shape[0]:
            out[g_row] = out[g_row] - db
            out[p_row] = (out[p_row] - deg + 180.0) % 360.0 - 180.0
    return out


def _gate_divide(result, ratio):
    """A gated response of the swept measurement's impulse divided by H(f) (the filtered input's filter): the gain row
    by |H| in dB, the wrapped and the unwrapped phase by its angle."""
    f = np.asarray(result["rows"][0], dtype=float)
    h = ratio(f)
    db = 20.0 * np.log10(np.maximum(np.abs(h), 1e-300))
    deg = np.degrees(np.angle(h))

    def shift(row, wrap):
        return [None if v is None else float((v - d + 180.0) % 360.0 - 180.0) if wrap else float(v - d)
                for v, d in zip(row, deg)]
    rows = [result["rows"][0], (np.asarray(result["rows"][1], dtype=float) - db).tolist(), shift(result["rows"][2], True)]
    return {**result, "rows": rows, "unwrapped_phase_deg": shift(result["unwrapped_phase_deg"], False),
            "filter_corrected": True}


class Gateway:
    def __init__(self, fps):
        self.period = 1.0 / fps
        self.engine = None
        self.stream = None  # input StreamMapping
        self.stream_key = None
        self.reader = self.scope = self.spectrum = self.spectrogram = None
        self.results = None  # the engine's results mapping, when it has one
        self.results_name = ""
        self.res_scope_n = self.res_spec_n = 0  # numbers of the results last read
        self.res_persist_n = 0
        # The scope's persistence as the main page set it (Section 24.4): the picture's size and each channel's level
        # range (FS) follow the page's plot; tag numbers the settings, so that a picture of older settings is not sent.
        self.persist_cfg = {"on": False, "count": "record", "length_by": "records", "length": 32.0, "width": 0,
                            "height": 0, "ranges": [], "message": "", "records": 0, "skipped": 0, "dropped": 0,
                            "seq": 0}  # seq: the page's number for these settings, sent back with each picture
        self.persist_tag = 0
        self.devices = None  # the engine's device list mapping (Section 17.6)
        self.devices_name = ""
        self.device_view = {"inputs": [], "outputs": [], "refreshes": 0}
        self.output_message = ""  # the engine's reply to the last request about the output
        self.scope_res = self.spec_res = None
        self.cached = {}  # view -> the latest binary message, sent to a page when it connects
        self.sockets = set()
        self.views = {}  # socket -> the views it shows
        self.senders = {}  # socket -> its PageSender
        self.running = True
        self.scope_cfg = {"span": 0.01, "mode": "auto", "level": 0.0, "channel": 0, "slope": "rising",
                          "position": 0.1, "holdoff": 0.0, "type": "edge", "hysteresis": 0.0, "low": -0.5,
                          "high": 0.5, "window_when": "exit", "pulse_negative": False, "pulse_condition": "shorter",
                          "width_min": 0.001, "width_max": 0.002, "gen_tone": 0, "gen_phase_deg": 0.0, "delta": 0.0,
                          "pixels": 1200}
        self.scope_state = "running"  # running, armed (single: waiting), stopped
        self.sgram_cfg = {"nfft": 2048, "window": "hann", "overlap": 0.75, "channel": 0}
        self.spec_cfg = {"nfft": 8192, "window": "flattop", "overlap": 0.5, "average": "none",
                         "length_by": "unbounded", "count": 100, "seconds": 1.0, "cross": "off", "pair": [0, 1],
                         "hold": False, "triggered": False}
        self._trig_spec_seq = 0
        self._trig_spec_start = None
        self.meas_cfg = {"f_lo": 20.0, "f_hi": 20000.0, "harmonics": 9}
        self.tone = {"on": False, "freq_hz": 1000.0, "requested_freq_hz": 1000.0, "lock_fft_bin": False,
                     "fft_bin": None, "dbfs": -20.0, "channels": 0, "applied_dbfs": None, "message": "",
                     "phase_deg": 0.0}  # the phase at output frame 0 (interfaces.md, Section 8.6)
        # Tones 2 to 4 (the engine's tone numbers 1 to 3): rows of the generator page that the lock-in can reference
        # and act on (interfaces.md, Section 8.5).
        self.tones = [{"on": False, "freq_hz": 1000.0 * (k + 2), "dbfs": -20.0, "channels": 0, "applied_dbfs": None,
                       "message": "", "phase_deg": 0.0} for k in range(3)]
        self.fra_outputs = 1  # the outputs the FRA's excitation plays on (bit c: output c + 1), shared by the pages
        self.input_message = ""  # the engine's reply to the last request about the input's processing
        self.sysfx_by_us = False  # this gateway asked the engine to switch the enhancements off
        self.sources = [_source_defaults() for _ in range(SOURCE_SLOTS)]
        for c in range(INPUT_ROWS):  # an input's row starts as its input, filtered, at 0 dB, on the output of its number
            self.sources[INPUT_SLOT0 + c].update(kind="pass", sub=0, input=c, gain_db=0.0, channels=1 << c)
        self.source_playing = 0
        self.passthrough = _pass_defaults()  # the pass-through's settings and status (Section 23)
        # the recorder processes (scm_client.recordings, interfaces.md Section 15.5), with the streams' formats for the
        # Record panel's size estimate
        self.recordings = Recordings(streams=self._stream_formats)
        self.files = FilesService(self)  # the Files page: snapshots, downloads (scm_client.filesweb, Section 8.2)
        self.impedance = ImpedanceService(self)  # the impedance page (scm_client.impedanceweb; interfaces.md, Section 13.1)
        self.calibration = CalibrationService(self)  # the calibration (scm_client.calibrationweb; interfaces.md, Section 22)
        # The generator page's preview of the output (scm_client.monitor): open only while a page shows it.
        self.prev_cfg = {"span": 0.005, "trigger": "auto", "channel": 0, "level": 0.0, "nfft": 8192,
                         "window": "blackmanharris7", "average": 0, "pixels": 1000}
        self.outmon = None
        self.outmon_key = None
        self.status, self.level = "looking for the engine", "error"
        self.state = None
        self.events = deque(maxlen=30)
        self.event_next = None
        self.accent = read_accent()
        self.sent_scope = None
        self.sent_spec = None
        self.state_dirty = True
        self.tasks = set()
        self.request_message = ""  # the last page request the gateway could not understand, with its time
        self.counters_message = ""  # the last reset of the streams' counters (command 66), as the pages show it
        self.lockin = LK.Lockin()
        self.lockin_cfg = {"demods": [{"on": False, "input": "single", "a": 0, "b": 1, "ref": "oscillator",
                                     "ref_index": 0, "freq_hz": 1000.0, "harmonic": 1, "phase_deg": 0.0,
                                     "poles": 4, "tau": 0.1, "periods": 0, "ratio_to": -1, "window": 1.0,
                                     "enbw": 0.0, "settle_s": 0.0}
                                    for _ in range(LK.MAX_DEMODS)],
                           "plls": [{"on": False, "channel": 0, "f_start": 1000.0, "bandwidth": 10.0,
                                   "lock_limit": 0.05, "min_amplitude": 1e-4} for _ in range(LK.MAX_PLLS)],
                           "rate": 100.0, "message": "",
                           # the bank's means before each output, 1 or 2, used at the next set (Section 16.7), and
                           # the value the engine has, so that a change sets the other demodulators again
                           "means": 2, "means_applied": 2,
                           # the last reply per panel, so that each panel shows only its own (usability review 2.2)
                           "messages": {"demod": "", "pll": "", "fast": "", "ctl": "", "stats": ""},
                           # one statistics window for all demodulators (s): the page's strip-chart span
                           "stats_window": 30.0,
                           # feedback (Section 16.6): the fast demodulators and the controller
                           "fast": [{"on": False, "input": 0, "ref": "generator", "tone": 0, "freq_hz": 1000.0,
                                     "harmonic": 1, "phase_deg": 0.0, "poles": 1, "tau": 0.005}
                                    for _ in range(LK.MAX_FAST)],
                           "ctl": {"on": False, "demod": 0, "quantity": "r", "actuator": "amplitude", "tone": 0,
                                   "setpoint": 0.01, "kp": 0.0, "ki": 1.0, "out_min": 0.0, "out_max": 0.5,
                                   "slew": 0.0}}
        self.t_lockin = 0.0
        self.delta = {"frames": 0.0, "source": "none", "in_key": None, "out_key": None, "set_at": None,
                      "quality": None, "ratio": None, "coarse": None, "message": "", "measuring": False,
                      "queue_ms": None, "outside_ms": None, "loop_ms": None, "crossover_hz": None}
        self.delta_cfg = {"level_db": -20.0, "seconds": 0.5, "outputs": 0, "input": 0}
        self.meters_seen = 0  # result number of the meters last sent (Section 19)
        self.meters_interval = 0.1
        self.meters_message = ""  # the engine's reply to the last refused interval or to a reset, for the Meters page
        # The input filter (framework_plan.md, Section 27; interfaces.md, Section 20): per input channel the settings
        # applied and their design (at filt_fs), the last reply, and the engine's filter slot as read last.
        self.filt_applied = {}
        self.filt_design = {}
        self.filt_fs = 0.0
        self.filt_message = ""
        self.filt_views = {}  # per page (None: every page), the preview request waiting while one is computed
        self.filt_applied_plots = (None, None)  # (key, plots) of the applied design last analysed
        self.filt_load = 0
        self.filt_seen = 0
        self.filt_slot = {}
        self.filt_name = ""
        self.fra_filtered = False  # the last FRA run was asked to measure on the filtered input
        # The filter on each generator source (framework_plan.md, Section 31; interfaces.md, Section 25): per filter
        # slot name ("tone0", "source3", "fra") the blocks applied, their design, the output (mapping, generation,
        # rate) it was loaded for ("key"; None: not in the engine) and the output whose load was refused ("tried"),
        # since a new output stream or rate removes every filter in the engine; the last reply per slot; the output
        # seen last; the slots' bits of code 43; previews waiting per page.
        self.gf = {}
        self.gf_messages = {}
        self.gf_key = None
        self.gf_rate = 0.0  # the output's rate as last seen, for previews while there is no output stream
        self.gf_load = 0
        self.gf_lock = None  # made in the running loop: the loads of all slots go one after the other
        self.gf_reloading = False
        self.gf_bits = None
        self.gf_views = {}
        # The rows of the Generator page's diagram (interfaces.md, Section 25.5): the slots the user added, in order.
        # The tone generator and the FRA excitation are always shown; so is every slot that plays or has a filter.
        self.gen_added = []
        self.fra_polling = False
        self.fra_phase = "idle"  # the last FRA status read (FRA_STATES), for the pages' headers (Section 8.3)
        self.fra_result_number = 0
        self.fra_result = None
        self.impulse_number = 0
        self.impulse = None
        self.fra_gated = None  # the newest gated response a page asked for (snapshots, Files page)
        self.level_task = None  # the running sweep of distortion against level (interfaces.md, Section 21)
        self.level_cancel = None  # why the sweep is to stop: "cancel" (the page), "stop" (Stop output), "engine"
        self.level_run = 0
        self.level_status = None  # the newest fra_level_status message, for a page that opens later
        self.level_result = None  # the newest fra_level_result message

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
        self._close_results()
        self._close_devices()
        self._close_monitor()
        if self.engine is not None:
            try:
                self.engine.close()
            except Exception:
                pass
        self.engine = None
        self.state = None
        self.tone.update(on=False, applied_dbfs=None, message="")
        for t in self.tones:
            t.update(on=False, applied_dbfs=None, message="")
        for s in self.sources:
            s.update(on=False, applied_db=None, message="")
        self.source_playing = 0
        # the generator filters are kept here and loaded again into the next engine (interfaces.md, Section 25.4)
        self.gf_key = None
        self.gf_bits = None
        for e in self.gf.values():
            e.update(key=None, tried=None)
        self._set_status(why, "error")

    def _close_stream(self):
        if self.stream is not None:
            self.reader = None
            self.stream.close()
        self.stream = self.stream_key = self.scope = self.spectrum = self.spectrogram = None

    def _close_devices(self):
        if self.devices is not None:
            self.devices.close()
        self.devices = None
        self.devices_name = ""
        self.device_view = {"inputs": [], "outputs": [], "refreshes": 0}

    def _read_devices(self):
        """Follow the device list mapping named in the state record and keep the newest list."""
        name = _text(self.state["devices_mapping"]) if self.state is not None else ""
        if name != self.devices_name:
            self._close_devices()
            if name:
                try:
                    self.devices = DeviceList(name)
                    self.devices_name = name
                except (FileNotFoundError, ValueError):
                    self.devices = None  # tried again at the next check
        if self.devices is not None:
            r = self.devices.read()
            if r is not None:
                view = {"refreshes": r[0], "inputs": [d for d in r[1] if d["direction"] == "input"],
                        "outputs": [d for d in r[1] if d["direction"] == "output"]}
                if view != self.device_view:
                    self.device_view = view
                    self.state_dirty = True

    def _close_results(self):
        self.lockin.close()
        if self.results is not None:
            self.results.close()
        self.results = None
        self.results_name = ""
        self.res_scope_n = self.res_spec_n = 0
        self.res_persist_n = 0
        self.scope_res = self.spec_res = None
        self.fra_result_number = 0
        self.fra_result = None
        self.impulse_number = 0
        self.impulse = None
        self.fra_gated = None  # the newest gated response a page asked for (snapshots, Files page)
        self.cached.pop("fra", None)
        if self.level_task is not None and self.level_cancel is None:
            self.level_cancel = "engine"

    def _close_monitor(self):
        if self.outmon is not None:
            self.outmon.reader = None
            self.outmon.stream.close()
        self.outmon = self.outmon_key = None

    def _check_output(self):
        """Open the output monitor while a page shows the preview and the engine has an output stream; close it
        otherwise, so that the gateway reads the output ring only for a page that asks for it."""
        o, s = self._output_slot() if self.state is not None else (None, None)
        if o is None or not any(self._wanted(v) for v in OUT_VIEWS):
            if self.outmon is not None:
                self._close_monitor()
                self.state_dirty = True
            return
        key = (_text(s["stream_mapping"]), int(s["generation"]))
        if key != self.outmon_key:
            self._close_monitor()
            try:
                self.outmon = OutputMonitor(StreamMapping(key[0]))
            except (FileNotFoundError, ValueError):
                return  # the stream is being opened: tried again at the next check
            self.outmon_key = key
            self.outmon.configure(self.prev_cfg)
            self.state_dirty = True

    def _set_status(self, text, level):
        if (text, level) != (self.status, self.level):
            self.status, self.level = text, level
            self.state_dirty = True
            _log(f"status ({level}): {text}")

    def _input_slot(self):
        for i in range(int(self.state["stream_count"]) if self.state is not None else 0):
            s = self.state["streams"][i]
            if int(s["in_use"]) and int(s["direction"]) == 0:
                return i, s
        return None, None

    def _stream_formats(self):
        """Rate and channels of the engine's first input and output stream, for the Record panel's size estimate."""
        out = {}
        for name, slot in (("input", self._input_slot), ("output", self._output_slot)):
            i, s = slot()
            if i is not None:
                out[name] = {"rate": int(s["sample_rate"]), "channels": int(s["channels"])}
        if "input" in out and self.filt_name:  # the filtered input (Section 20.2), the input's rate and channels
            out["filtered"] = dict(out["input"])
        return out

    def _output_slot(self):
        for i in range(int(self.state["stream_count"]) if self.state is not None else 0):
            s = self.state["streams"][i]
            if int(s["in_use"]) and int(s["direction"]) == 1:
                return i, s
        return None, None

    def _spawn(self, coro):
        task = asyncio.ensure_future(coro)
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)

    def _check_stream(self):
        st = self.engine.state()
        if st is None:
            return
        self.state = st
        self._read_devices()
        slot, s = self._input_slot()
        if slot is None:
            self._close_stream()
            self._close_results()
            self._set_status("the engine has no input stream", "warning")
            return
        key = (_text(s["stream_mapping"]), int(s["generation"]))
        if key != self.stream_key:
            self._close_stream()
            # The filtered stream (interfaces.md, Section 20.2), when the engine has one: the spectrogram and the
            # waveform measurements then read what the scope and the spectrum show.
            try:
                self.stream = StreamMapping(key[0].replace("-str-", "-flt-", 1))
            except (OSError, ValueError):
                self.stream = StreamMapping(key[0])
            self.stream_key = key
            self.reader = StreamReader(self.stream, self.stream.rate)
            self.scope = Scope(self.stream.rate, self.stream.channels)
            self.scope.configure(**{k: self.scope_cfg[k] for k in SCOPE_KEYS})
            self.spectrum = Spectrum(self.stream.rate, self.stream.channels)
            self._configure_spectrum()
            self._resolve_tone_freq()
            self.spectrogram = Spectrogram(self.stream.rate, self.stream.channels)
            self._configure_spectrogram()
            self.sent_scope = self.sent_spec = None
            self.state_dirty = True
            _log(f"input stream attached: {_text(s['device_name'])} ({self.stream.rate} Hz, {self.stream.channels} ch)"
                 f"{', filtered stream' if '-flt-' in self.stream.name else ''}")
            if ((self.filt_applied and abs(self.stream.rate - self.filt_fs) > 0.5) or
                    self.calibration.needs_reload()):
                self._spawn(self._filter_reapply())  # designed for another rate: the engine has switched it off
        rname = _text(st["results_mapping"])
        if rname != self.results_name:
            self._close_results()
            if rname:
                try:
                    self.results = ResultsMapping(rname)
                    self.meters_seen = 0  # a new mapping counts its results from 0
                    self.results_name = rname
                    self._spawn(self._engine_setup())
                    _log(f"results mapping attached: {rname}")
                except (FileNotFoundError, ValueError):
                    self.results = None  # not complete yet: tried again at the next check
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
        live = self.results is not None
        for _ in range(4):  # catch up if more than a second is waiting
            r = self.reader.poll()
            if len(r.data):
                if not live:  # the engine computes the scope and the spectrum when it can
                    self.scope.feed(r.first_index, r.data, r.pieces)
                    if not self.spec_cfg["triggered"]:
                        self.spectrum.feed(r.first_index, r.data, r.pieces)
                    else:
                        if self.scope.last_first_index is not None and self.scope.last_seq != self._trig_spec_seq:
                            self._trig_spec_seq = self.scope.last_seq
                            if self._trig_spec_start is None:
                                self._trig_spec_start = self.scope.last_first_index
                        if self._trig_spec_start is not None:
                            h = self.scope.history
                            first_avail = h.end_index - h.n
                            if self._trig_spec_start < first_avail:
                                self._trig_spec_start = None
                            elif h.end_index >= self._trig_spec_start + self.spectrum.nfft:
                                off = self._trig_spec_start - first_avail
                                self.spectrum.feed_triggered(h.buf[len(h.buf) - h.n + off:len(h.buf) - h.n + off + self.spectrum.nfft])
                                self._trig_spec_start = None
                self.spectrogram.feed(r.first_index, r.data, r.pieces)
            if len(r.data) < self.reader.max_frames:
                break

    def _read_events(self):
        evs, count = self.engine.events(self.event_next)
        self.event_next = count
        if evs:
            self.events.extend(evs)
            self.state_dirty = True

    # ---- commands to the engine -----------------------------------------------------------------------------------

    async def _cmd(self, code, target=0, args=(), iargs=(), text=""):
        eng = self.engine
        if eng is None:
            return {"status": -1, "result_code": -1, "results": [0.0] * 4, "reply": "no engine"}
        try:
            return await asyncio.get_running_loop().run_in_executor(
                None, lambda: eng.command(code, target=target, args=args, iargs=iargs, text=text))
        except Exception as e:  # the engine went away during the command
            return {"status": -1, "result_code": -1, "results": [0.0] * 4, "reply": f"command failed: {e}"}

    @staticmethod
    def _ok(r):
        return r["status"] == L.CS_DONE and r["result_code"] == 0

    async def _engine_setup(self):
        """Send every setting to an engine just found."""
        await self._cmd(L.CMD_DELTA_SET, args=(self.scope_cfg["delta"],))
        if self.scope_state == "stopped":
            await self._cmd(L.CMD_SCOPE_OFF)
        else:
            await self._scope_set()  # with the persistence, when it is on
        if self.scope_state == "stopped" or not self.persist_cfg["on"]:
            await self._persist_set()  # off as well: an engine may keep it on from an earlier gateway
        await self._spectrum_set()
        if self.results is not None and "meters" in self.results.slots:
            await self._cmd(MT.CMD_METERS_SET, args=(self.meters_interval,))  # the interval a page set (Section 19)
        if self.filt_applied or self.calibration.compensation_on():
            await self._filter_reapply()  # the input filter a page applied (Section 20), the equalisers (Section 22)
        if any(self.passthrough[k] != _pass_defaults()[k] for k in ("margin_ms", "latency_ms", "gain_limit_db")):
            # the pass-through's settings, which a page changed from the engine's defaults
            await self._pass_send()

    def _scope_args(self, mode):
        c = self.scope_cfg
        typ = c["type"]
        sub = 0
        if typ == "window":
            sub = 1 if c["window_when"] == "enter" else 0
        elif typ == "pulse":
            sub = L.PULSE_CONDITIONS[c["pulse_condition"]]
        neg = 1 if typ == "pulse" and c["pulse_negative"] else 0
        code = L.TRIGGER_TYPES[typ] + 256 * L.TRIGGER_SLOPES[c["slope"]] + 65536 * L.TRIGGER_MODES[mode] + \
            (sub << 24) + (neg << 32)
        a6, a7 = (c["low"], c["high"]) if typ == "window" else (c["width_min"], c["width_max"])
        args = (c["span"], c["position"], c["level"], c["hysteresis"], c["holdoff"], AUTO_TIMEOUT_S, a6, a7)
        phase16 = int(round((c["gen_phase_deg"] % 360.0) / 360.0 * 65536.0)) % 65536
        iargs = (code, int(c["channel"]), min(SCOPE_POINTS, max(2, 2 * int(c["pixels"]))),
                 int(c["gen_tone"]) + 256 * phase16)
        return args, iargs

    async def _scope_set(self):
        # Single: the engine's single mode takes one triggered trace. Free-running has no trigger, so Single there
        # runs the free mode and stops after the first trace (in _send_engine_traces), as an oscilloscope does.
        if self.scope_state == "armed":
            mode = "free" if self.scope_cfg["mode"] == "free" else "single"
        else:
            mode = self.scope_cfg["mode"]
        args, iargs = self._scope_args(mode)
        r = await self._cmd(L.CMD_SCOPE_SET, args=args, iargs=iargs)
        self._forget("scope")
        self.scope_cfg["message"] = self._said(r)
        self.state_dirty = True
        if self.persist_cfg["on"]:
            await self._persist_set()  # new scope settings start the picture again (Section 24.4)

    async def _persist_set(self):
        """Send the persistence settings to the engine (code 39), which clears the picture: one command per distinct
        level range among the channels, the last one carrying the new tag, so that only a picture of the complete
        settings goes to the pages."""
        c = self.persist_cfg
        if self.results is None or "persist" not in self.results.slots:
            c["message"] = "persistence needs the engine" if c["on"] else ""
            self.state_dirty = True
            return
        self.persist_tag += 1
        tag = float(self.persist_tag)
        on = c["on"] and c["width"] >= L.PERSIST_MIN_SIZE and c["height"] >= L.PERSIST_MIN_SIZE and c["ranges"]
        if not on:
            r = await self._cmd(L.CMD_PERSIST_SET, args=(0.0, PERSIST_RATE_HZ, 0.0, 0.0, tag), iargs=(0, 0, 0, 0))
            c["message"] = self._said(r) if c["on"] else ""
            self.state_dirty = True
            return
        flags = L.PERSIST_ON | (L.PERSIST_PER_SAMPLE if c["count"] == "sample" else 0) | \
            (L.PERSIST_SECONDS if c["length_by"] == "seconds" else 0)
        length = 0.0 if c["length_by"] == "infinite" else float(c["length"])
        groups = {}
        for ch, (lo, hi) in enumerate(c["ranges"][:L.PERSIST_MAX_CHANNELS]):
            groups[(lo, hi)] = groups.get((lo, hi), 0) | (1 << ch)
        items = list(groups.items())
        r = None
        for i, ((lo, hi), mask) in enumerate(items):
            last = i == len(items) - 1
            r = await self._cmd(L.CMD_PERSIST_SET, args=(length, PERSIST_RATE_HZ, lo, hi, tag if last else 0.0),
                                iargs=(int(c["width"]), int(c["height"]), flags, mask))
            if not self._ok(r):
                break
        c["message"] = self._said(r)
        c["records"] = c["skipped"] = c["dropped"] = 0
        self.state_dirty = True

    async def _persist_message(self, m):
        """The main page's persistence settings: on or off, what a pixel counts, how long a trace stays, the picture's
        size (its plot's, in CSS pixels) and each channel's level range in full scale."""
        c = self.persist_cfg
        if "on" in m:
            c["on"] = bool(m["on"])
        if m.get("count") in ("record", "sample"):
            c["count"] = m["count"]
        if m.get("length_by") in ("records", "seconds", "infinite"):
            c["length_by"] = m["length_by"]
        if "length" in m:
            c["length"] = min(max(_num(m["length"], c["length"]), 0.01), 1e6)
        if "width" in m:
            w = int(min(max(_num(m["width"], 0), L.PERSIST_MIN_SIZE), L.PERSIST_MAX_WIDTH))
            c["width"] = w - w % 4
        if "height" in m:
            c["height"] = int(min(max(_num(m["height"], 0), L.PERSIST_MIN_SIZE), L.PERSIST_MAX_HEIGHT))
        if "seq" in m:
            c["seq"] = _num(m["seq"], 0)
        if isinstance(m.get("ranges"), list):
            ranges = []
            for pair in m["ranges"][:L.PERSIST_MAX_CHANNELS]:
                try:
                    lo, hi = float(pair[0]), float(pair[1])
                except (TypeError, ValueError, IndexError):
                    continue
                if math.isfinite(lo) and math.isfinite(hi) and lo < hi:
                    ranges.append((lo, hi))
            c["ranges"] = ranges
        await self._persist_set()

    async def _send_persist(self):
        """The engine's newest persistence picture of the settings in force, to the pages that show the scope."""
        if not self.persist_cfg["on"] or "persist" not in self.results.slots:
            return
        r = self.results.read("persist", self.res_persist_n)
        if r is None:
            return
        self.res_persist_n = r.number
        info = np.frombuffer(r.raw, dtype=L.PERSIST_INFO, count=1, offset=L.PERSIST_INFO_OFFSET)[0]
        if int(round(float(info["tag"]))) != self.persist_tag:
            return  # a picture of settings since replaced
        c = self.persist_cfg
        c["records"], c["skipped"], c["dropped"] = int(info["records"]), int(info["skipped"]), int(info["dropped"])
        w, h = int(info["width"]), int(info["height"])
        await self._send_frame("persist", HEADER.pack(KIND_PERSIST, r.channels, w * h, r.flag_set, r.x0, r.dx) +
                               PERSIST_HEAD.pack(w, h, int(info["generation"]), int(info["flags"]),
                                                 float(info["records"]), float(c["seq"])) +
                               np.ascontiguousarray(r.values, dtype=np.uint8).tobytes())

    def _said(self, r):
        """An engine reply as the pages show it: a refusal marked "refused: " from the command's status, since the
        engine's refusals name the setting at fault and share no wording (usability review 2.1, 2.6)."""
        return r["reply"] if self._ok(r) else f"refused: {r['reply'] or 'status ' + str(r['status'])}"

    def _forget(self, slot):
        """Drop the results published before a command that changed the settings, so that the page and the readout
        never show a trace or an average of the old settings."""
        if self.results is None:
            return
        n = self.results.published(slot)
        if slot == "scope":
            self.res_scope_n, self.scope_res = n, None
        else:
            self.res_spec_n, self.spec_res = n, None

    def _spectrum_count(self, fs):
        c = self.spec_cfg
        if c["average"] in ("peak", "none"):
            return 0
        if c["length_by"] == "seconds":
            return segments_for_seconds(c["seconds"], fs, c["nfft"], hop_from_overlap(c["nfft"], c["overlap"]))
        if c["length_by"] == "unbounded" and c["average"] == "linear":
            return 0
        return int(c["count"])

    async def _spectrum_set(self):
        c = self.spec_cfg
        if self.stream is None:
            return
        avg_arg = L.AVERAGE_CODES[c["average"]] | ((1 << 16) if c["triggered"] else 0)
        iargs = (int(c["nfft"]), L.WINDOW_CODES[c["window"]], avg_arg,
                 self._spectrum_count(self.stream.rate))
        r = await self._cmd(L.CMD_SPECTRUM_SET, args=(c["overlap"], SPECTRUM_PUBLISH_S), iargs=iargs)
        msg = self._said(r)
        if self._ok(r) and c["cross"] != "off":
            r2 = await self._cmd(L.CMD_SPECTRUM_CROSS, iargs=(L.CROSS_CODES[c["cross"]], c["pair"][0], c["pair"][1]))
            msg += "; " + (r2["reply"] if self._ok(r2) else "cross-spectrum " + self._said(r2))
        self._forget("spectrum")
        c["hold"] = False
        c["message"] = msg
        self.state_dirty = True

    # ---- messages to the page ---------------------------------------------------------------------------------------

    def _configure_spectrum(self):
        c = self.spec_cfg
        sp = self.spectrum
        sp.configure(nfft=c["nfft"], window_kind=c["window"], mode=c["average"], length_by=c["length_by"],
                     count=c["count"], seconds=c["seconds"], cross=c["cross"], pair=c["pair"], overlap=c["overlap"])
        c.update(nfft=sp.nfft, window=sp.window_kind, average=sp.mode, length_by=sp.length_by, count=sp.count,
                 seconds=sp.seconds, cross=sp.cross, pair=list(sp.pair), overlap=sp.overlap)

    def _configure_spectrogram(self):
        c = self.sgram_cfg
        self.spectrogram.configure(c["nfft"], c["window"], c["overlap"], c["channel"])
        c.update(nfft=self.spectrogram.nfft, window=self.spectrogram.window_kind, overlap=self.spectrogram.overlap,
                 channel=self.spectrogram.channel)

    def input_info(self):
        """The input stream's rate and device and the output's device, for the impedance page's record of the settings a
        measurement belongs to; {} without a state."""
        if self.state is None:
            return {}
        out = {}
        i, s = self._input_slot()
        if i is not None:
            out.update(rate=int(s["sample_rate"]), device=_text(s["device_name"]))
        o, s = self._output_slot()
        if o is not None:
            out["output_device"] = _text(s["device_name"])
        return out

    def _wanted(self, view):
        return [ws for ws in self.sockets if view in self.views.get(ws, ())]

    async def _broadcast(self, data, view=None, sockets=None):
        """Put a message in the queue of every page (of those that show `view`, or of the given sockets); each page's
        PageSender writes it, so that this never waits for a page."""
        targets = sockets if sockets is not None else (list(self.sockets) if view is None else self._wanted(view))
        for ws in targets:
            sender = self.senders.get(ws)
            if sender is not None:
                sender.put(data)

    def _add_socket(self, ws, transport=None):
        self.sockets.add(ws)
        self.views[ws] = set(DEFAULT_VIEWS)  # the lock-in and generator pages ask for their views
        self.senders[ws] = PageSender(ws, self._drop_socket, transport)

    def _drop_socket(self, ws):
        """Forget a page; returns its PageSender (None if it was dropped already)."""
        self.sockets.discard(ws)
        self.views.pop(ws, None)
        return self.senders.pop(ws, None)

    async def _send_frame(self, view, data):
        self.cached[view] = data
        if self._wanted(view):
            await self._broadcast(data, view)

    async def _send_engine_traces(self):
        r = self.results.read("scope", self.res_scope_n)
        if r is not None:
            self.res_scope_n = r.number
            self.scope_res = r
            if self.scope_state == "armed" and (r.flag_set & L.RESF_STOPPED or self.scope_cfg["mode"] == "free"):
                self.scope_state = "stopped"
                self.state_dirty = True
                if not r.flag_set & L.RESF_STOPPED:  # free-running Single: the first trace, then the scope stops
                    self._spawn(self._cmd(L.CMD_SCOPE_OFF))
            await self._send_frame("scope", HEADER.pack(KIND_SCOPE, r.channels, r.points,
                                                        FLAG_MINMAX if r.flag_set & L.RESF_MINMAX else 0, r.x0, r.dx) +
                                   np.ascontiguousarray(r.values, dtype="<f4").tobytes())
        await self._send_persist()
        r = self.results.read("spectrum", self.res_spec_n)
        if r is not None:
            self.res_spec_n = r.number
            self.spec_res = r
            held = bool(r.flag_set & L.RESF_HELD)
            if held != self.spec_cfg["hold"]:
                self.spec_cfg["hold"] = held
                self.state_dirty = True
            await self._send_frame("spectrum", HEADER.pack(KIND_SPECTRUM, r.channels, r.points,
                                                           FLAG_CROSS if r.flag_set & L.RESF_CROSS else 0, r.x0, r.dx) +
                                   np.ascontiguousarray(r.values, dtype="<f4").tobytes())

    async def _send_reference_traces(self):
        tr = self.scope.trace(int(self.scope_cfg["pixels"]))
        if tr is not None and tr is not self.sent_scope:
            self.sent_scope = tr
            x0, dx, v, mm = tr
            ch, pts = v.shape
            await self._send_frame("scope", HEADER.pack(KIND_SCOPE, ch, pts, FLAG_MINMAX if mm else 0, x0, dx) +
                                   np.ascontiguousarray(v, dtype="<f4").tobytes())
        key = (self.spectrum.version, self.spectrum.total)
        if self.spectrum.segments and key != self.sent_spec:
            self.sent_spec = key
            db, cross = self.spectrum.dbfs()
            ch, pts = db.shape
            await self._send_frame("spectrum", HEADER.pack(KIND_SPECTRUM, ch, pts, FLAG_CROSS if cross else 0, 0.0,
                                                           self.spectrum.rate / self.spectrum.nfft) +
                                   np.ascontiguousarray(db, dtype="<f4").tobytes())

    async def _send_traces(self):
        if self.results is not None:
            await self._send_engine_traces()
        else:
            await self._send_reference_traces()
        rows = self.spectrogram.take()  # taken even without a viewer, so that rows do not pile up
        if rows is not None and self._wanted("spectrogram"):
            r, flags, t0 = rows
            sg = self.spectrogram
            pad = (-len(flags)) % 4
            await self._broadcast(HEADER.pack(KIND_SPECTROGRAM, 1, sg.bins, 0, 0.0, sg.rate / sg.nfft) +
                                  SGRAM.pack(len(flags), sg.channel, sg.row_interval, t0) + flags.tobytes() +
                                  bytes(pad) + np.ascontiguousarray(r, dtype="<f4").tobytes(), "spectrogram")

    async def _send_preview(self):
        """The output monitor's trace and spectrum, as kinds 5 and 6 (the layout of kinds 1 and 2)."""
        mon = self.outmon
        tr = mon.scope_trace(int(self.prev_cfg["pixels"]))
        if tr is not None:
            x0, dx, v, mm = tr
            ch, pts = v.shape
            await self._send_frame("out_scope", HEADER.pack(KIND_OUT_SCOPE, ch, pts, FLAG_MINMAX if mm else 0, x0, dx) +
                                   np.ascontiguousarray(v, dtype="<f4").tobytes())
        db = mon.spectrum_rows()
        if db is not None:
            ch, pts = db.shape
            await self._send_frame("out_spectrum", HEADER.pack(KIND_OUT_SPECTRUM, ch, pts, 0, 0.0,
                                                               mon.rate / mon.spectrum.nfft) +
                                   np.ascontiguousarray(db, dtype="<f4").tobytes())

    def _out_readout(self):
        m = {"type": "out_readout", "channels": [], "seconds": 0.0, "triggered": False, "segments": 0,
             "missed_frames": 0}
        if self.outmon is not None:
            m.update(self.outmon.readout())
        return json.dumps(m)

    def _spectrum_power(self):
        """(power rows of the channels in FS^2 per bin, nfft, enbw in bins, main-lobe half width, segments info) of the
        spectrum shown, or None."""
        if self.results is not None:
            r = self.spec_res
            if r is None or r.scaling != 0:
                return None
            rows = r.values[:r.channels - 1] if r.flag_set & L.RESF_CROSS else r.values
            p = np.power(10.0, rows.astype(np.float64) / 10.0) / 2.0
            p[rows <= -299.0] = 0.0
            fs = r.sample_rate
            info = {"segments": int(r.segments), "target": int(r.average_count),
                    "complete": bool(r.flag_set & L.RESF_COMPLETE), "hold": bool(r.flag_set & L.RESF_HELD),
                    "data_seconds": (r.end_index - r.first_index) / fs if fs > 0 else 0.0,
                    "equivalent_segments": float(r.equivalent_segments)}
            return p, int(r.nfft), float(r.enbw_bins), measure.LOBE_BY_CODE.get(int(r.window), 5), fs, info
        sp = self.spectrum
        if sp is None:
            return None
        p = sp.power()
        if p is None:
            return None
        info = {"segments": sp.segments, "target": sp.target, "complete": sp.complete, "hold": sp.hold,
                "data_seconds": sp.data_seconds, "equivalent_segments": sp.equivalent_segments}
        return p, sp.nfft, float(sp.enbw_bins), LOBE_HALF_WIDTH[sp.window_kind], float(sp.rate), info

    def _trace_frames(self):
        """The raw frames of the trace shown, for the waveform measurements."""
        if self.results is not None:
            r = self.scope_res
            if r is None or self.stream is None:
                return None
            return copy_range(self.stream, int(r.first_index), int(r.end_index))
        return self.scope.last_raw if self.scope is not None else None

    def _readout(self):
        out = {"type": "readout", "peaks": [], "triggered": False, "missed_frames": 0, "segments": 0,
               "run_state": self.scope_state, "measurements": {"waveform": [], "spectrum": []},
               "source": "engine" if self.results is not None else "gateway"}
        sp = self._spectrum_power()
        if sp is not None:
            p, nfft, enbw, lobe, fs, info = sp
            out.update(info)
            if self.results is not None:
                out["hold"] = bool(self.spec_cfg["hold"])  # the engine publishes a held average only if it has segments
            mc = self.meas_cfg
            for c in range(p.shape[0]):
                m = measure.spectrum(p[c], fs, nfft, enbw, lobe, mc["f_lo"], mc["f_hi"], int(mc["harmonics"]))
                out["measurements"]["spectrum"].append(m)
                if m is not None:
                    out["peaks"].append({"channel": c, "freq_hz": m["f1_hz"], "level_dbfs": m["level_dbfs"]})
            if p.shape[0] >= 2:
                xt = measure.crosstalk(p, fs, nfft, enbw, lobe, mc["f_lo"], mc["f_hi"])
                for c, x in enumerate(xt):
                    if out["measurements"]["spectrum"][c] is not None:
                        out["measurements"]["spectrum"][c]["crosstalk"] = x
        x = self._trace_frames()
        if x is not None and len(x) >= 2 and self.stream is not None:
            # The spectrum's fundamental, averaged and above f_lo, tells the waveform's frequency which line to follow.
            hints = [m["f1_hz"] if m else None for m in out["measurements"]["spectrum"]]
            out["measurements"]["waveform"] = measure.waveform(x, self.stream.rate, hints)
        if self.results is not None:
            if self.scope_res is not None:
                out["triggered"] = bool(self.scope_res.flag_set & L.RESF_TRIGGERED)
        elif self.scope is not None:
            out["triggered"] = bool(self.scope.triggered)
            out["run_state"] = self.scope.run_state
        if self.reader is not None:
            out["missed_frames"] = int(self.reader.missed_total)
        return json.dumps(out)

    def _state_message(self):
        sources = []
        for k, s in enumerate(self.sources):
            d = {key: s[key] for key in s}
            d["playing"] = bool(self.source_playing >> k & 1)
            sources.append(d)
        m = {"type": "state", "status": self.status, "level": self.level, "running": self.running,
             "engine": None, "input": None, "output": None, "tone": self.tone, "scope": dict(self.scope_cfg),
             "spectrum": dict(self.spec_cfg), "spectrogram": dict(self.sgram_cfg), "measure": dict(self.meas_cfg),
             "sources": sources, "engine_live": self.results is not None, "preview": dict(self.prev_cfg),
             "record": self.recordings.state(), "files": self.files.state(),
             "delta": self._delta_state(),
             "lockin": dict(self.lockin_cfg, **self.files.lockin_history_state()), "fra_available": self.results is not None and "fra" in self.results.slots, "fra_phase": self.fra_phase, "tones": self.tones, "fra_out": self._fra_out(),
             "impedance": self.impedance.state(), "calibration": self.calibration.state(),
             "events": list(self.events)[-12:], "accent_source": self.accent["source"],
             "counters_message": self.counters_message, "request_message": self.request_message,
             "meters_message": self.meters_message, "meters_interval": self.meters_interval,
             "filter": self._filter_state(), "generator": self._gen_state(),
             "persist": {k: v for k, v in self.persist_cfg.items() if k != "ranges"},
             "input_message": self.input_message, "output_message": self.output_message,
             "devices": self.device_view, "passthrough": self._pass_state()}
        m["scope"]["run_state"] = self.scope_state if self.results is not None else (
            self.scope.run_state if self.scope is not None else "running")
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
        if self.stream is not None:
            c = self.spec_cfg
            fs = self.stream.rate
            m["spectrum"].update(bin_hz=fs / c["nfft"], target=self._spectrum_count(fs),
                                 hop=hop_from_overlap(c["nfft"], c["overlap"]),
                                 enbw_bins=window_enbw_bins(c["window"]))
            if self.results is None and self.spectrum is not None:
                m["spectrum"].update(hold=self.spectrum.hold, complete=self.spectrum.complete)
        if self.outmon is not None:
            m["preview"].update(open=True, rate=self.outmon.rate, bin_hz=self.outmon.rate / self.outmon.spectrum.nfft)
        else:
            m["preview"]["open"] = False
        if self.spectrogram is not None:
            sg = self.spectrogram
            m["spectrogram"].update(bin_hz=sg.rate / sg.nfft, bins=sg.bins, row_interval_s=sg.row_interval,
                                    rows_averaged=sg.average)
        return json.dumps(m)

    # ---- the input filter (interfaces.md, Section 20) -------------------------------------------------------------

    def _filter_channels(self, chans):
        n = self.stream.channels if self.stream is not None else 0
        if not chans:
            return list(range(n))
        return sorted({int(c) for c in chans if 0 <= int(c) < n})

    def _filter_fs(self):
        return float(self.stream.rate) if self.stream is not None else 0.0

    async def _filter_apply(self, cfg, chans):
        """Design cfg (None: off) for the channels at the input's rate and load it; returns the text for the page."""
        fs = self._filter_fs()
        if self.engine is None or fs <= 0.0 or not chans:
            return "no engine or no input"
        mask = sum(1 << c for c in chans)
        if any(self.calibration.eq_rows(c) for c in chans):  # an equaliser makes each channel's load its own
            msgs = [await self._filter_load_channel(cfg, c) for c in chans]
            return "; ".join(dict.fromkeys(msgs))
        if cfg is None or not (cfg["highpass"]["on"] or cfg["lowpass"]["on"]):
            r = await self._cmd(L.CMD_FILTER_OFF, iargs=(0, 0, mask, 0))
            if not self._ok(r):
                return f"switching off refused: {r['reply']}"
            for c in chans:
                self.filt_applied.pop(c, None)
                self.filt_design.pop(c, None)
            return "no filter"
        d = await asyncio.to_thread(IF.design, cfg, fs)
        if d["problems"]:
            return "; ".join(d["problems"])
        rows = IF.sos_rows(d)
        self.filt_load += 1
        for k, row in enumerate(rows):
            r = await self._cmd(L.CMD_FILTER_LOAD, args=row, iargs=(k, self.filt_load))
            if not self._ok(r):
                return f"a section was refused: {r['reply']}"
        r = await self._cmd(L.CMD_FILTER_APPLY, args=(fs, d["sigma"]), iargs=(len(rows), self.filt_load, mask,
                                                                                 len(d["par"])))
        if not self._ok(r):
            return f"refused: {r['reply']}"
        for c in chans:
            self.filt_applied[c] = d["cfg"]
            self.filt_design[c] = d
        self.filt_fs = fs
        settle = r["results"][2]
        return f"applied: {d['summary']}" + (f"; settles in {settle:.3g} s" if settle > 0 else "")

    async def _filter_load_channel(self, cfg, c):
        """One input channel's high-pass and low-pass (cfg, None for none) with its equaliser (interfaces.md, Section
        22.2): the filter's serial sections, then the equaliser's, then the filter's parallel group, under the
        channel's own mask; a channel with neither is switched off."""
        fs = self._filter_fs()
        on = cfg is not None and (cfg["highpass"]["on"] or cfg["lowpass"]["on"])
        d = await asyncio.to_thread(IF.design, cfg, fs) if on else None
        if d is not None and d["problems"]:
            return "; ".join(d["problems"])
        eq = self.calibration.eq_rows(c)
        serial = IF.sos_rows({"sos": d["sos"], "par": []}) if d is not None else []
        par = IF.sos_rows({"sos": d["par"], "par": []}) if d is not None and len(d["par"]) else []
        rows = serial + eq + par
        if len(rows) > IF.MAX_SECTIONS:
            return f"input {c + 1}: the filter and the equaliser need more than {IF.MAX_SECTIONS} sections"
        if not rows:
            r = await self._cmd(L.CMD_FILTER_OFF, iargs=(0, 0, 1 << c, 0))
            self.filt_applied.pop(c, None)
            self.filt_design.pop(c, None)
            return "no filter" if self._ok(r) else f"switching off refused: {r['reply']}"
        self.filt_load += 1
        for k, row in enumerate(rows):
            r = await self._cmd(L.CMD_FILTER_LOAD, args=row, iargs=(k, self.filt_load))
            if not self._ok(r):
                return f"a section was refused: {r['reply']}"
        r = await self._cmd(L.CMD_FILTER_APPLY, args=(fs, d["sigma"] if d is not None else 0.0),
                            iargs=(len(rows), self.filt_load, 1 << c, len(par)))
        if not self._ok(r):
            return f"refused: {r['reply']}"
        if d is not None:
            self.filt_applied[c] = d["cfg"]
            self.filt_design[c] = d  # the high-pass and low-pass alone: the FRA's correction leaves the equaliser in
        else:
            self.filt_applied.pop(c, None)
            self.filt_design.pop(c, None)
        self.filt_fs = fs
        parts = ([d["summary"]] if d is not None else []) + ([f"compensation, {len(eq)} biquads"] if eq else [])
        return "applied: " + "; ".join(parts)

    async def _filter_reload_all(self):
        """Every input channel's filter and equaliser loaded again: after a change of the compensation, or a new rate
        or engine (interfaces.md, Section 22.2)."""
        if self.engine is None or self.stream is None:
            return ""
        await self.calibration.refresh_for_rate()
        groups = {}
        for c in range(self.stream.channels):
            cfg = self.filt_applied.get(c)
            groups.setdefault(json.dumps(cfg, sort_keys=True), (cfg, []))[1].append(c)
        msgs = []
        for cfg, chans in groups.values():
            msgs.append(await self._filter_apply(cfg, chans))
        self.filt_message = "; ".join(m for m in msgs if m and m != "no filter") or self.filt_message
        # what went wrong in this reload alone, for the Calibration page's reply (a load that worked says "applied")
        self.filt_problems = [m for m in msgs if m and not m.startswith("applied") and m != "no filter"]
        self.state_dirty = True
        return self.filt_message

    async def _filter_reapply(self):
        """Load every channel's filter and equaliser again (a new engine, or a new sample rate)."""
        await self._filter_reload_all()

    async def _filter_message(self, m):
        """Page message {type: "filter", action: "preview" | "apply" | "off", highpass, lowpass, channels,
        time: bool} (interfaces.md, Section 20.5). A preview is designed here and answered to that page alone; apply
        and off go to the engine and every page that shows the "filter" view gets the new plots."""
        action = m.get("action")
        chans = self._filter_channels(m.get("channels"))
        if action in ("apply", "off"):
            self.filt_message = await self._filter_apply(IF.normalize(m) if action == "apply" else None, chans)
            self.state_dirty = True
            await self._send_filter_view(m, None)
        elif action == "preview":  # a task of its own, so that the page's next request can replace a waiting one
            self._spawn(self._send_filter_view(m, m.get("_socket")))

    async def _send_filter_view(self, m, ws):
        """Coalesce the requests of one page: while its plots are computed, a newer request replaces the waiting one,
        and only the newest is computed next, so that plots arrive in order and keep up with a drag."""
        if ws in self.filt_views:
            self.filt_views[ws] = m
            return
        self.filt_views[ws] = None
        try:
            while m is not None:
                await self._build_filter_view(m, ws)
                m = self.filt_views.get(ws)
                self.filt_views[ws] = None
        finally:
            self.filt_views.pop(ws, None)

    async def _build_filter_view(self, m, ws):
        """{type: "filter_view", fs, channel, applied: {cfg, summary, plots}, preview: {cfg, summary, problems, plots}}:
        the applied filter of the first channel asked for, and the settings the page is editing."""
        fs = self._filter_fs()
        if fs <= 0.0:
            return
        chans = self._filter_channels(m.get("channels"))
        ch = chans[0] if chans else 0
        want_time = m.get("time", True) is not False

        def build():
            out = {"type": "filter_view", "fs": fs, "channel": ch, "applied": None, "preview": None}
            d = self.filt_design.get(ch)
            if d is not None and abs(self.filt_fs - fs) < 0.5:
                key = (id(d), fs, want_time)  # the applied design changes only on an apply: analyse it once
                if self.filt_applied_plots[0] != key:
                    self.filt_applied_plots = (key, IF.analysis(d, fs, time_responses=want_time))
                out["applied"] = {"cfg": d["cfg"], "summary": d["summary"], "plots": self.filt_applied_plots[1]}
            if m.get("highpass") is not None or m.get("lowpass") is not None:
                p = IF.design(IF.normalize(m), fs)
                out["preview"] = {"cfg": p["cfg"], "summary": p["summary"], "problems": p["problems"],
                                  "plots": IF.analysis(p, fs, time_responses=want_time) if not p["problems"] and
                                  (p["cfg"]["highpass"]["on"] or p["cfg"]["lowpass"]["on"]) else None}
            return json.dumps(out, allow_nan=False)

        try:
            text = await asyncio.to_thread(build)
        except ValueError as e:  # a design SciPy cannot make
            text = json.dumps({"type": "filter_view", "fs": fs, "channel": ch, "applied": None,
                               "preview": {"cfg": IF.normalize(m), "summary": "", "problems": [str(e)], "plots": None}})
        await self._broadcast(text, sockets=[ws] if ws is not None else None, view=None if ws is not None else "filter")

    def _read_filter_slot(self):
        """The engine's filter slot (Section 20.3): per channel whether a filter is set, has settled or was set for
        another rate, where it started and settled; and the filtered stream's name."""
        if self.results is None or "filter" not in self.results.slots:
            return
        r = self.results.read("filter", self.filt_seen)
        if r is None:
            return
        self.filt_seen = r.number
        self.filt_name = r.raw[160:224].split(b"\0", 1)[0].decode("utf-8", "replace")
        slot = {}
        for c, row in enumerate(r.values):
            flags = int(row[L.FC_FLAGS])
            slot[c] = {"set": bool(flags & 1), "settled": bool(flags & 2), "other_rate": bool(flags & 4),
                       "start": int(row[L.FC_START]), "settled_index": int(row[L.FC_SETTLED]),
                       "settle_s": float(row[L.FC_SETTLE_S]), "sections": int(row[L.FC_SECTIONS]),
                       "parallel": int(row[L.FC_PARALLEL]), "taps": int(row[L.FC_TAPS])}
        self.filt_slot = slot
        self.state_dirty = True

    def _filter_state(self):
        """The state message's field "filter" (Section 20.5): small, for every page; the plots go in filter_view."""
        per = {str(c): {"summary": self.filt_design[c]["summary"], "cfg": self.filt_applied[c]}
               for c in sorted(self.filt_applied)}
        summaries = sorted({v["summary"] for v in per.values()})
        return {"active": bool(self.filt_applied), "channels": per,
                "summary": (summaries[0] if len(summaries) == 1 else "different on each channel") if summaries
                else "no filter",
                "fs": self.filt_fs, "message": self.filt_message, "engine": {str(c): v for c, v in self.filt_slot.items()},
                "mapping": self.filt_name, "fra_filtered": self.fra_filtered,
                "types": IF.TYPES, "side_types": {k: list(v) for k, v in IF.SIDE_TYPES.items()},
                "presets": {k: v["label"] for k, v in IF.PRESETS.items()},
                "preset_settings": {k: {s: v.get(s) for s in ("highpass", "lowpass")} for k, v in IF.PRESETS.items()},
                "limits": {"min_corner_hz": IF.MIN_CORNER_HZ, "max_corner_fs": IF.MAX_CORNER_FS,
                           "max_order": IF.MAX_ORDER},
                "compensation": self.calibration.filter_compensation()}  # the equalisers loaded (Section 22.2)

    def _filter_correction(self, ch, f):
        """The applied filter's response of an input channel at f (1 for none), for the FRA's correction."""
        d = self.filt_design.get(ch)
        if d is None or self.filt_fs <= 0.0:
            return np.ones(np.shape(f), dtype=complex)
        return IF.response(d, f, self.filt_fs)

    # ---- the filter on each generator source (interfaces.md, Section 25) -----------------------------------------

    def _gf_output(self):
        """The output stream as (mapping, generation, rate), or None without one: a change of it means the engine
        has removed every generator filter (Section 25.3)."""
        o, s = self._output_slot() if self.state is not None else (None, None)
        if o is None or int(s["sample_rate"]) <= 0:
            return None
        return (_text(s["stream_mapping"]), int(s["generation"]), int(s["sample_rate"]))

    def _gf_fs(self):
        """(rate, live): the output's rate; without an output stream the rate seen last, or 48 kHz, so that the editor
        still shows a response (a filter is designed again for the output's rate when it is loaded)."""
        key = self._gf_output()
        if key is not None:
            return float(key[2]), True
        return (self.gf_rate or 48000.0), False

    def _gf_locked(self):
        if self.gf_lock is None:
            self.gf_lock = asyncio.Lock()
        return self.gf_lock

    def _check_genfilters(self):
        """Load again every slot's filter that the engine does not have for this output: after a new engine, output
        stream or sample rate (Section 25.4). A load the engine refused for this output is not tried again until the
        output changes; one that met a full queue or no stream is tried again at the next check."""
        key = self._gf_output()
        if key is not None:
            self.gf_rate = float(key[2])
        if key != self.gf_key:
            self.gf_key = key
            self.state_dirty = True
        if (key is not None and not self.gf_reloading and
                any(e["key"] != key and e["tried"] != key for e in self.gf.values())):
            self.gf_reloading = True
            self._spawn(self._gf_reload_all())

    @staticmethod
    def _gf_transient(r):
        """A reply that a later try may not meet: no engine or no answer, no output stream (1), a full queue (4)."""
        return r["status"] != L.CS_DONE or r["result_code"] in (1, 4)

    async def _gf_send(self, slot, d, fs):
        """Load one design into the engine: its sections (code 93) and its taps eight at a time (code 94) under a new
        load number, then apply it (code 95). Returns (ok, reply, transient)."""
        f = GF.SLOTS[slot]
        self.gf_load += 1
        load = self.gf_load
        for k, row in enumerate(GF.rows(d)):
            r = await self._cmd(L.CMD_GEN_FILTER_LOAD, target=f, args=row, iargs=(k, load))
            if not self._ok(r):
                return False, f"a section was {self._said(r)}", self._gf_transient(r)
        for first, chunk in GF.tap_groups(d):
            r = await self._cmd(L.CMD_GEN_FILTER_TAPS, target=f, args=chunk, iargs=(first, load))
            if not self._ok(r):
                return False, f"taps were {self._said(r)}", self._gf_transient(r)
        r = await self._cmd(L.CMD_GEN_FILTER_APPLY, target=f, args=(fs,),
                            iargs=(d["sections"], load, d["parallel"], d["length"]))
        if not self._ok(r):
            return False, self._said(r), self._gf_transient(r)
        return True, r["reply"], False

    def _gf_say(self, slot, text):
        self.gf_messages[slot] = text
        self.state_dirty = True
        _log(f"generator filter {slot}: {text}")
        return text

    async def _gf_apply(self, slot, blocks):
        """Design a slot's blocks at the output's rate and load them. A design or a load that is refused leaves the
        slot's filter as it was; without an engine or an output stream the blocks are kept and loaded when there is
        one. A list of bypassed blocks only is kept, and the slot plays unfiltered."""
        if blocks is None or blocks == []:  # nothing to apply: the same as Off
            return await self._gf_off(slot)
        async with self._gf_locked():
            fs, live = self._gf_fs()
            d = await asyncio.to_thread(GF.design, blocks, fs)
            if not d["ok"]:
                return self._gf_say(slot, "refused: " + "; ".join(d["problems"]) +
                                    ("; the previous filter stays" if slot in self.gf else ""))
            notes = "".join(f"; {p}" for p in d["problems"])  # bands left out: said, but no reason to refuse
            if self.engine is None or not live:
                self.gf[slot] = {"blocks": d["blocks"], "design": d, "key": None, "tried": None}
                return self._gf_say(slot, "kept; loaded when the engine has an output stream" + notes)
            key = self._gf_output()
            if not GF.active(d):
                r = await self._cmd(L.CMD_GEN_FILTER_OFF, target=GF.SLOTS[slot])
                if not self._ok(r):
                    return self._gf_say(slot, self._said(r))
                self.gf[slot] = {"blocks": d["blocks"], "design": d, "key": key, "tried": None}
                self._gf_bit(slot, False)
                return self._gf_say(slot, "every block bypassed: plays unfiltered")
            ok, reply, _ = await self._gf_send(slot, d, fs)
            if not ok:
                return self._gf_say(slot, reply + ("; the previous filter stays" if slot in self.gf else ""))
            self.gf[slot] = {"blocks": d["blocks"], "design": d, "key": key, "tried": None}
            self._gf_bit(slot, True)
            return self._gf_say(slot, f"applied: {d['summary']}" + notes)

    async def _gf_off(self, slot):
        """Remove a slot's filter (code 96). Without an output stream the engine holds none, so it is only forgotten
        here."""
        async with self._gf_locked():
            if self.engine is not None and self._gf_output() is not None:
                r = await self._cmd(L.CMD_GEN_FILTER_OFF, target=GF.SLOTS[slot])
                if not self._ok(r) and r["result_code"] != 1:
                    return self._gf_say(slot, self._said(r) + ("; the filter stays" if slot in self.gf else ""))
            self.gf.pop(slot, None)
            self._gf_bit(slot, False)
            return self._gf_say(slot, "off")

    def _gf_bit(self, slot, on):
        """A slot's bit of code 43 as an accepted command leaves it, until the next status reads it again."""
        if self.gf_bits is not None:
            f = 1 << GF.SLOTS[slot]
            self.gf_bits = (self.gf_bits | f) if on else (self.gf_bits & ~f)

    async def _gf_reload_all(self):
        """Every slot's filter designed for the output's rate and loaded again (Section 25.4)."""
        try:
            async with self._gf_locked():
                key = self._gf_output()
                if key is None or self.engine is None:
                    return
                fs = float(key[2])
                for slot, e in list(self.gf.items()):
                    if e["key"] == key or e["tried"] == key:
                        continue
                    d = await asyncio.to_thread(GF.design, e["blocks"], fs)
                    if not d["ok"]:
                        e["tried"] = key
                        self._gf_say(slot, f"not loaded at {fs:g} Hz: " + "; ".join(d["problems"]))
                        continue
                    if not GF.active(d):  # the engine starts every slot unfiltered: nothing to send
                        e.update(design=d, key=key, tried=None)
                        continue
                    ok, reply, transient = await self._gf_send(slot, d, fs)
                    if ok:
                        e.update(design=d, key=key, tried=None)
                        self._gf_say(slot, f"loaded for {fs:g} Hz: {d['summary']}" +
                                     "".join(f"; {p}" for p in d["problems"]))
                    else:
                        if not transient:
                            e["tried"] = key
                        self._gf_say(slot, f"not loaded: {reply}")
        finally:
            self.gf_reloading = False
            self.state_dirty = True

    async def _genfilter_message(self, m):
        """Page message {type: "genfilter", slot, action: "preview" | "apply" | "off", blocks} (interfaces.md,
        Section 25.4). A preview is designed and answered to that page alone as genfilter_view; apply and off go to
        the engine, and every page learns the result from the state's field generator.filters."""
        slot, action = m.get("slot"), m.get("action")
        if slot not in GF.SLOTS:
            raise ValueError(f"no generator filter slot {slot!r}")
        if action == "preview":  # a task of its own, so that the page's next preview can replace a waiting one
            self._spawn(self._gf_send_view(m, m.get("_socket")))
        elif action == "apply":
            await self._gf_apply(slot, m.get("blocks"))
        elif action == "off":
            await self._gf_off(slot)
        else:
            raise ValueError(f"no generator filter action {action!r}")

    async def _gf_send_view(self, m, ws):
        """As _send_filter_view: while one page's preview is computed, its newer request replaces the waiting one."""
        if ws in self.gf_views:
            self.gf_views[ws] = m
            return
        self.gf_views[ws] = None
        try:
            while m is not None:
                await self._gf_build_view(m, ws)
                m = self.gf_views.get(ws)
                self.gf_views[ws] = None
        finally:
            self.gf_views.pop(ws, None)

    async def _gf_build_view(self, m, ws):
        """{type: "genfilter_view", slot, fs, output (false: no output stream, designed at the rate seen last or
        48 kHz), ok, summary, sections, parallel, taps, delay_ms, streaming_ok, problems, f, mag_db, phase_deg, gd_ms,
        roots (genfilter.roots: the poles and zeros for the editor's map, framework_plan.md Section 32.6)}: the blocks
        the page is editing, designed but not loaded."""
        fs, live = self._gf_fs()
        slot = m["slot"]
        empty = {"f": [], "mag_db": [], "phase_deg": [], "gd_ms": [],
                 "roots": {"poles": [], "zeros": [], "fir_zeros": 0, "parallel_zeros": False, "blocks": []}}

        def build():
            d = GF.design(m.get("blocks"), fs)
            out = {"type": "genfilter_view", "slot": slot, "fs": fs, "output": live, "ok": d["ok"],
                   "summary": d["summary"], "sections": d["sections"], "parallel": d["parallel"], "taps": d["length"],
                   "delay_ms": d["delay_ms"], "streaming_ok": d["streaming_ok"], "problems": d["problems"]}
            out.update(dict(GF.plots(d), roots=GF.roots(d)) if GF.active(d) else empty)
            return json.dumps(out, allow_nan=False)

        try:
            text = await asyncio.to_thread(build)
        except ValueError as e:  # a design SciPy or NumPy cannot make
            text = json.dumps({"type": "genfilter_view", "slot": slot, "fs": fs, "output": live, "ok": False,
                               "summary": "refused", "sections": 0, "parallel": 0, "taps": 0, "delay_ms": 0.0,
                               "streaming_ok": True, "problems": [str(e)], **empty})
        await self._broadcast(text, sockets=[ws] if ws is not None else None)

    def _gf_state(self):
        """The state's field "generator" (Section 25.4): per slot with a filter its blocks and what they make, and the
        last reply per slot (also for a slot whose filter was refused or switched off)."""
        filters, key = {}, self._gf_output()
        for slot, f in GF.SLOTS.items():
            e = self.gf.get(slot)
            if e is None:
                continue
            d = e["design"]
            filters[slot] = {"blocks": e["blocks"], "summary": d["summary"], "sections": d["sections"],
                             "parallel": d["parallel"], "taps": d["length"], "delay_ms": d["delay_ms"],
                             "streaming_ok": d["streaming_ok"], "message": self.gf_messages.get(slot, ""),
                             "loaded": e["key"] is not None and e["key"] == key, "fs": d["fs"],
                             "in_engine": None if self.gf_bits is None else bool(self.gf_bits >> f & 1)}
        return {"filters": filters, "filter_messages": dict(self.gf_messages)}

    # ---- the rows of the Generator page (interfaces.md, Section 25.5) ----------------------------------------------

    def _slot_plays(self, slot):
        if slot == "tone0":
            return bool(self.tone["on"])
        if slot == "fra":
            return self.fra_phase in ("aligning", "measuring")
        k = int(slot[-1])
        if slot.startswith("tone"):
            return bool(self.tones[k - 1]["on"])
        return bool(self.sources[k]["on"] or self.source_playing >> k & 1)

    def _slot_filtered(self, slot):
        """Whether a slot has a filter: one the gateway applied, or one the engine reports (code 43) that the gateway
        does not know, such as one loaded before the gateway started."""
        return slot in self.gf or (self.gf_bits is not None and bool(self.gf_bits >> GF.SLOTS[slot] & 1))

    @staticmethod
    def _input_slots():
        """The slots of the inputs' rows, input 1 first (INPUT_SLOT0)."""
        return [f"source{INPUT_SLOT0 + c}" for c in range(INPUT_ROWS)]

    def _gen_rows(self):
        """The rows shown, as slot names: the inputs' rows (the page draws those its input stream has, and any that
        plays), the tone generator, the rows added in their order, every other slot that plays or has a filter (so
        that nothing plays unseen), and the FRA excitation last."""
        inputs = self._input_slots()
        shown = inputs + ["tone0"] + [s for s in self.gen_added if s not in ("tone0", "fra") and s not in inputs]
        for slot in GF.SLOTS:
            if slot not in shown and slot != "fra" and (self._slot_plays(slot) or self._slot_filtered(slot)):
                shown.append(slot)
        return shown + ["fra"]

    def _gen_state(self):
        """The state's field "generator": the filters (Section 25.4) and the rows (Section 25.5)."""
        out = self._gf_state()
        out["rows"] = self._gen_rows()
        out["inputs"] = self._input_slots()
        out["added"] = list(self.gen_added)
        out["engine_slots"] = (None if self.gf_bits is None else
                               [s for s, f in GF.SLOTS.items() if self.gf_bits >> f & 1])
        return out

    def _gen_free(self, kind):
        """The first slot of a kind ("tone": tones 1 to 3, "source": sources 0 to 7) that no row shows."""
        shown = self._gen_rows()
        names = [f"tone{k}" for k in (1, 2, 3)] if kind == "tone" else [f"source{k}" for k in range(SOURCE_SLOTS)]
        return next((s for s in names if s not in shown), None)

    async def _gen_stop(self, slot):
        """Stop what plays in a tone or source slot; True when it no longer plays."""
        k = int(slot[-1])
        if slot.startswith("tone"):
            if self.tones[k - 1]["on"]:
                await self._extra_tone({"index": k, "on": False})
            return not self.tones[k - 1]["on"]
        s = self.sources[k]
        if s["on"] or self.source_playing >> k & 1:
            if self.engine is None:
                s["on"] = False
            else:
                await self._source({"slot": k, "on": False})
            if not s["on"]:
                self.source_playing &= ~(1 << k)  # not shown as playing until the next status says otherwise
        return not self._slot_plays(slot)

    async def _gen_start(self, slot):
        k = int(slot[-1])
        if slot.startswith("tone"):
            await self._extra_tone({"index": k, "on": True})
        else:
            await self._source({"slot": k, "on": True})

    def _gen_say(self, slot, text):
        """A row's reply where the diagram shows replies: the tone's or the source's message."""
        k = int(slot[-1])
        if slot.startswith("tone"):
            (self.tone if k == 0 else self.tones[k - 1])["message"] = text
        elif slot.startswith("source"):
            self.sources[k]["message"] = text
        return text

    async def _gen_add(self):
        slot = self._gen_free("tone") or self._gen_free("source")
        if slot is None:
            return {"ok": False, "slot": None, "message": "every tone and source slot has a row"}
        self.gen_added.append(slot)
        return {"ok": True, "slot": slot, "message": ""}

    async def _gen_remove(self, slot):
        if slot not in GF.SLOTS or slot in ("tone0", "fra"):
            return {"ok": False, "slot": slot, "message": "the tone generator and the FRA excitation stay"}
        if slot in self._input_slots():
            return {"ok": False, "slot": slot, "message": "an input's row stays; its On box switches it off"}
        stopped = await self._gen_stop(slot)
        if self._slot_filtered(slot):
            await self._gf_off(slot)
        if slot in self.gen_added:
            self.gen_added.remove(slot)
        if not stopped or self._slot_filtered(slot):
            why = "it still plays" if not stopped else "its filter is still on"
            return {"ok": False, "slot": slot, "message": self._gen_say(slot, f"refused: {why}, so the row stays")}
        return {"ok": True, "slot": slot, "message": ""}

    async def _gen_convert(self, slot, kind):
        """A row moved between a tone slot and a source slot in one step: the old slot stopped if it played, the
        settings that apply carried over (frequency, level, phase, outputs), the filter moved (applied to the new slot,
        switched off in the old), the new slot started if the old one played, and the row put in the old one's
        place. The old slot keeps its other settings for its next use."""
        if slot not in GF.SLOTS or slot in ("tone0", "fra") or slot in self._input_slots():
            return {"ok": False, "from": slot, "slot": slot, "message": "this row has no choice of kind"}
        if kind != "sine" and kind not in L.SOURCE_KINDS:
            raise ValueError(f"no kind {kind!r}")
        to_tone = kind == "sine"
        if slot.startswith("tone") == to_tone:  # the slot already plays that kind of signal
            return {"ok": True, "from": slot, "slot": slot, "message": ""}
        new = self._gen_free("tone" if to_tone else "source")
        if new is None:
            what = "tone slot (tones 2 to 4)" if to_tone else "source slot (sources 1 to 8)"
            return {"ok": False, "from": slot, "slot": slot,
                    "message": self._gen_say(slot, f"refused: no free {what}; remove a row first")}
        was = self._slot_plays(slot)
        if was and not await self._gen_stop(slot):
            return {"ok": False, "from": slot, "slot": slot,
                    "message": self._gen_say(slot, "refused: it could not be stopped, so it was not moved")}
        k, j = int(slot[-1]), int(new[-1])
        if to_tone:
            s, tn = self.sources[k], self.tones[j - 1]
            tn.update(freq_hz=s["freq"], dbfs=s["level_db"], phase_deg=s["phase_deg"] % 360.0, channels=s["channels"])
        else:
            tn, s = self.tones[k - 1], self.sources[j]
            if s["kind"] != kind:  # the kind's own sub-kind starts at its default (white noise: Gaussian)
                s["sub"] = 1 if kind == "white" else 0
            s.update(kind=kind, freq=tn["freq_hz"], level_db=tn["dbfs"], phase_deg=tn["phase_deg"],
                     channels=tn["channels"])
        notes = []
        if slot in self.gf:
            msg = await self._gf_apply(new, self.gf[slot]["blocks"])
            if new not in self.gf or self.gf[new]["blocks"] != self.gf[slot]["blocks"]:
                notes.append(f"the filter was not moved ({msg})")
            await self._gf_off(slot)
        elif self._slot_filtered(slot):  # a filter the gateway does not know cannot be moved: switched off
            await self._gf_off(slot)
        if was:
            await self._gen_start(new)
        if slot in self.gen_added:
            self.gen_added[self.gen_added.index(slot)] = new
        else:
            self.gen_added.append(new)
        self._gen_say(slot, "")
        text = "; ".join(notes)
        if text:
            self._gen_say(new, text)
        return {"ok": True, "from": slot, "slot": new, "message": text}

    async def _gen_rows_message(self, m):
        """Page message {type: "generator_rows", action: "add" | "remove" | "convert", slot, kind}; the answer
        {type: "generator_rows_reply", action, ok, slot (the row's slot after the action), from, message} goes to
        that page alone, which then opens the new row's settings, and every page sees the rows in the state."""
        action = m.get("action")
        if action == "add":
            reply = await self._gen_add()
        elif action == "remove":
            reply = await self._gen_remove(m.get("slot"))
        elif action == "convert":
            reply = await self._gen_convert(m.get("slot"), m.get("kind"))
        else:
            raise ValueError(f"no generator_rows action {action!r}")
        self.state_dirty = True
        ws = m.get("_socket")
        await self._broadcast(json.dumps({"type": "generator_rows_reply", "action": action, **reply}),
                              sockets=[ws] if ws is not None else None)

    # ---- lock-in (interfaces.md, Section 16) --------------------------------------------------------------------

    async def _send_meters(self):
        """The engine's meters (Section 19), as the message {type: "meters"} to the pages that show them, each new
        interval once."""
        if "meters" not in self.results.slots or not self._wanted("meters"):
            return
        r = self.results.read("meters", self.meters_seen)
        if r is None:
            return
        self.meters_seen = self.results.published("meters")
        await self._broadcast(json.dumps(MT.decode(r)), "meters")

    async def _counters_message(self, m):
        """Page message {type: "counters", action: "reset", streams: "input", "output" or "both"}: the streams' health
        counters (packets, gaps, discontinuities, time-stamp errors, repeats, corrections, underruns, clipped samples)
        back to zero, each zeroed by its stream's own thread at the next packet (command 66). The reply is kept in the
        state as counters_message."""
        if m.get("action") != "reset":
            return
        streams = m.get("streams", "both")
        which = {"input": 1, "output": 2}.get(streams, 3)
        r = await self._cmd(L.CMD_COUNTERS_RESET, iargs=(which,))
        name = {1: "input", 2: "output", 3: "input and output"}[which]
        self.counters_message = (f"{name} counters reset at {time.strftime('%H:%M:%S')}" if self._ok(r)
                                 else f"{name} counters: {r['reply']}")
        self.state_dirty = True

    async def _meters_message(self, m):
        """Page message {type: "meters", interval_s} sets the update interval (0 switches the meters off), and
        {type: "meters", action: "reset"} starts Leq, the largest levels and the holds again."""
        if m.get("action") == "reset":
            r = await self._cmd(MT.CMD_METERS_RESET)
            self.meters_message = "Leq and holds started again" if self._ok(r) else f"reset refused: {r['reply']}"
            self.state_dirty = True
            return
        if "interval_s" in m:
            interval = _num(m["interval_s"], self.meters_interval)
            r = await self._cmd(MT.CMD_METERS_SET, args=(interval,))
            if self._ok(r):  # an interval the engine refuses is not kept, so the page's select returns to the one in force
                self.meters_interval = interval
                self.meters_message = ""
            else:
                self.meters_message = f"interval refused: {r['reply']}"
            self.state_dirty = True

    async def _send_lockin(self, t):
        """Forwards new lock-in stream frames (binary kind 4, channel-major) at every pass and the snapshot (JSON
        type \"lockin\") at most ten times a second."""
        if "lockin" not in self.results.slots:
            return
        if t >= self.t_lockin:
            self.t_lockin = t + 0.1
            snap = self.lockin.read_snapshot(self.results)
            if snap is not None:  # the calibration's factor per demodulator, null without one (Section 22.6)
                for d, cal in zip(snap["demods"], self.calibration.lockin_cal(snap["demods"],
                                                                              self.lockin_cfg["demods"])):
                    d["cal"] = cal
                snap["calibration"] = self.calibration.cal.get("name", "")
            if snap is not None and self._wanted("lockin"):
                await self._broadcast(json.dumps(snap), "lockin")
            if snap is not None:
                await self.impedance.on_lockin(snap)  # the impedance page's spot mode (interfaces.md, Section 13.1)
        got = self.lockin.poll_stream()
        if got is not None:
            self.files.lockin_history.add(*got)  # kept for /api/trace/lockin_stream.csv (scm_client.filesweb)
        if got is not None and self._wanted("lockin"):
            first, rate, data = got
            frames, ch = data.shape
            await self._broadcast(HEADER.pack(KIND_LOCKIN, ch, frames, 0, first / rate, 1.0 / rate) +
                                  np.ascontiguousarray(data.T, dtype="<f4").tobytes(), "lockin")

    # ---- the offset Delta (framework_plan.md, Sections 24.3 to 24.5; interfaces.md, Section 8) ----------------------

    def _stream_keys(self):
        """(input key, output key): each the stream's mapping name, generation and session, or None. Delta belongs to
        one pair of sessions; a reopen of either stream changes its key."""
        keys = []
        for slot in (self._input_slot, self._output_slot):
            i, st = slot() if self.state is not None else (None, None)
            keys.append(None if i is None else
                        [_text(st["stream_mapping"]), int(st["generation"]), int(st["session"])])
        return keys

    def _delta_state(self):
        d = dict(self.delta)
        d.update(self.delta_cfg)
        k_in, k_out = self._stream_keys()
        d["stale"] = d["source"] != "none" and (d["in_key"] != k_in or d["out_key"] != k_out)
        d["rate"] = float(self.stream.rate) if self.stream is not None else 0.0
        return d

    async def _set_delta(self, frames, source, **extra):
        """Sets Delta in the engine (code 35, for the generator trigger and the lock-in) and in the record."""
        r = await self._cmd(L.CMD_DELTA_SET, args=(float(frames),))
        if not self._ok(r):
            self.delta["message"] = f"the engine refused the offset: {r['reply']}"
            return False
        self.scope_cfg["delta"] = float(frames)
        k_in, k_out = self._stream_keys()
        self.delta.update({"frames": float(frames), "source": source, "in_key": k_in, "out_key": k_out,
                           "set_at": time.time(), "quality": None, "ratio": None, "coarse": None,
                           "queue_ms": None, "outside_ms": None, "loop_ms": None, "crossover_hz": None})
        self.delta.update(extra)
        self.state_dirty = True
        return True

    async def _delta_message(self, m):
        """Page message {type: "delta", action: "measure" | "set", ...}: measure from a noise burst with the settings
        level_db, seconds, outputs (mask, 0 all) and input (channel), or set `frames` by hand."""
        c = self.delta_cfg
        if "level_db" in m:
            c["level_db"] = min(-6.0, max(-60.0, _num(m["level_db"], c["level_db"])))
        if "seconds" in m:
            c["seconds"] = min(2.0, max(0.1, _num(m["seconds"], c["seconds"])))
        if "outputs" in m:
            c["outputs"] = int(_num(m["outputs"], c["outputs"]))
        if "input" in m:
            c["input"] = max(0, int(_num(m["input"], c["input"])))
        act = m.get("action")
        if act == "set":
            if self.engine is None:
                self.delta["message"] = "no engine"
                return
            f = _num(m.get("frames"), float("nan"))
            if not math.isfinite(f):
                self.delta["message"] = "the offset must be a number of frames"
                return
            if await self._set_delta(f, "hand"):
                self.delta["message"] = f"offset set by hand: {f:.3f} frames"
        elif act == "measure" and not self.delta["measuring"]:
            self.delta["measuring"] = True
            self.delta["message"] = "measuring: a noise burst plays"
            self.state_dirty = True
            self._spawn(self._delta_measure())

    async def _delta_measure(self):
        """The loopback probe's method (scm_client.delta): a white-noise burst on the chosen outputs from a free source
        number, its output frames correlated with the input frames round the coarse offset from the time stamps."""
        c = self.delta_cfg
        in_s = out_s = None
        try:
            if self.engine is None or self.state is None:
                self.delta["message"] = "no engine"
                return
            i, si = self._input_slot()
            o, so = self._output_slot()
            if i is None or o is None:
                self.delta["message"] = "the offset needs an input and an output stream"
                return
            in_s = StreamMapping(_text(si["stream_mapping"]))
            out_s = StreamMapping(_text(so["stream_mapping"]))
            rate = in_s.rate
            if out_s.rate != rate:
                self.delta["message"] = f"the output runs at {out_s.rate} Hz and the input at {rate} Hz"
                return
            if c["input"] >= in_s.channels:
                self.delta["message"] = f"the input has {in_s.channels} channels"
                return
            mask = c["outputs"] & ((1 << out_s.channels) - 1)
            out_ch = (mask & -mask).bit_length() - 1 if mask else 0
            free = [k for k in range(INPUT_SLOT0 - 1, -1, -1)  # not the inputs' slots
                    if not self.sources[k]["on"] and not (self.source_playing >> k) & 1]
            if not free:
                self.delta["message"] = "every source number is in use; stop one to measure the offset"
                return
            k = free[0]
            amp = 10.0 ** (c["level_db"] / 20.0) / math.sqrt(2.0)  # rms, referred to a full-scale sine
            ramp = 0.005
            r = await self._cmd(L.CMD_SOURCE_SET, target=k, args=(0.0, amp, 0.5, 0.0, 0.0, ramp, 0.0, 0.0),
                                iargs=(L.SOURCE_KINDS["white"], mask, DELTA_SEED, 0))
            if not self._ok(r):
                self.delta["message"] = f"the burst could not start: {r['reply']}"
                return
            start = int(r["results"][0]) + int(ramp * rate)
            await asyncio.sleep(c["seconds"])
            await self._cmd(L.CMD_SOURCE_OFF, target=k)
            frames = max(int(c["seconds"] * rate) - 2 * int(ramp * rate), int(0.05 * rate))
            coarse = delta_est.coarse_offset(out_s, in_s, rate)
            if coarse is None:
                self.delta["message"] = "no time stamps in the rings yet"
                return
            guard = max(4, int(DELTA_GUARD_S * rate))
            res = None
            for window_s in DELTA_WINDOWS_S:
                window = int(window_s * rate)
                need = start + frames // 4 + frames // 2 + int(round(coarse)) + window + 1
                t0 = time.monotonic()
                while in_s.write_count() < need and time.monotonic() - t0 < 5.0:
                    await asyncio.sleep(0.05)
                res = delta_est.fine_offset(out_s, in_s, out_ch, c["input"], start, frames, coarse, window, guard)
                # widen when the peak is at the edge or not clear: a peak far outside the window leaves only noise
                # inside it, whose largest value need not lie at the edge
                if res is not None and not res["at_edge"] and res["ratio"] >= DELTA_ACCEPT_RATIO:
                    break
            if res is None:
                self.delta["message"] = "the burst's frames were not found in both rings"
                return
            if res["at_edge"]:
                self.delta["message"] = "the peak lies more than 1 s from the coarse offset; is the output connected?"
                return
            info = dict(quality=res["quality"], ratio=res["ratio"], coarse=coarse,
                        next_ms=1e3 * res["next_from_peak"] / rate)
            if res["ratio"] < DELTA_ACCEPT_RATIO:
                self.delta.update(info)
                self.delta["message"] = (f"not accepted: the peak is {res['ratio']:.2f} times the next, below "
                                         f"{DELTA_ACCEPT_RATIO:g}, at {res['delta']:.3f} frames, "
                                         f"{(res['delta'] - coarse) / rate * 1e3:.1f} ms beyond the time stamps; the "
                                         f"next peak lies {info['next_ms']:+.2f} ms from it; offset unchanged")
                return
            t_q = delta_est.output_queue(out_s, rate)
            if t_q is not None:  # the loop delay of Eq. (41) and the crossover of Eq. (42) (Section 24.1)
                loop, fc = delta_est.loop_estimate(t_q, (res["delta"] - coarse) / rate)
                info.update(queue_ms=1e3 * t_q, outside_ms=1e3 * (res["delta"] - coarse) / rate, loop_ms=1e3 * loop,
                            crossover_hz=fc)
            if await self._set_delta(res["delta"], "measured", **info):
                self.delta["message"] = (f"measured {res['delta']:.3f} frames ({1e3 * res['delta'] / rate:.3f} ms); "
                                         f"{(res['delta'] - coarse) / rate * 1e3:.1f} ms beyond the time stamps")
        except (EngineGone, FileNotFoundError, ValueError, OSError) as e:
            self.delta["message"] = f"measurement failed: {e}"
        finally:
            for st in (in_s, out_s):
                if st is not None:
                    st.close()
            self.delta["measuring"] = False
            self.state_dirty = True

    async def _lockin_message(self, m):
        """Page message {type: \"lockin\", action, index, settings}: action set, off, autophase or reset for
        demodulator `index`, pll_set or pll_off for PLL `index` (commands 50 to 55), fast_set or fast_off for fast
        demodulator `index`, ctl_set or ctl_off for the controller (commands 56 to 59), stats with `window` (s) and
        `reset` for every demodulator's statistics (command 65)."""
        c = self.lockin_cfg
        act = m.get("action")
        j = int(_num(m.get("index"), 0))
        st = m.get("settings") or {}

        def merged(rec):  # the stored settings with the page's, typed as stored; applied only when accepted
            out = dict(rec)
            for k, v in st.items():
                if k in rec and k != "on":
                    out[k] = v if isinstance(rec[k], str) else type(rec[k])(_num(v, rec[k]))
            return out

        def say(panel, text):
            c["messages"][panel] = text
            c["message"] = text

        def refused(r, was_on):
            return f"refused: {r['reply']}" + ("; the settings in force stay" if was_on else "")
        if "rate" in m:
            c["rate"] = max(1.0, _num(m.get("rate"), c["rate"]))
        if "means" in m:
            c["means"] = 1 if int(_num(m.get("means"), c["means"])) == 1 else 2
        if "history_s" in m:  # the length of the lock-in history kept for download (scm_client.filesweb)
            self.files.set_lockin_history(_num(m["history_s"], self.files.lockin_history.seconds))
        if act == "stats":  # the statistics window of all demodulators, and a new start of the statistics
            window = _num(m.get("window"), 0.0)
            window = window if window > 0 else 0.0
            reset = bool(m.get("reset"))
            r = await self._cmd(LK.CMD_LOCKIN_STATS, 0, (window,), (1 if reset else 0,))
            if self._ok(r) or r.get("reply") == "no lock-in":  # with no demodulator running the setting is kept
                if window > 0:
                    c["stats_window"] = window
                    for d in c["demods"]:
                        d["window"] = window
            say("stats", f"statistics: {r['reply']}")
        elif act in ("set", "off", "autophase", "reset") and 0 <= j < LK.MAX_DEMODS:
            d = c["demods"][j]
            if act == "set":
                nd = merged(d)
                nd["window"] = c["stats_window"]  # one window for all: the statistics setting, not the demodulator's
                args, iargs = LK.demod_command(dict(nd, rate=c["rate"], means=c["means"]))
                r = await self._cmd(LK.CMD_LOCKIN_SET, j, args, iargs)
                if self._ok(r):
                    res = r["results"]
                    d.update(nd, on=True, enbw=float(res[0]), settle_s=float(res[1]))
                    say("demod", f"demodulator {j + 1}: ENBW {res[0]:.4f} Hz, settles in {res[1]:.2f} s, "
                                 f"output rate {res[2]:.1f} Sa/s")
                    if c["means"] != c["means_applied"]:
                        # a change of the means started every filter again and changed every demodulator's noise
                        # bandwidth and settling time: the others that are on are set again, as they were, for theirs
                        c["means_applied"] = c["means"]
                        for i, o in enumerate(c["demods"]):
                            if i == j or not o["on"]:
                                continue
                            a2, i2 = LK.demod_command(dict(o, rate=c["rate"], means=0))
                            r2 = await self._cmd(LK.CMD_LOCKIN_SET, i, a2, i2)
                            if self._ok(r2):
                                o.update(enbw=float(r2["results"][0]), settle_s=float(r2["results"][1]))
                else:
                    say("demod", f"demodulator {j + 1}: {refused(r, d['on'])}")
            else:
                code = {"off": LK.CMD_LOCKIN_OFF, "autophase": LK.CMD_LOCKIN_AUTOPHASE,
                        "reset": LK.CMD_LOCKIN_RESET}[act]
                r = await self._cmd(code, j)
                if self._ok(r):
                    if act == "off":
                        d["on"] = False
                    elif act == "autophase":
                        d["phase_deg"] = math.degrees(r["results"][0])
                say("demod", f"demodulator {j + 1}: {self._said(r)}")
        elif act in ("pll_set", "pll_off") and 0 <= j < LK.MAX_PLLS:
            p = c["plls"][j]
            if act == "pll_set":
                np_ = merged(p)
                r = await self._cmd(LK.CMD_PLL_SET, j, (np_["f_start"], np_["bandwidth"], np_["lock_limit"],
                                                        np_["min_amplitude"]), (np_["channel"],))
                if self._ok(r):
                    p.update(np_, on=True)
                say("pll", f"PLL {j + 1}: {r['reply'] if self._ok(r) else refused(r, p['on'])}")
            else:
                r = await self._cmd(LK.CMD_PLL_OFF, j)
                if self._ok(r):
                    p["on"] = False
                say("pll", f"PLL {j + 1}: {self._said(r)}")
        elif act in ("fast_set", "fast_off") and 0 <= j < LK.MAX_FAST:  # feedback (Section 16.6)
            fs = c["fast"][j]
            if act == "fast_set":
                nf = merged(fs)
                args, iargs = LK.fast_command(nf)
                r = await self._cmd(LK.CMD_FAST_SET, j, args, iargs)
                if self._ok(r):
                    res = r["results"]
                    fs.update(nf, on=True)
                    say("fast", f"fast demodulator {j + 1}: ENBW {res[0]:.4f} Hz, settles in {res[1]:.2f} s")
                else:
                    say("fast", f"fast demodulator {j + 1}: {refused(r, fs['on'])}")
            else:
                r = await self._cmd(LK.CMD_FAST_OFF, j)
                if self._ok(r):
                    fs["on"] = False
                say("fast", f"fast demodulator {j + 1}: {self._said(r)}")
        elif act in ("ctl_set", "ctl_off"):
            cc = c["ctl"]
            if act == "ctl_set":
                nc = merged(cc)
                args, iargs = LK.ctl_command(nc)
                r = await self._cmd(LK.CMD_CTL_SET, 0, args, iargs)
                if self._ok(r):
                    cc.update(nc, on=True)
                say("ctl", f"controller: {r['reply'] if self._ok(r) else refused(r, cc['on'])}")
            else:
                r = await self._cmd(LK.CMD_CTL_OFF, 0)
                if self._ok(r):
                    cc["on"] = False
                say("ctl", f"controller: {self._said(r)}")

    # ---- the loop ---------------------------------------------------------------------------------------------------

    async def _poll_sources(self):
        r = await self._cmd(L.CMD_SOURCE_STATUS)
        if self._ok(r):
            playing = int(r["results"][0])
            bits = int(r["results"][2]) if len(r["results"]) > 2 else None  # slots with a filter (Section 25.3)
            if bits != self.gf_bits:
                self.gf_bits = bits
                self.state_dirty = True
            if playing != self.source_playing:
                self.source_playing = playing
                for k, s in enumerate(self.sources):
                    if s["on"] and not playing >> k & 1:
                        s["on"] = False  # a sweep played once has ended
                        s["message"] = "ended"
                self.state_dirty = True

    async def _poll_pass(self):
        """The pass-through's status (code 45, targets 0 and 1) while a pass-through source plays."""
        p = self.passthrough
        if not any(s["on"] and s["kind"] == "pass" for s in self.sources):
            if p["state"] != "off":
                p.update(state="off", L=None, D=None, latency_now_ms=None, headroom_ms=None, headroom_min_ms=None,
                         drift=None, least=None)
                self.state_dirty = True
            return
        r0 = await self._cmd(L.CMD_PASS_STATUS, target=0)
        r1 = await self._cmd(L.CMD_PASS_STATUS, target=1)
        if not (self._ok(r0) and self._ok(r1)):
            return
        o, s = self._output_slot()
        fs = float(s["sample_rate"]) if o is not None and float(s["sample_rate"]) > 0 else 48000.0
        st = L.PASS_STATES.get(int(r0["results"][0]), "?")
        ms = 1000.0 / fs
        playing = st == "playing"
        p.update(state=st, missing=int(r0["results"][3]),
                 L=int(r0["results"][1]) if playing or st == "refused" else None,
                 D=float(r0["results"][2]) if playing else None,
                 latency_now_ms=float(r0["results"][2]) * ms if playing else None,
                 least=int(r1["results"][0]) if st != "off" else None,
                 headroom_ms=float(r1["results"][1]) * ms if playing else None,
                 headroom_min_ms=float(r1["results"][2]) * ms if playing else None,
                 drift=int(r1["results"][3]) if playing else None,
                 delta_measured=self.delta.get("source", "none") != "none")
        self.state_dirty = True

    async def _pass_send(self):
        p = self.passthrough
        r = await self._cmd(L.CMD_PASS_SET, args=(p["margin_ms"] / 1000.0, p["latency_ms"] / 1000.0,
                                                  p["gain_limit_db"]))
        return r

    async def _pass_message(self, m):
        """The pass-through's settings from the page (code 44): margin, latency (0: the least) and gain limit. The
        engine measures the offset again; the gain limit holds for the pass-through sources started after it."""
        p = self.passthrough
        old = {k: p[k] for k in ("margin_ms", "latency_ms", "gain_limit_db")}
        for key in old:
            if key in m:
                p[key] = _num(m[key], p[key])
        if self.engine is None:
            p["message"] = "no engine"
            return
        r = await self._pass_send()
        if not self._ok(r):
            p.update(old)
        p["message"] = self._said(r)
        self.state_dirty = True

    def _pass_state(self):
        """The pass-through's settings and status, with the warning of an acoustic loop: an input that is a
        microphone and an output that is a loudspeaker, by their names (interfaces.md, Section 23.4)."""
        d = dict(self.passthrough)
        acoustic = False
        if self.state is not None:
            i, si = self._input_slot()
            o, so = self._output_slot()
            if i is not None and o is not None:
                acoustic = ("microphone" in _text(si["device_name"]).lower() and
                            "speaker" in _text(so["device_name"]).lower())
        d["acoustic"] = acoustic
        return d

    async def _poll_fra(self):
        self.fra_polling = True
        try:
            mapping = self.results
            reply = await self._cmd(L.CMD_FRA_STATUS)
            if mapping is not self.results or not self._ok(reply):
                return
            run, phase, done, total = map(int, reply["results"])
            if FRA_STATES[phase] != self.fra_phase:
                self.fra_phase = FRA_STATES[phase]
                self.state_dirty = True
            status = json.dumps({"type": "fra_status", "run": run, "phase": FRA_STATES[phase],
                                 "done": done, "total": total, "message": reply["reply"]})
            result = mapping.read("fra", self.fra_result_number)
            if result is not None:
                self.fra_result_number = result.number
                run_id, level, settle, dwell, offset, out, response, ref, normalized = FRA_INFO.unpack_from(
                    result.raw, 152)
                rows = np.array(result.values, dtype=float)
                measured = rows.copy()
                filtered = bool(result.flag_set & L.RESF_FILTERED)
                if filtered:
                    rows = self._fra_unfilter(rows, int(response), int(ref), bool(normalized))
                corrected = self.calibration.fra_correct(rows, int(response), int(ref), filtered)  # Section 22.2
                if normalized and corrected is not rows:  # the equaliser's part relative to 1 kHz, as the result's
                    corrected = _renormalize(corrected, self.calibration.eq_response(int(response), [1000.0])[0]
                                             / (self.calibration.eq_response(int(ref), [1000.0])[0] if int(ref) >= 0
                                                else 1.0))
                rows = _thd_follows(measured, corrected)
                values = [[float(v) if math.isfinite(v) else None for v in row] for row in rows]
                self.fra_result = json.dumps({"type": "fra_result", "run": run_id, "level_dbfs": level,
                                             "settle_ms": 1000 * settle, "dwell_ms": 1000 * dwell,
                                             "offset_frames": offset, "sample_rate": result.sample_rate,
                                             "output": out, "response": response, "reference": ref,
                                             "normalized": bool(normalized), "rows": values,
                                             "filtered": filtered}, allow_nan=False)
                await self._broadcast(self.fra_result, "fra")
                await self.impedance.on_fra_result(run_id, values, {"reference": ref, "response": response})
            if "impulse" in mapping.slots:
                captured = mapping.read("impulse", self.impulse_number)
                if captured is not None:
                    self.impulse_number = captured.number
                    self.impulse = ImpulseResponse(captured)
                    self.impulse.filtered = bool(captured.flag_set & L.RESF_FILTERED)  # its gate needs no equaliser
                    # on the filtered input its gated spectrum is divided by the filter's response as it was set for
                    # this measurement (Section 20.4), so a later change of the filter does not change the result
                    self.impulse.unfilter = (self._filter_ratio(int(self.impulse.response), int(self.impulse.reference))
                                             if self.impulse.filtered else None)
                    self.fra_gated = None  # a gate of the earlier impulse no longer applies
                    await self._broadcast(json.dumps(self.impulse.message()), "fra")
            if self.cached.get("fra") != status:
                await self._send_frame("fra", status)
                await self.impedance.on_fra_status(json.loads(status))
        finally:
            self.fra_polling = False

    def _filter_ratio(self, response, ref):
        """H_response / H_reference of the input filter as it is set now (H_reference = 1 against the generator), as a
        function of the frequency, for a result measured on the filtered input."""
        d_resp, d_ref, fs = self.filt_design.get(response), self.filt_design.get(ref) if ref >= 0 else None, self.filt_fs

        def ratio(f):
            f = np.atleast_1d(np.asarray(f, dtype=float))
            hr = IF.response(d_resp, f, fs) if d_resp is not None and fs > 0 else np.ones(f.shape, dtype=complex)
            hq = IF.response(d_ref, f, fs) if d_ref is not None and fs > 0 else np.ones(f.shape, dtype=complex)
            return hr / hq
        return ratio

    def _fra_unfilter(self, rows, response, ref, normalized=False):
        """An FRA result measured on the filtered input, divided by the filter's known response (Section 20.4):
        H1 and H2 by H_response / H_reference (H_reference = 1 against the generator), relative to its value at 1 kHz
        when the result is normalized there; the harmonics' levels relative to the fundamental by |H(f)| / |H(k f)|.
        The THD row follows the corrected harmonics afterwards (_thd_follows)."""
        f = rows[0]
        ok = np.isfinite(f) & (f > 0)
        fv = np.where(ok, f, 1.0)
        hr = self._filter_correction(response, fv)
        hq = self._filter_correction(ref, fv) if ref >= 0 else np.ones_like(hr)
        h = hr / hq
        if normalized:  # the result is H(f) / H(1 kHz): the filter's part divides out as H_f(f) / H_f(1 kHz)
            h = h / self._filter_ratio(response, ref)(1000.0)[0]
        out = rows.copy()
        db = 20 * np.log10(np.maximum(np.abs(h), 1e-300))
        deg = np.degrees(np.angle(h))
        for gain_row, phase_row in ((1, 2), (3, 4)):
            out[gain_row] = np.where(ok, rows[gain_row] - db, rows[gain_row])
            ph = rows[phase_row] - deg
            out[phase_row] = np.where(ok, (ph + 180.0) % 360.0 - 180.0, rows[phase_row])
        for k, row in ((2, 7), (3, 8), (4, 9)):
            hk = self._filter_correction(response, np.minimum(k * fv, 0.4999 * self.filt_fs))
            corr = 20 * np.log10(np.maximum(np.abs(hr), 1e-300)) - 20 * np.log10(np.maximum(np.abs(hk), 1e-300))
            out[row] = np.where(ok & (k * fv < 0.5 * self.filt_fs), rows[row] + corr, rows[row])
        return out

    async def _fra_message(self, m):
        ws = m.get("_socket")
        if ws not in self._wanted("fra"):
            return
        action = m.get("action")
        if action in ("level_start", "level_cancel"):
            await self._level_message(m, ws, action)
            return
        if action == "start" and self.level_task is not None:
            await self._broadcast(json.dumps({"type": "fra_reply", "action": "start", "ok": False,
                                              "message": "A level sweep is running: cancel it first.",
                                              "warning": "", "run": None, "total": None}), sockets=[ws])
            return
        if action == "gate":
            impulse = self.impulse
            revision = m.get("revision")
            if impulse is None or impulse.run != m.get("run"):
                result = {"type": "fra_gate", "error": "The impulse response is no longer available."}
            else:
                try:
                    result = await asyncio.to_thread(impulse.gate, _num(m.get("start_ms"), math.nan),
                                                     _num(m.get("end_ms"), math.nan), _num(m.get("taper_ms"), math.nan),
                                                     m.get("at_peak") is True)
                except ValueError as e:
                    result = {"type": "fra_gate", "error": str(e)}
            if "error" not in result and getattr(impulse, "unfilter", None) is not None:
                result = _gate_divide(result, impulse.unfilter)  # the filtered input's own filter (Section 20.4)
            if "error" not in result:  # on the raw input, the equaliser's ratio as for the stepped sine (Section 22.2)
                result = self.calibration.gate_correct(result, getattr(impulse, "filtered", False))
                self.fra_gated = result
            await self._broadcast(json.dumps({**result, "revision": revision}, allow_nan=False), sockets=[ws])
            return
        if action == "cancel":
            reply = await self._cmd(L.CMD_FRA_CANCEL)
            if self._ok(reply) and not self.fra_polling and self.results is not None and "fra" in self.results.slots:
                self._spawn(self._poll_fra())
        elif action == "start":
            args = tuple(_num(m.get(k), 0.0) for k in ("low_hz", "high_hz", "dbfs"))
            swept = m.get("method") == "impulse"
            if swept:
                args += (_num(m.get("sweep_s"), 0.0), _num(m.get("tail_s"), 0.0),
                         _num(m.get("trigger_level"), 0.05), _num(m.get("excitation"), 0.0),
                         _num(m.get("order"), 15.0))
            else:
                args += (_num(m.get("settle_ms"), 0.0) / 1000, _num(m.get("dwell_ms"), 0.0) / 1000,
                         float(m.get("normalize") is True))
            warning = ""
            try:
                channels = tuple(int(m[k]) for k in ("output", "response", "reference"))
                iargs = (int(m.get("repeats", 4)) if swept else int(m["points"]), *channels)
                if any(abs(v) > 2**31 - 1 for v in iargs):
                    raise ValueError("index out of range")
                # The outputs: the page's mask, else the shared setting; the output argument carries the mask in its
                # high 32 bits and the lowest output (the reference channel) in its low bits (Section 5).
                mask = int(m["outputs"]) if m.get("outputs") else self.fra_outputs
                mask &= 0xFFFFFFFF
                if not mask:
                    raise ValueError("no output")
                lowest = (mask & -mask).bit_length() - 1
                packed = (mask << 32) | lowest
                # On the filtered input when the page asks (interfaces.md, Section 20.4); the result is then divided by
                # the filter's response below.
                self.fra_filtered = m.get("filtered") is True and bool(self.filt_applied)
                if self.fra_filtered:
                    packed |= L.FRA_FILTERED_BIT
                if packed >= 1 << 63:
                    packed -= 1 << 64
                iargs = (iargs[0], packed, iargs[2], iargs[3])
                self.fra_outputs = mask
                warning = self._fra_warning(mask)
            except (TypeError, ValueError, KeyError, OverflowError):
                reply = {"status": -1, "result_code": -1, "reply": "Invalid measurement settings.", "results": []}
            else:
                reply = await self._cmd(L.CMD_FRA_SWEEP_START if swept else L.CMD_FRA_START, args=args, iargs=iargs)
                self.state_dirty = True
        else:
            return
        ok = self._ok(reply)
        await self._broadcast(json.dumps({"type": "fra_reply", "action": action, "ok": ok,
                                          "message": reply["reply"],
                                          "warning": warning if action == "start" and ok else "",
                                          "run": int(reply["results"][0]) if ok and action == "start" else None,
                                          "total": int(reply["results"][1]) if ok and action == "start" else None}),
                              sockets=[ws])

    # ---- distortion against level (interfaces.md, Section 21) -----------------------------------------------------
    async def _level_message(self, m, ws, action):
        """The FRA page's requests about distortion against level."""
        run = total = None
        if action == "level_cancel":
            if self.level_task is not None and self.level_cancel is None:
                self.level_cancel = "cancel"
            ok, message = True, "Cancelling the level sweep."
        else:
            ok, message, run, total = self._level_start(m)
        await self._broadcast(json.dumps({"type": "fra_reply", "action": action, "ok": ok, "message": message,
                                          "warning": "", "run": run, "total": total}), sockets=[ws])

    def _level_start(self, m):
        if self.engine is None or self.stream is None:
            return False, "No engine or no input stream.", None, None
        if self.level_task is not None:
            return False, "A level sweep is already running.", None, None
        if self.fra_phase in ("aligning", "measuring", "analyzing"):
            return False, "An FRA measurement is running.", None, None
        try:
            lv = LS.levels(_num(m.get("start_dbfs"), math.nan), _num(m.get("stop_dbfs"), math.nan),
                           _num(m.get("step_db"), math.nan))
            freq = _num(m.get("freq_hz"), math.nan)
            settle = _num(m.get("settle_ms"), math.nan) / 1000.0
            dwell = _num(m.get("dwell_ms"), math.nan) / 1000.0
            response = int(m.get("response", 0))
            mask = (int(m["outputs"]) if m.get("outputs") else self.fra_outputs) & 0xFFFFFFFF
        except (TypeError, ValueError, KeyError) as e:
            return False, f"Invalid level-sweep settings: {e}.", None, None
        fs = float(self.stream.rate)
        mc = self.meas_cfg
        f_lo, f_hi = float(mc["f_lo"]), min(float(mc["f_hi"]), fs / 2)
        if not (math.isfinite(freq) and f_lo < freq < f_hi):
            return False, f"The frequency must lie inside the measurement band, {f_lo:g} to {f_hi:g} Hz.", None, None
        if not (0.01 <= settle <= 5.0 and 0.05 <= dwell <= 5.0):
            return False, "Settle must be 10 to 5000 ms and the dwell 50 to 5000 ms.", None, None
        if not 0 <= response < self.stream.channels:
            return False, "No such input.", None, None
        if not mask:
            return False, "No output chosen.", None, None
        self.level_run += 1
        self.level_cancel = None
        self.fra_outputs = mask
        cfg = {"run": self.level_run, "levels": lv, "freq_hz": freq, "outputs": mask, "response": response,
               "settle_s": settle, "dwell_s": dwell, "f_lo": f_lo, "f_hi": f_hi, "harmonics": int(mc["harmonics"])}
        task = asyncio.ensure_future(self._level_sweep(cfg))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        self.level_task = task
        return True, f"Level sweep of {len(lv)} levels started.", self.level_run, len(lv)

    async def _level_sweep(self, cfg):
        """Tone 0 at each level in turn; after the settling time, a block of the raw response input of the dwell's
        length, measured as the main page measures a spectrum. The tone's own settings come back at the end, unless
        Stop output ended the sweep."""
        run, lv, freq, mask, ch = cfg["run"], cfg["levels"], cfg["freq_hz"], cfg["outputs"], cfg["response"]
        stream = self.stream
        fs = float(stream.rate)
        settle_n, dwell_n = int(round(cfg["settle_s"] * fs)), int(round(cfg["dwell_s"] * fs))
        saved = {k: self.tone.get(k) for k in ("on", "freq_hz", "dbfs", "channels", "phase_deg")}
        points, phase, message = [], "failed", ""
        self.tone["message"] = "in use by the level sweep on the FRA page"
        self.state_dirty = True

        async def status(ph, msg):
            self.level_status = json.dumps({"type": "fra_level_status", "run": run, "phase": ph, "done": len(points),
                                            "total": len(lv), "message": msg})
            await self._broadcast(self.level_status, "fra")

        try:
            await status("measuring", "Measuring distortion against level.")
            for level in lv:
                if self.level_cancel is not None:
                    break
                r = await self._cmd(L.CMD_TONE_SET, target=0, args=(freq, 10.0 ** (level / 20.0), 0.0), iargs=(mask,))
                if not self._ok(r):
                    message = f"The tone was refused at {level:g} dBFS: {self._said(r)}."
                    break
                if self.stream is not stream:
                    message = "The input stream changed during the sweep."
                    break
                first = stream.write_count() + settle_n
                end = first + dwell_n
                deadline = time.monotonic() + 3.0 * (settle_n + dwell_n) / fs + 2.0
                while stream.write_count() < end and self.level_cancel is None and time.monotonic() < deadline:
                    await asyncio.sleep(0.02)
                if self.level_cancel is not None:
                    break
                # With the compensation on, the block is read as the compensated input would read it: through the
                # input's equaliser, from a pre-roll taken out of the settling time (Section 22.2).
                pre = min(settle_n, int(0.2 * fs)) if self.calibration.eq_sos(ch) is not None else 0
                x = copy_range(stream, first - pre, end)
                if x is None:
                    message = f"The input frames at {level:g} dBFS were not available (late or overwritten)."
                    break
                clipped = bool(np.max(np.abs(x[pre:, ch])) >= 0.999)  # at the converter, before any equaliser
                y = self.calibration.compensate(ch, x[:, ch], pre)
                m = await asyncio.to_thread(LS.measure_point, y, fs, freq, cfg["f_lo"], cfg["f_hi"], cfg["harmonics"])
                points.append(LS.point_record(level, m, clipped))
                await status("measuring", f"Measured {len(points)} of {len(lv)} levels.")
                if clipped:
                    phase, message = "complete", f"Stopped: the input clipped at {level:g} dBFS."
                    break
            else:
                phase, message = "complete", "Measurement complete."
            if self.level_cancel == "cancel":
                phase, message = "cancelled", "Measurement cancelled."
            elif self.level_cancel == "stop":
                phase, message = "cancelled", "Stopped by Stop output."
            elif self.level_cancel == "engine":
                phase, message = "failed", "The engine went away."
        except Exception as e:  # noqa: BLE001 - the page is told, and the tone is restored below
            phase, message = "failed", f"The level sweep failed: {e}"
        finally:
            try:
                if self.level_cancel not in ("stop", "engine") and self.engine is not None:
                    if saved["on"]:
                        await self._cmd(L.CMD_TONE_SET, target=0,
                                        args=(saved["freq_hz"], 10.0 ** (saved["dbfs"] / 20.0),
                                              math.radians(saved.get("phase_deg") or 0.0)),
                                        iargs=(saved["channels"],))
                    else:
                        await self._cmd(L.CMD_TONE_OFF, target=0)
            finally:
                self.tone["message"] = ""
                self.state_dirty = True
                self.level_result = json.dumps({
                    "type": "fra_level_result", "run": run, "freq_hz": freq, "response": ch, "outputs": mask,
                    "band_hz": [cfg["f_lo"], cfg["f_hi"]], "settle_ms": 1000 * cfg["settle_s"],
                    "dwell_ms": 1000 * cfg["dwell_s"], "sample_rate": fs, "points": points, "phase": phase,
                    "message": message}, allow_nan=False)
                self.level_task = None
                await self._broadcast(self.level_result, "fra")
                await status(phase, message)

    async def pump(self):
        t_retry = t_state = t_readout = t_check = t_sources = t_out = t_fra = t_rec = 0.0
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
                        self._check_output()
                        self._check_genfilters()
                        self._read_events()
                    if t >= t_sources and self._output_slot()[0] is not None:
                        t_sources = t + 1.0
                        self._spawn(self._poll_sources())
                        self._spawn(self._poll_pass())
                    if (t >= t_fra and not self.fra_polling and (self._wanted("fra") or self._wanted("impedance")) and
                            self.results is not None and "fra" in self.results.slots):
                        t_fra = t + 0.25
                        self._spawn(self._poll_fra())
                    if self.reader is not None:
                        self._read()
                        if self.running and self.sockets:
                            await self._send_traces()
                        if self.results is not None:  # also without a page: the lock-in history keeps filling
                            await self._send_lockin(t)
                            await self._send_meters()
                            self._read_filter_slot()
                        if self.sockets and t >= t_readout:
                            t_readout = t + 0.2
                            await self._broadcast(self._readout())
                    if self.outmon is not None:
                        self.outmon.poll()
                        await self._send_preview()
                        if t >= t_out:
                            t_out = t + 0.2
                            out_socks = [ws for ws in self.sockets if self.views.get(ws, set()) & set(OUT_VIEWS)]
                            await self._broadcast(self._out_readout(), sockets=out_socks)
            except (EngineGone, FileNotFoundError, ValueError) as e:
                self._disconnect(str(e))
            if self.recordings.watch and t >= t_rec:  # recordings started here with an export: export those that ended
                t_rec = t + 1.0
                self._spawn(self.recordings.export_ended())
            if self.recordings.changed:  # a recording registered, failed to start or was exported
                self.recordings.changed = False
                self.state_dirty = True
            if self.sockets and (self.state_dirty or t >= t_state):
                t_state = t + 1.0
                self.state_dirty = False
                await self._broadcast(self._state_message())
            await asyncio.sleep(max(0.0, self.period - (time.monotonic() - t)))

    # ---- messages from the page ---------------------------------------------------------------------------------------

    async def handle(self, m):
        kind = m.get("type")
        if kind == "scope":
            await self._scope_message(m)
        elif kind == "persist":
            await self._persist_message(m)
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
            if ws is not None and ws in self.sockets:  # not a page given up by its PageSender
                old = self.views.get(ws, set())
                self.views[ws] = {v for v in VIEWS if m.get(v, v in DEFAULT_VIEWS)}  # lockin, out_*: when asked for
                self.sent_scope = self.sent_spec = None
                for v in self.views[ws] - old:  # the latest trace of a view just asked for, at once
                    if v in self.cached and v != "spectrogram":
                        await self._broadcast(self.cached[v], sockets=[ws])
                if "fra" in self.views[ws] - old and self.fra_result is not None:
                    await self._broadcast(self.fra_result, sockets=[ws])
                if "fra" in self.views[ws] - old and self.impulse is not None:
                    await self._broadcast(json.dumps(self.impulse.message()), sockets=[ws])
                if "fra" in self.views[ws] - old:
                    for msg in (self.level_status, self.level_result):
                        if msg is not None:
                            await self._broadcast(msg, sockets=[ws])
                if "calibration" in self.views[ws] - old:
                    await self.calibration.page_opened(ws)
                if "impedance" in self.views[ws] - old:
                    await self.impedance.page_opened(ws)
                self._check_output()
        elif kind == "preview":
            self._preview_message(m)
        elif kind == "record":
            await self.recordings.handle(m, self._spawn)
        elif kind == "files":
            await self.files.handle(m)
        elif kind == "spectrum":
            await self._spectrum_message(m)
        elif kind == "measure":
            c = self.meas_cfg
            c["f_lo"] = max(0.0, _num(m.get("f_lo"), c["f_lo"]))
            c["f_hi"] = max(c["f_lo"] + 1.0, _num(m.get("f_hi"), c["f_hi"]))
            c["harmonics"] = int(min(max(_num(m.get("harmonics"), c["harmonics"]), 1), 50))
        elif kind == "tone":
            if int(_num(m.get("index"), 0)) in (1, 2, 3):
                await self._extra_tone(m)
            else:
                await self._tone(m)
        elif kind == "fra_outputs":  # from the generator page's wiring or the FRA page's boxes (Section 8.5)
            mask = int(_num(m.get("mask"), 0)) & 0xFFFFFFFF
            if mask:
                self.fra_outputs = mask
                self.state_dirty = True
        elif kind == "input":
            await self._input(m)
        elif kind == "output":
            await self._output(m)
        elif kind == "devices":
            await self._devices(m)
        elif kind == "source":
            await self._source(m)
        elif kind == "passthrough":
            await self._pass_message(m)
        elif kind == "lockin":
            await self._lockin_message(m)
        elif kind == "delta":
            await self._delta_message(m)
        elif kind == "meters":
            await self._meters_message(m)
        elif kind == "filter":
            await self._filter_message(m)
        elif kind == "genfilter":
            await self._genfilter_message(m)
        elif kind == "generator_rows":
            await self._gen_rows_message(m)
        elif kind == "counters":
            await self._counters_message(m)
        elif kind == "fra":
            await self._fra_message(m)
        elif kind == "impedance":
            await self.impedance.handle(m)
        elif kind == "calibration":
            await self.calibration.handle(m)
        elif kind == "run":
            self.running = bool(m.get("running", True))
        self.state_dirty = True

    def _preview_message(self, m):
        c = self.prev_cfg
        if "span" in m:
            c["span"] = min(max(_num(m["span"], c["span"]), 1e-4), 1.0)
        if m.get("trigger") in ("auto", "free"):
            c["trigger"] = m["trigger"]
        if "channel" in m:
            c["channel"] = int(min(max(_num(m["channel"], c["channel"]), 0), 63))
        if "level" in m:
            c["level"] = min(max(_num(m["level"], c["level"]), -1.0), 1.0)
        if "nfft" in m:
            n = int(_num(m["nfft"], c["nfft"]))
            if n & (n - 1) == 0 and 256 <= n <= 1 << 16:
                c["nfft"] = n
        if m.get("window") in WINDOWS:
            c["window"] = m["window"]
        if "average" in m:
            c["average"] = int(min(max(_num(m["average"], c["average"]), 0), 1000))
        if "pixels" in m:
            c["pixels"] = int(min(max(_num(m["pixels"], c["pixels"]), 100), 4000))
        if self.outmon is not None:
            self.outmon.configure(c)
            self.outmon.resend()

    async def _scope_message(self, m):
        c = self.scope_cfg
        for k in ("span", "level", "position", "holdoff", "hysteresis", "low", "high", "width_min", "width_max",
                  "gen_phase_deg"):
            if k in m:
                c[k] = _num(m[k], c[k])
        c["span"] = min(max(c["span"], 1e-4), 1.0)
        c["position"] = min(max(c["position"], 0.0), 1.0)
        c["holdoff"] = min(max(c["holdoff"], 0.0), 1.0)
        c["hysteresis"] = max(c["hysteresis"], 0.0)
        if m.get("mode") in ("auto", "normal", "free"):
            c["mode"] = m["mode"]
        if m.get("slope") in L.TRIGGER_SLOPES:
            c["slope"] = m["slope"]
        if m.get("trigger") in L.TRIGGER_TYPES:
            c["type"] = m["trigger"]
        if m.get("window_when") in ("exit", "enter"):
            c["window_when"] = m["window_when"]
        if m.get("pulse_condition") in L.PULSE_CONDITIONS:
            c["pulse_condition"] = m["pulse_condition"]
        if "pulse_negative" in m:
            c["pulse_negative"] = bool(m["pulse_negative"])
        if "channel" in m:
            c["channel"] = int(m["channel"])
        if "gen_tone" in m:
            c["gen_tone"] = int(min(max(int(m["gen_tone"]), 0), 3))
        if "pixels" in m:
            c["pixels"] = int(min(max(int(m["pixels"]), 100), 4000))
        action = m.get("action")
        if self.results is not None:
            if "delta" in m and _num(m["delta"], c["delta"]) != c["delta"]:
                await self._set_delta(_num(m["delta"], c["delta"]), "hand")  # the one offset (Section 8)
            if action == "stop":
                self.scope_state = "stopped"
                await self._cmd(L.CMD_SCOPE_OFF)
            elif action in ("run", "single") or (action is None and self.scope_state != "stopped"):
                if action == "run":
                    self.scope_state = "running"
                elif action == "single":
                    self.scope_state = "armed"
                await self._scope_set()
            return
        if "delta" in m:
            c["delta"] = _num(m["delta"], c["delta"])
        if self.scope is not None:  # the Python reference: edge trigger only
            sc = self.scope
            sc.configure(**{k: c[k] for k in SCOPE_KEYS if k != "slope"},
                         slope=c["slope"] if c["slope"] in ("rising", "falling") else "rising")
            if action == "run":
                sc.run()
            elif action == "stop":
                sc.stop()
            elif action == "single":
                sc.single()
            if sc.run_state == "running" and action is None:
                sc.last = None  # new settings: the next trace follows them

    async def _spectrum_message(self, m):
        c = self.spec_cfg
        before = {k: c[k] for k in ("nfft", "window", "overlap", "average", "length_by", "count", "seconds", "cross",
                                    "pair", "triggered")}
        if "nfft" in m:
            n = int(m["nfft"])
            if n & (n - 1) == 0 and 256 <= n <= 1 << 18:
                c["nfft"] = n
        if m.get("window") in WINDOWS:
            c["window"] = m["window"]
        if "overlap" in m:
            c["overlap"] = min(max(_num(m["overlap"], c["overlap"]), 0.0), 0.875)
        if m.get("average") in AVERAGE_MODES:
            c["average"] = m["average"]
        if m.get("length_by") in LENGTHS:
            c["length_by"] = m["length_by"]
        if "count" in m:
            c["count"] = int(min(max(_num(m["count"], c["count"]), 1), 10 ** 7))
        if "seconds" in m:
            c["seconds"] = min(max(_num(m["seconds"], c["seconds"]), 1e-3), 86400.0)
        if m.get("cross") in CROSS_KINDS:
            c["cross"] = m["cross"]
        if "pair" in m and int(m["pair"][0]) != int(m["pair"][1]):  # one channel twice is its own spectrum
            c["pair"] = [int(m["pair"][0]), int(m["pair"][1])]
        if "triggered" in m:
            c["triggered"] = bool(m["triggered"])
        changed = any(c[k] != before[k] for k in before)
        nfft_changed = c["nfft"] != before["nfft"]
        action = m.get("action")
        if self.results is not None:
            if changed:
                await self._spectrum_set()
            if action == "restart":
                await self._cmd(L.CMD_SPECTRUM_CLEAR)
                self._forget("spectrum")
                c["hold"] = False
            elif action in ("stop", "continue"):
                await self._cmd(L.CMD_SPECTRUM_HOLD, iargs=(1 if action == "stop" else 0,))
                c["hold"] = action == "stop"
        elif self.spectrum is not None:
            self._configure_spectrum()
            if action == "restart":
                self.spectrum.clear()
            elif action == "stop":
                self.spectrum.hold = True
            elif action == "continue":
                self.spectrum.hold = False
        if nfft_changed and self.tone["lock_fft_bin"]:
            self._resolve_tone_freq()
            if self.tone["on"] and self.engine is not None:
                await self._tone({"on": True})

    def _resolve_tone_freq(self):
        t = self.tone
        fs = 0.0
        if self.stream is not None:
            fs = float(self.stream.rate)
        elif self.state is not None:
            ins = self.state.streams[0]
            outs = self.state.streams[1]
            if ins.active and ins.sample_rate:
                fs = float(ins.sample_rate)
            elif outs.active and outs.sample_rate:
                fs = float(outs.sample_rate)
        if t["lock_fft_bin"] and fs > 0:
            t["freq_hz"], t["fft_bin"] = snap_to_fft_bin(t["requested_freq_hz"], fs, self.spec_cfg["nfft"])
        else:
            t["freq_hz"] = t["requested_freq_hz"]
            t["fft_bin"] = None

    def _outputs_mask(self, channels):
        """A block's channel mask as the outputs it plays on: 0 means every output (Section 5)."""
        slot, st = self._output_slot()
        n = int(st["channels"]) if slot is not None else 0
        every = (1 << min(n, 32)) - 1 if n else 0xFFFFFFFF
        return (int(channels) & every) if int(channels) else every

    def _fra_shared(self, mask):
        """The outputs (1-based) where a tone or a source that plays shares the FRA's mask, and what plays there."""
        playing = []
        if self.tone["on"]:
            playing.append(("tone 1", self._outputs_mask(self.tone["channels"])))
        for k, t in enumerate(self.tones):
            if t["on"]:
                playing.append((f"tone {k + 2}", self._outputs_mask(t["channels"])))
        for k, src in enumerate(self.sources):
            if src["on"] or (self.source_playing >> k & 1):
                playing.append((f"source {k + 1}", self._outputs_mask(src["channels"])))
        shared = {}
        for name, m in playing:
            for c in range(32):
                if (m & mask) >> c & 1:
                    shared.setdefault(c + 1, []).append(name)
        return shared

    def _fra_out(self):
        """The FRA's excitation as a row of the generator page: its outputs, whether it plays, and the outputs it shares
        with other signals (interfaces.md, Section 8.5)."""
        shared = self._fra_shared(self.fra_outputs)
        return {"outputs": self.fra_outputs, "playing": self.fra_phase in ("aligning", "measuring"),
                "shared": {str(c): names for c, names in shared.items()}}

    def _fra_warning(self, mask):
        shared = self._fra_shared(mask)
        if not shared:
            return ""
        where = "; ".join(f"output {c}: {', '.join(names)}" for c, names in sorted(shared.items()))
        return (f"Other sources are active on the driven output ({where}). The response contains them: check the "
                f"Generator page.")

    async def _extra_tone(self, m):
        """Tones 2 to 4 (the engine's tones 1 to 3), set like the tone without the lock to an FFT bin."""
        k = int(_num(m.get("index"), 1))
        t = self.tones[k - 1]
        if "freq_hz" in m:
            t["freq_hz"] = _num(m["freq_hz"], math.nan)
        if "dbfs" in m:
            t["dbfs"] = _num(m["dbfs"], math.nan)
        if "channels" in m:
            t["channels"] = int(m["channels"])
        if "phase_deg" in m:
            t["phase_deg"] = _num(m["phase_deg"], 0.0) % 360.0
        on = bool(m.get("on", t["on"]))
        self.state_dirty = True
        if self.engine is None:
            t["message"] = "no engine"
            return
        if not (math.isfinite(t["freq_hz"]) and math.isfinite(t["dbfs"])):
            t["message"] = "frequency or level is not a number"
            return
        if on:
            r = await self._cmd(L.CMD_TONE_SET, target=k, args=(t["freq_hz"], 10.0 ** (t["dbfs"] / 20.0),
                                                                math.radians(t["phase_deg"])),
                                iargs=(t["channels"],))
        elif t["on"]:
            r = await self._cmd(L.CMD_TONE_OFF, target=k)
        else:
            return
        if self._ok(r):
            t["on"] = on
            t["applied_dbfs"] = 20.0 * math.log10(r["results"][1]) if on and r["results"][1] > 0 else None
            t["message"] = r["reply"]
            _log(f"tone {k + 1} {'on' if on else 'off'}: {t['freq_hz']:.3f} Hz, {t['dbfs']:.1f} dBFS, mask={t['channels']}")
        else:
            t["message"] = self._said(r)

    async def _tone(self, m):
        t = self.tone
        if self.level_task is not None:  # the FRA page's level sweep plays tone 0 until it ends
            t["message"] = "in use by the level sweep on the FRA page; the change was not made"
            return
        if "freq_hz" in m:  # an empty field arrives as null: kept as not a number, and said so below
            t["requested_freq_hz"] = _num(m["freq_hz"], math.nan)
        if "lock_fft_bin" in m:
            t["lock_fft_bin"] = bool(m["lock_fft_bin"])
        if "dbfs" in m:
            t["dbfs"] = _num(m["dbfs"], math.nan)
        if "channels" in m:
            t["channels"] = int(m["channels"])
        if "phase_deg" in m:  # the phase at output frame 0 (Section 8.6); absent: kept
            t["phase_deg"] = _num(m["phase_deg"], 0.0) % 360.0
        self._resolve_tone_freq()
        on = bool(m.get("on", t["on"]))
        if self.engine is None:
            t["message"] = "no engine"
            return
        if not (math.isfinite(t["freq_hz"]) and math.isfinite(t["dbfs"])):
            t["message"] = "frequency or level is not a number"
            return
        if on:
            r = await self._cmd(L.CMD_TONE_SET, target=0, args=(t["freq_hz"], 10.0 ** (t["dbfs"] / 20.0),
                                                                math.radians(t.get("phase_deg", 0.0))),
                                iargs=(t["channels"],))
        elif t["on"]:
            r = await self._cmd(L.CMD_TONE_OFF, target=0)
        else:
            return
        if self._ok(r):
            t["on"] = on
            t["applied_dbfs"] = 20.0 * math.log10(r["results"][1]) if on and r["results"][1] > 0 else None
            t["message"] = r["reply"]
            if on:
                bin_s = f" (bin {t['fft_bin']})" if t["lock_fft_bin"] and t["fft_bin"] is not None else ""
                _log(f"tone on: {t['freq_hz']:.3f} Hz{bin_s}, {t['dbfs']:.1f} dBFS, mask={t['channels']}")
            else:
                _log("tone off")
        else:
            t["message"] = self._said(r)
            _log(f"tone error: {t['message']}")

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
            device = str(m.get("device") or "")  # an endpoint identifier from the device list; empty: the same one
            if len(device.encode("utf-8")) > 63:
                self.input_message = "endpoint identifier too long for the command"
                return
            call = lambda: eng.command(L.CMD_INPUT_REOPEN, target=0, iargs=(mode,), text=device, timeout=10.0)
            # the reopening takes up to some seconds: the pages say so until the engine answers (usability review 5.3)
            self.input_message = "reopening the input"
            self.state_dirty = True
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

    def _source_command(self, s):
        """(args, iargs, text) of code 40 for a source's settings (interfaces.md, Section 5)."""
        kind = s["kind"]
        if kind == "dc":
            amp = s["value"]
        elif kind in RMS_KINDS:
            amp = 10.0 ** (s["level_db"] / 20.0) / math.sqrt(2.0)  # rms of a full-scale sine at 0 dBFS
        else:
            amp = 10.0 ** (s["level_db"] / 20.0)  # peak
        code = L.SOURCE_KINDS[kind] + 256 * int(s["sub"])
        i2 = i3 = 0
        if kind in ("white", "pink"):
            i2 = int(s["seed"])
        elif kind == "periodic":
            i2, i3 = int(s["period"]), int(s["seed"])
        elif kind == "multitone":
            i2, i3 = int(s["period"]), min(len(s["tones"]), 4)
        elif kind == "mls":
            i2 = int(s["order"])
        f1 = s["freq"]
        fade = (s["fade_ms"] if kind == "sweep" else s["ramp_ms"]) / 1000.0
        if kind != "sweep" and fade <= 0.0:
            fade = -1.0  # a ramp of 0 ms means none; the engine reads 0 as its own default ramp (interfaces.md, code 40)
        if kind == "pass":  # args[1] the gain; iargs[2] the input channel (code 40, kind 11)
            return ((0.0, 10.0 ** (s["gain_db"] / 20.0), 0.0, 0.0, 0.0, fade, 0.0, 0.0),
                    (code, int(s["channels"]), int(s["input"]), 0), "")
        if kind == "control":  # args[0] the offset (FS), args[1] the scale (FS per unit); iargs[2] the demodulator
            return ((s["offset"], s["scale"], 0.0, 0.0, 0.0, fade, 0.0, 0.0),
                    (code, int(s["channels"]), int(s["demod"]), 0), "")
        args = (f1, amp, s["duty"], s["freq2"], s["length"], fade, s["repeat"], math.radians(s["phase_deg"]))
        text = ""
        if kind == "multitone":
            text = " ".join(f"{f:.6g} {10.0 ** (l / 20.0):.6g}" for f, l in s["tones"][:4])
        return args, (code, int(s["channels"]), i2, i3), text

    async def _source(self, m):
        k = int(min(max(int(m.get("slot", 0)), 0), SOURCE_SLOTS - 1))
        s = self.sources[k]
        if m.get("kind") in L.SOURCE_KINDS:
            s["kind"] = m["kind"]
        for key in ("sub", "seed", "period", "order", "channels", "input", "demod"):
            if key in m:
                s[key] = int(_num(m[key], s[key]))
        if k >= INPUT_SLOT0:  # an input's row is always the pass-through of its own input
            s["kind"], s["input"] = "pass", k - INPUT_SLOT0
        for key in ("freq", "freq2", "level_db", "value", "duty", "phase_deg", "length", "fade_ms", "repeat",
                    "ramp_ms", "gain_db", "scale", "offset"):
            if key in m:
                s[key] = _num(m[key], s[key])
        # The bursts change only with "Set the bursts" (a message with `burst`), and are stored only when valid.
        period = _num(m.get("burst_period"), s["burst_period"]) if "burst" in m else s["burst_period"]
        on_s = _num(m.get("burst_on"), s["burst_on"]) if "burst" in m else s["burst_on"]
        if "tones" in m and isinstance(m["tones"], list):
            s["tones"] = [[_num(t[0], 1000.0), _num(t[1], -20.0)] for t in m["tones"][:4]
                          if isinstance(t, (list, tuple)) and len(t) == 2]
        if self.engine is None:
            s["message"] = "no engine"
            return
        if "burst" in m:
            if period < 0 or (period > 0 and not 0 < on_s <= period):
                s["message"] = "bursts refused: the on time must be above 0 and at most the period; the previous stay"
                return
            if not s["on"]:  # nothing plays in that slot: the bursts start with the source (sent after its set)
                s["burst_period"], s["burst_on"] = period, on_s
                s["message"] = "bursts kept; they start with the source" if period > 0 else "bursts off"
                return
            r = await self._cmd(L.CMD_SOURCE_BURST, target=k, args=(period, on_s))
            if self._ok(r):
                s["burst_period"], s["burst_on"] = period, on_s
                s["message"] = r["reply"] if period > 0 else "bursts off"
            else:
                s["message"] = f"bursts refused: {r['reply']}; the previous stay"
            return
        if m.get("on") is False:
            r = await self._cmd(L.CMD_SOURCE_OFF, target=k)
            if self._ok(r):
                s["on"] = False
                s["applied_db"] = None
            s["message"] = self._said(r)
            return
        if m.get("on") is True or (s["on"] and m.get("on") is None):
            args, iargs, text = self._source_command(s)
            r = await self._cmd(L.CMD_SOURCE_SET, target=k, args=args, iargs=iargs, text=text)
            if self._ok(r):
                s["on"] = True
                a = r["results"][1]
                if s["kind"] in ("dc", "control"):
                    s["applied_db"] = None
                elif s["kind"] in RMS_KINDS:
                    s["applied_db"] = 20.0 * math.log10(a * math.sqrt(2.0)) if a > 0 else None
                else:
                    s["applied_db"] = 20.0 * math.log10(a) if a > 0 else None
                s["info"] = r["results"][2]
                self.source_playing |= 1 << k
            s["message"] = self._said(r)
            if self._ok(r) and s["burst_period"] > 0:
                # a source set makes a new source in the engine, without bursts: send them again (the generator
                # applies the two commands in order, so the bursts take hold from the new source's start)
                rb = await self._cmd(L.CMD_SOURCE_BURST, target=k, args=(s["burst_period"], s["burst_on"]))
                if not self._ok(rb):
                    s["burst_period"], s["burst_on"] = 0.0, 0.0
                    s["message"] += f"; bursts refused ({rb['reply']}), so it plays continuously"

    async def _output(self, m):
        """The page's request to reopen the output, on another endpoint or in another mode (Section 17.6). The engine
        makes the generator again, so every tone and source stops."""
        if self.engine is None:
            self.output_message = "no engine"
            return
        mode = L.OUTPUT_EXCLUSIVE if m.get("mode") == "exclusive" else L.OUTPUT_SHARED
        device = str(m.get("device") or "")
        if len(device.encode("utf-8")) > 63:
            self.output_message = "endpoint identifier too long for the command"
            return
        eng = self.engine
        try:
            r = await asyncio.get_running_loop().run_in_executor(
                None, lambda: eng.command(L.CMD_OUTPUT_REOPEN, target=0, iargs=(mode,), text=device, timeout=10.0))
        except Exception as e:
            self.output_message = f"command failed: {e}"
            return
        self.tone.update(on=False, applied_dbfs=None, message="")
        for t in self.tones:
            t.update(on=False, applied_dbfs=None, message="")
        for src in self.sources:
            src.update(on=False, applied_db=None, message="")
        self.source_playing = 0
        self.output_message = r["reply"] or f"status {r['status']}"

    async def _devices(self, m):
        """List the endpoints again (code 63), for example after a device was plugged in."""
        if self.engine is None or m.get("action") != "refresh":
            return
        eng = self.engine
        try:
            await asyncio.get_running_loop().run_in_executor(
                None, lambda: eng.command(L.CMD_DEVICES_REFRESH, target=0, timeout=10.0))
        except Exception:
            pass

    async def shutdown(self):
        if self.engine is not None and self.sysfx_by_us:  # put Windows' setting back before the gateway goes
            try:
                await asyncio.get_running_loop().run_in_executor(
                    None, lambda: self.engine.command(L.CMD_SYSFX_RESTORE, target=0, timeout=5.0))
            except Exception:
                pass  # the engine restores it when this client's heartbeat stops, or at its next start
        if self.engine is not None:
            if self.tone["on"]:
                await self._cmd(L.CMD_TONE_OFF, target=0)
            for k, t in enumerate(self.tones):
                if t["on"]:
                    await self._cmd(L.CMD_TONE_OFF, target=k + 1)
            for k, s in enumerate(self.sources):
                if s["on"]:
                    await self._cmd(L.CMD_SOURCE_OFF, target=k)
        self._disconnect("gateway stopped")


def make_app(gw):
    async def index(request):
        return web.FileResponse(WEB / "index.html", headers={"Cache-Control": "no-store"})

    async def generator(request):
        return web.FileResponse(WEB / "generator.html", headers={"Cache-Control": "no-store"})

    async def meters_page(request):
        return web.FileResponse(WEB / "meters.html", headers={"Cache-Control": "no-store"})

    async def filters_page(request):
        return web.FileResponse(WEB / "filters.html", headers={"Cache-Control": "no-store"})

    async def lockin_page(request):
        return web.FileResponse(WEB / "lockin.html", headers={"Cache-Control": "no-store"})

    async def fra_page(request):
        return web.FileResponse(WEB / "fra.html", headers={"Cache-Control": "no-store"})

    async def impulse_data(request):
        impulse = gw.impulse
        if impulse is None or request.match_info["run"] != str(impulse.run):
            raise web.HTTPNotFound()
        if request.query.get("wav") == "1":
            return web.Response(body=impulse.wav(), content_type="audio/wav",
                                headers={"Content-Disposition": f'attachment; filename="fra-run-{impulse.run}-impulse.wav"',
                                         "Cache-Control": "no-store"})
        return web.Response(body=impulse.samples.tobytes(), content_type="application/octet-stream",
                            headers={"Cache-Control": "no-store"})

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

    async def stop_control(request):
        if request.content_type != "application/json":
            raise web.HTTPUnsupportedMediaType()
        engine = gw.engine
        if engine is None:
            return web.json_response({"message": "Engine disconnected."}, status=503)
        generation = engine.stop_now()
        gw.tone.update(on=False, applied_dbfs=None)
        for tone in gw.tones:
            tone.update(on=False, applied_dbfs=None)
        for source in gw.sources:
            source.update(on=False, applied_db=None)
        gw.source_playing = 0
        if gw.level_task is not None:  # the level sweep ends without playing the tone again
            gw.level_cancel = "stop"
        gw.state_dirty = True
        if not gw.fra_polling and gw._wanted("fra") and gw.results is not None and "fra" in gw.results.slots:
            gw._spawn(gw._poll_fra())
        _log(f"stop output sent (generation {generation})")
        return web.json_response({"generation": generation, "message": "Output stopped."})

    async def ws_handler(request):
        ws = web.WebSocketResponse(heartbeat=10.0, max_msg_size=1 << 16)
        await ws.prepare(request)
        gw._add_socket(ws, request.transport)
        _log(f"page connected ({len(gw.sockets)} open)")
        gw.state_dirty = True
        gw.sent_scope = gw.sent_spec = None
        for view in ("scope", "spectrum"):  # the latest traces, so that a new page does not wait for the next ones
            if view in gw.cached:
                await gw._broadcast(gw.cached[view], sockets=[ws])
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
                        except (TypeError, ValueError, KeyError, IndexError) as e:
                            # a malformed request is not dropped in silence: the shared header shows this on every page
                            gw.request_message = (f"{time.strftime('%H:%M:%S')}: a {m.get('type', 'page')} request "
                                                  f"was not understood ({type(e).__name__}: {e})")
                            gw.state_dirty = True
        finally:
            sender = gw._drop_socket(ws)
            if sender is not None:
                sender.stop()
            _log(f"page disconnected ({len(gw.sockets)} open)")
        return ws

    @web.middleware
    async def no_cache(request, handler):
        resp = await handler(request)
        if request.path.startswith("/static/"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    app = web.Application(middlewares=[no_cache])
    app.router.add_get("/", index)
    app.router.add_get("/generator", generator)
    gw.files.add_routes(app, WEB)  # /files, /api/files, /api/trace, /api/download, /api/zip, /api/wav
    gw.calibration.add_routes(app, WEB)  # /calibration, its CSV parts and files (interfaces.md, Section 22)
    gw.impedance.add_routes(app, WEB)  # /impedance, its result as CSV and ZMA, its calibration sets
    app.router.add_get("/lockin", lockin_page)
    app.router.add_get("/meters", meters_page)
    app.router.add_get("/filters", filters_page)
    app.router.add_get("/fra", fra_page)
    app.router.add_post("/stop", stop_control)
    app.router.add_get("/fra/impulse/{run}", impulse_data)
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
    _log(f"accent {gw.accent['AccentDark1']} ({gw.accent['source']}); open http://{a.host}:{a.port}/")
    web.run_app(make_app(gw), host=a.host, port=a.port, print=None)


if __name__ == "__main__":
    main()
