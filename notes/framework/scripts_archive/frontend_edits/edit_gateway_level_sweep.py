"""frontend/gateway.py: distortion against level (interfaces.md, Section 21). The FRA page's actions level_start and
level_cancel; the sweep that steps tone 0 through the levels, reads the raw input after each has settled and measures
it with scm_client/levelsweep.py; its status and result to the pages that show the fra view, also to a page that opens
later; the refusals while it runs (an FRA start, the main page's tone) and its end by Stop output. Run from the
repository root with the file's path as the argument."""
import sys
import pathlib

P = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "frontend/gateway.py")


def once(t, old, new):
    n = t.count(old)
    assert n == 1, f"expected one occurrence, found {n}: {old[:80]!r}"
    return t.replace(old, new)


METHODS = r'''    # ---- distortion against level (interfaces.md, Section 21) -----------------------------------------------------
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
                x = copy_range(stream, first, end)
                if x is None:
                    message = f"The input frames at {level:g} dBFS were not available (late or overwritten)."
                    break
                y = np.asarray(x[:, ch], dtype=np.float64)
                clipped = bool(np.max(np.abs(y)) >= 0.999)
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
'''


def edit(t):
    t = once(t, "from scm_client import measure\n", "from scm_client import measure\nfrom scm_client import levelsweep as LS\n")
    t = once(t,
             "        self.impulse = None\n        self.fra_gated = None  # the newest gated response a page asked for "
             "(snapshots, Files page)\n\n    # ---- engine connection",
             "        self.impulse = None\n        self.fra_gated = None  # the newest gated response a page asked for "
             "(snapshots, Files page)\n"
             "        self.level_task = None  # the running sweep of distortion against level (interfaces.md, Section 21)\n"
             "        self.level_cancel = None  # why the sweep is to stop: \"cancel\" (the page), \"stop\" (Stop output), "
             "\"engine\"\n"
             "        self.level_run = 0\n"
             "        self.level_status = None  # the newest fra_level_status message, for a page that opens later\n"
             "        self.level_result = None  # the newest fra_level_result message\n"
             "\n    # ---- engine connection")
    t = once(t, "        self.cached.pop(\"fra\", None)\n",
             "        self.cached.pop(\"fra\", None)\n"
             "        if self.level_task is not None and self.level_cancel is None:\n"
             "            self.level_cancel = \"engine\"\n")
    t = once(t,
             "                if \"fra\" in self.views[ws] - old and self.impulse is not None:\n"
             "                    await self._broadcast(json.dumps(self.impulse.message()), sockets=[ws])\n",
             "                if \"fra\" in self.views[ws] - old and self.impulse is not None:\n"
             "                    await self._broadcast(json.dumps(self.impulse.message()), sockets=[ws])\n"
             "                if \"fra\" in self.views[ws] - old:\n"
             "                    for msg in (self.level_status, self.level_result):\n"
             "                        if msg is not None:\n"
             "                            await self._broadcast(msg, sockets=[ws])\n")
    t = once(t,
             "        action = m.get(\"action\")\n        if action == \"gate\":\n",
             "        action = m.get(\"action\")\n"
             "        if action in (\"level_start\", \"level_cancel\"):\n"
             "            await self._level_message(m, ws, action)\n"
             "            return\n"
             "        if action == \"start\" and self.level_task is not None:\n"
             "            await self._broadcast(json.dumps({\"type\": \"fra_reply\", \"action\": \"start\", \"ok\": False,\n"
             "                                              \"message\": \"A level sweep is running: cancel it first.\",\n"
             "                                              \"warning\": \"\", \"run\": None, \"total\": None}), "
             "sockets=[ws])\n"
             "            return\n"
             "        if action == \"gate\":\n")
    t = once(t, "    async def pump(self):\n", METHODS)
    t = once(t,
             "    async def _tone(self, m):\n        t = self.tone\n",
             "    async def _tone(self, m):\n        t = self.tone\n"
             "        if self.level_task is not None:  # the FRA page's level sweep plays tone 0 until it ends\n"
             "            t[\"message\"] = \"in use by the level sweep on the FRA page; the change was not made\"\n"
             "            return\n")
    t = once(t, "        gw.source_playing = 0\n",
             "        gw.source_playing = 0\n"
             "        if gw.level_task is not None:  # the level sweep ends without playing the tone again\n"
             "            gw.level_cancel = \"stop\"\n")
    return t


raw = P.read_bytes()
crlf = b"\r\n" in raw
t = raw.decode("utf-8").replace("\r\n", "\n")
out = edit(t)
out = out.replace("\n", "\r\n") if crlf else out
assert P.read_bytes() == raw, "gateway.py changed while it was edited"
P.write_bytes(out.encode("utf-8"))
print(f"{P} edited")
