"""frontend/gateway.py: the calibration (interfaces.md, Section 22): the CalibrationService of
scm_client/calibrationweb.py with its view, messages, state and routes; each input channel's equaliser loaded with its
high-pass and low-pass (the filter's serial sections, then the equaliser's, then the parallel group); every channel
reloaded when the compensation changes or a new rate needs new equalisers; and FRA results on the raw input corrected
by the equaliser. Run from the repository root with the file's path as the argument."""
import pathlib
import sys

P = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "frontend/gateway.py")


def once(t, old, new):
    n = t.count(old)
    assert n == 1, f"expected one occurrence, found {n}: {old[:90]!r}"
    return t.replace(old, new)


FILTER_APPLY_OLD = '''        mask = sum(1 << c for c in chans)
        if cfg is None or not (cfg["highpass"]["on"] or cfg["lowpass"]["on"]):
            r = await self._cmd(L.CMD_FILTER_OFF, iargs=(0, 0, mask, 0))'''

FILTER_APPLY_NEW = '''        mask = sum(1 << c for c in chans)
        if any(self.calibration.eq_rows(c) for c in chans):  # an equaliser makes each channel's load its own
            msgs = [await self._filter_load_channel(cfg, c) for c in chans]
            return "; ".join(dict.fromkeys(msgs))
        if cfg is None or not (cfg["highpass"]["on"] or cfg["lowpass"]["on"]):
            r = await self._cmd(L.CMD_FILTER_OFF, iargs=(0, 0, mask, 0))'''

NEW_METHODS = '''    async def _filter_load_channel(self, cfg, c):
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
        self.state_dirty = True
        return self.filt_message

    async def _filter_reapply(self):'''


def edit(t):
    t = once(t, "from scm_client.impedanceweb import ImpedanceService\n",
             "from scm_client.impedanceweb import ImpedanceService\nfrom scm_client.calibrationweb import "
             "CalibrationService\n")
    t = once(t, '"impedance", "filter")', '"impedance", "filter", "calibration")')
    t = once(t, "        self.impedance = ImpedanceService(self)  # the impedance page (scm_client.impedanceweb; "
                "interfaces.md, Section 13.1)\n",
             "        self.impedance = ImpedanceService(self)  # the impedance page (scm_client.impedanceweb; "
             "interfaces.md, Section 13.1)\n"
             "        self.calibration = CalibrationService(self)  # the calibration (scm_client.calibrationweb; "
             "interfaces.md, Section 22)\n")
    t = once(t, '             "impedance": self.impedance.state(),\n',
             '             "impedance": self.impedance.state(), "calibration": self.calibration.state(),\n')
    t = once(t, "            if self.filt_applied and abs(self.stream.rate - self.filt_fs) > 0.5:\n"
                "                self._spawn(self._filter_reapply())  # designed for another rate: the engine has switched "
                "it off\n",
             "            if ((self.filt_applied and abs(self.stream.rate - self.filt_fs) > 0.5) or\n"
             "                    self.calibration.needs_reload()):\n"
             "                self._spawn(self._filter_reapply())  # designed for another rate: the engine has switched "
             "it off\n")
    t = once(t, "        if self.filt_applied:\n            await self._filter_reapply()  # the input filter a page applied "
                "(Section 20)\n",
             "        if self.filt_applied or self.calibration.compensation_on():\n"
             "            await self._filter_reapply()  # the input filter a page applied (Section 20), the equalisers "
             "(Section 22)\n")
    t = once(t, FILTER_APPLY_OLD, FILTER_APPLY_NEW)
    t = once(t, "    async def _filter_reapply(self):", NEW_METHODS)
    a = t.index("    async def _filter_reapply(self):")
    b = t.index("\n    def ", a)
    body = t[a:b]
    assert "groups = {}" in body, "the reapply body is not the expected one"
    t = t[:a] + ('    async def _filter_reapply(self):\n'
                 '        """Load every channel\'s filter and equaliser again (a new engine, or a new sample rate)."""\n'
                 '        await self._filter_reload_all()\n') + t[b:]
    t = once(t, "                if filtered:\n                    rows = self._fra_unfilter(rows, int(response), int(ref))\n",
             "                if filtered:\n                    rows = self._fra_unfilter(rows, int(response), int(ref))\n"
             "                rows = self.calibration.fra_correct(rows, int(response), int(ref), filtered)  # Section "
             "22.2\n")
    t = once(t, '                if "impedance" in self.views[ws] - old:\n',
             '                if "calibration" in self.views[ws] - old:\n'
             '                    await self.calibration.page_opened(ws)\n'
             '                if "impedance" in self.views[ws] - old:\n')
    t = once(t, '        elif kind == "impedance":\n            await self.impedance.handle(m)\n',
             '        elif kind == "impedance":\n            await self.impedance.handle(m)\n'
             '        elif kind == "calibration":\n            await self.calibration.handle(m)\n')
    t = once(t, "    gw.impedance.add_routes(app, WEB)",
             "    gw.calibration.add_routes(app, WEB)  # /calibration, its CSV parts and files (interfaces.md, Section "
             "22)\n    gw.impedance.add_routes(app, WEB)")
    return t


raw = P.read_bytes()
crlf = b"\r\n" in raw
t = raw.decode("utf-8").replace("\r\n", "\n")
out = edit(t)
out = out.replace("\n", "\r\n") if crlf else out
assert P.read_bytes() == raw, "gateway.py changed while it was edited"
P.write_bytes(out.encode("utf-8"))
print(f"{P} edited")
