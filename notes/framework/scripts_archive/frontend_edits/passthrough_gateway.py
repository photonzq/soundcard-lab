"""The pass-through and the control outputs in the gateway (interfaces.md, Section 23): the source kinds "pass" and
"control" of the generator's source slots (code 40, kinds 11 and 12), the pass-through's settings (code 44) and its
status (code 45), polled while a pass-through source plays, and a warning when the input is a microphone and the output
a loudspeaker. Edits frontend/gateway.py and frontend/scm_client/layout.py; each anchor must occur once.
Run from the repository root:  python passthrough_gateway.py .
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def patch(rel, edits):
    p = ROOT / rel
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in edits:
        if s.count(old) != 1:
            sys.exit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    if crlf:
        s = s.replace("\n", "\r\n")
    p.write_bytes(s.encode("utf-8"))
    print("edited", rel)


patch("frontend/scm_client/layout.py", [
    ('SOURCE_KINDS = {"white": 3, "pink": 4, "wave": 5, "dc": 6, "sweep": 7, "periodic": 8, "multitone": 9, "mls": 10}\n',
     'SOURCE_KINDS = {"white": 3, "pink": 4, "wave": 5, "dc": 6, "sweep": 7, "periodic": 8, "multitone": 9, "mls": 10,\n'
     '                "pass": 11, "control": 12}\n'
     '# The pass-through (interfaces.md, Section 23): its settings and its status.\n'
     'CMD_PASS_SET, CMD_PASS_STATUS = 44, 45\n'
     'PASS_STATES = {0: "off", 1: "measuring", 2: "playing", 3: "refused", 4: "no input", 5: "rates differ"}\n'),
    ('18: "effects changed", 19: "filter change", 20: "volume changed"}',
     '18: "effects changed", 19: "filter change", 20: "volume changed", 21: "pass offset",\n'
     '               22: "pass missing", 23: "pass drift"}'),
])

patch("frontend/gateway.py", [
    # the source settings of the two kinds
    ('            "repeat": 0.0, "ramp_ms": 10.0, "tones": [[1000.0, -20.0]], "channels": 0, "on": False,\n',
     '            "repeat": 0.0, "ramp_ms": 10.0, "tones": [[1000.0, -20.0]], "channels": 0, "on": False,\n'
     '            # the pass-through (kind "pass": sub is the ring, 0 filtered, 1 raw) and the control outputs (kind\n'
     '            # "control": sub is the quantity, 0 X, 1 Y, 2 R, 3 phase, 4 the controller\'s value); Section 23\n'
     '            "gain_db": 0.0, "input": 0, "demod": 0, "scale": 1.0, "offset": 0.0,\n'),
    ('def _thd_follows(measured, corrected):',
     'def _pass_defaults():\n'
     '    """The pass-through\'s settings as the engine starts with them (interfaces.md, Section 23.2), and its status."""\n'
     '    return {"margin_ms": 2.0, "latency_ms": 0.0, "gain_limit_db": 0.0, "message": "", "state": "off", "L": None,\n'
     '            "D": None, "latency_now_ms": None, "missing": 0, "least": None, "headroom_ms": None,\n'
     '            "headroom_min_ms": None, "drift": None, "delta_measured": False, "acoustic": False}\n'
     '\n'
     '\n'
     'def _thd_follows(measured, corrected):'),
    ('        self.sources = [_source_defaults() for _ in range(SOURCE_SLOTS)]\n        self.source_playing = 0\n'
     '        # the recorder',
     '        self.sources = [_source_defaults() for _ in range(SOURCE_SLOTS)]\n        self.source_playing = 0\n'
     '        self.passthrough = _pass_defaults()  # the pass-through\'s settings and status (Section 23)\n'
     '        # the recorder'),
    ('        for key in ("sub", "seed", "period", "order", "channels"):\n',
     '        for key in ("sub", "seed", "period", "order", "channels", "input", "demod"):\n'),
    ('        for key in ("freq", "freq2", "level_db", "value", "duty", "phase_deg", "length", "fade_ms", "repeat",\n'
     '                    "ramp_ms"):\n',
     '        for key in ("freq", "freq2", "level_db", "value", "duty", "phase_deg", "length", "fade_ms", "repeat",\n'
     '                    "ramp_ms", "gain_db", "scale", "offset"):\n'),
    ('        args = (f1, amp, s["duty"], s["freq2"], s["length"], fade, s["repeat"], math.radians(s["phase_deg"]))\n',
     '        if kind == "pass":  # args[1] the gain; iargs[2] the input channel (code 40, kind 11)\n'
     '            return ((0.0, 10.0 ** (s["gain_db"] / 20.0), 0.0, 0.0, 0.0, fade, 0.0, 0.0),\n'
     '                    (code, int(s["channels"]), int(s["input"]), 0), "")\n'
     '        if kind == "control":  # args[0] the offset (FS), args[1] the scale (FS per unit); iargs[2] the demodulator\n'
     '            return ((s["offset"], s["scale"], 0.0, 0.0, 0.0, fade, 0.0, 0.0),\n'
     '                    (code, int(s["channels"]), int(s["demod"]), 0), "")\n'
     '        args = (f1, amp, s["duty"], s["freq2"], s["length"], fade, s["repeat"], math.radians(s["phase_deg"]))\n'),
    ('                if s["kind"] == "dc":\n                    s["applied_db"] = None\n',
     '                if s["kind"] in ("dc", "control"):\n                    s["applied_db"] = None\n'),
    # the settings, the status and the warning
    ('    async def _poll_fra(self):',
     '    async def _poll_pass(self):\n'
     '        """The pass-through\'s status (code 45, targets 0 and 1) while a pass-through source plays."""\n'
     '        p = self.passthrough\n'
     '        if not any(s["on"] and s["kind"] == "pass" for s in self.sources):\n'
     '            if p["state"] != "off":\n'
     '                p.update(state="off", L=None, D=None, latency_now_ms=None, headroom_ms=None, headroom_min_ms=None,\n'
     '                         drift=None, least=None)\n'
     '                self.state_dirty = True\n'
     '            return\n'
     '        r0 = await self._cmd(L.CMD_PASS_STATUS, target=0)\n'
     '        r1 = await self._cmd(L.CMD_PASS_STATUS, target=1)\n'
     '        if not (self._ok(r0) and self._ok(r1)):\n'
     '            return\n'
     '        o, s = self._output_slot()\n'
     '        fs = float(s["sample_rate"]) if o is not None and float(s["sample_rate"]) > 0 else 48000.0\n'
     '        st = L.PASS_STATES.get(int(r0["results"][0]), "?")\n'
     '        ms = 1000.0 / fs\n'
     '        playing = st == "playing"\n'
     '        p.update(state=st, missing=int(r0["results"][3]),\n'
     '                 L=int(r0["results"][1]) if playing or st == "refused" else None,\n'
     '                 D=float(r0["results"][2]) if playing else None,\n'
     '                 latency_now_ms=float(r0["results"][2]) * ms if playing else None,\n'
     '                 least=int(r1["results"][0]) if st != "off" else None,\n'
     '                 headroom_ms=float(r1["results"][1]) * ms if playing else None,\n'
     '                 headroom_min_ms=float(r1["results"][2]) * ms if playing else None,\n'
     '                 drift=int(r1["results"][3]) if playing else None,\n'
     '                 delta_measured=self.delta.get("source", "none") != "none")\n'
     '        self.state_dirty = True\n'
     '\n'
     '    async def _pass_send(self):\n'
     '        p = self.passthrough\n'
     '        r = await self._cmd(L.CMD_PASS_SET, args=(p["margin_ms"] / 1000.0, p["latency_ms"] / 1000.0,\n'
     '                                                  p["gain_limit_db"]))\n'
     '        return r\n'
     '\n'
     '    async def _pass_message(self, m):\n'
     '        """The pass-through\'s settings from the page (code 44): margin, latency (0: the least) and gain limit. The\n'
     '        engine measures the offset again; the gain limit holds for the pass-through sources started after it."""\n'
     '        p = self.passthrough\n'
     '        old = {k: p[k] for k in ("margin_ms", "latency_ms", "gain_limit_db")}\n'
     '        for key in old:\n'
     '            if key in m:\n'
     '                p[key] = _num(m[key], p[key])\n'
     '        if self.engine is None:\n'
     '            p["message"] = "no engine"\n'
     '            return\n'
     '        r = await self._pass_send()\n'
     '        if not self._ok(r):\n'
     '            p.update(old)\n'
     '        p["message"] = self._said(r)\n'
     '        self.state_dirty = True\n'
     '\n'
     '    def _pass_state(self):\n'
     '        """The pass-through\'s settings and status, with the warning of an acoustic loop: an input that is a\n'
     '        microphone and an output that is a loudspeaker, by their names (interfaces.md, Section 23.4)."""\n'
     '        d = dict(self.passthrough)\n'
     '        acoustic = False\n'
     '        if self.state is not None:\n'
     '            i, si = self._input_slot()\n'
     '            o, so = self._output_slot()\n'
     '            if i is not None and o is not None:\n'
     '                acoustic = ("microphone" in _text(si["device_name"]).lower() and\n'
     '                            "speaker" in _text(so["device_name"]).lower())\n'
     '        d["acoustic"] = acoustic\n'
     '        return d\n'
     '\n'
     '    async def _poll_fra(self):'),
    ('                        self._spawn(self._poll_sources())\n',
     '                        self._spawn(self._poll_sources())\n'
     '                        self._spawn(self._poll_pass())\n'),
    ('        elif kind == "source":\n            await self._source(m)\n',
     '        elif kind == "source":\n            await self._source(m)\n'
     '        elif kind == "passthrough":\n            await self._pass_message(m)\n'),
    ('             "devices": self.device_view}\n',
     '             "devices": self.device_view, "passthrough": self._pass_state()}\n'),
    ('        if self.filt_applied or self.calibration.compensation_on():\n'
     '            await self._filter_reapply()  # the input filter a page applied (Section 20), the equalisers (Section 22)\n',
     '        if self.filt_applied or self.calibration.compensation_on():\n'
     '            await self._filter_reapply()  # the input filter a page applied (Section 20), the equalisers (Section 22)\n'
     '        if any(self.passthrough[k] != _pass_defaults()[k] for k in ("margin_ms", "latency_ms", "gain_limit_db")):\n'
     '            # the pass-through\'s settings, which a page changed from the engine\'s defaults\n'
     '            await self._pass_send()\n'),
])
