"""frontend/gateway.py: the general sweeper (interfaces.md, Section 26.3) in place of the frequency-response page's level
sweep, and the Meters page's harmonic readings (Section 26.6). Removes the level sweep (its state, the actions
level_start and level_cancel, _level_message, _level_start, _level_sweep, the fra_level messages for a page that opens);
adds the `sweep` view and message, the SweepService of scm_client/sweeper.py, the refusals while a sweep plays tone 0
or engine source 7, Stop output and the engine's going for the sweep, the /sweeps page; and the meters' Harmonics
setting with code 82 sent on while a page shows the meters and off when none does, again after a new engine or input.
Each replacement must match once.
Usage: python sweeper_gateway.py <repository root>"""
import sys
from pathlib import Path

PATH = Path(sys.argv[1]) / "frontend" / "gateway.py"


def once(t, old, new):
    n = t.count(old)
    if n != 1:
        raise SystemExit(f"expected one match, found {n}: {old[:80]!r}")
    return t.replace(old, new)


def cut(t, start, end):
    """Removes the text from `start` up to (not including) `end`, each matched once."""
    a = t.index(start)
    if t.count(start) != 1 or t.count(end) != 1:
        raise SystemExit(f"cut markers not unique: {start[:60]!r} / {end[:60]!r}")
    b = t.index(end)
    return t[:a] + t[b:]


t = PATH.read_text(encoding="utf-8")

t = once(t, "from scm_client import levelsweep as LS\n", "from scm_client.sweeper import SweepService\n")
t = once(t, '"impedance", "filter", "calibration", "persist")\n',
         '"impedance", "filter", "calibration", "persist", "sweep")\n')
t = once(t,
         "        self.level_task = None  # the running sweep of distortion against level (interfaces.md, Section 21)\n"
         "        self.level_cancel = None  # why the sweep is to stop: \"cancel\" (the page), \"stop\" (Stop output), "
         "\"engine\"\n"
         "        self.level_run = 0\n"
         "        self.level_status = None  # the newest fra_level_status message, for a page that opens later\n"
         "        self.level_result = None  # the newest fra_level_result message\n",
         "        # The sweeper of the Sweeps page (scm_client.sweeper; interfaces.md, Section 26.3), which also took over\n"
         "        # the level sweep the FRA page had.\n"
         "        self.sweeps = SweepService(self)\n"
         "        # The meters' harmonic readings (interfaces.md, Section 26.6): the Meters page's setting, whether the\n"
         "        # engine has them on, and the request last applied (on or off, for which engine and input stream), so\n"
         "        # that code 82 goes out only when that changes.\n"
         "        self.meters_harm = {\"on\": False, \"tone\": 0, \"window\": \"periods\", \"active\": False, \"message\": \"\"}\n"
         "        self.meters_harm_sent = None\n"
         "        self.meters_harm_busy = False\n")
t = once(t,
         "        self.cached.pop(\"fra\", None)\n"
         "        if self.level_task is not None and self.level_cancel is None:\n"
         "            self.level_cancel = \"engine\"\n",
         "        self.cached.pop(\"fra\", None)\n"
         "        self.sweeps.stop(\"engine\")\n")
t = once(t,
         "                        self._check_genfilters()\n"
         "                        self._read_events()\n",
         "                        self._check_genfilters()\n"
         "                        self._read_events()\n"
         "                        if not self.meters_harm_busy:\n"
         "                            self._spawn(self._meters_harm_sync())\n")
t = once(t,
         "             \"devices\": self.device_view, \"passthrough\": self._pass_state()}\n",
         "             \"devices\": self.device_view, \"passthrough\": self._pass_state(),\n"
         "             \"sweep\": self.sweeps.state(), \"meters_harmonics\": dict(self.meters_harm)}\n")

# the FRA page's messages: no level sweep any more; a start is refused while a sweep runs
t = once(t,
         "        action = m.get(\"action\")\n"
         "        if action in (\"level_start\", \"level_cancel\"):\n"
         "            await self._level_message(m, ws, action)\n"
         "            return\n"
         "        if action == \"start\" and self.level_task is not None:\n"
         "            await self._broadcast(json.dumps({\"type\": \"fra_reply\", \"action\": \"start\", \"ok\": False,\n"
         "                                              \"message\": \"A level sweep is running: cancel it first.\",\n",
         "        action = m.get(\"action\")\n"
         "        if action == \"start\" and self.sweeps.running():\n"
         "            await self._broadcast(json.dumps({\"type\": \"fra_reply\", \"action\": \"start\", \"ok\": False,\n"
         "                                              \"message\": \"A sweep is running on the Sweeps page: cancel it \"\n"
         "                                                         \"first.\",\n")
t = cut(t, "    # ---- distortion against level (interfaces.md, Section 21) ----", "    async def pump(self):\n")

t = once(t,
         "                if \"fra\" in self.views[ws] - old:\n"
         "                    for msg in (self.level_status, self.level_result):\n"
         "                        if msg is not None:\n"
         "                            await self._broadcast(msg, sockets=[ws])\n",
         "                if \"sweep\" in self.views[ws] - old:\n"
         "                    await self.sweeps.page_opened(ws)\n")
t = once(t,
         "        elif kind == \"fra\":\n            await self._fra_message(m)\n",
         "        elif kind == \"fra\":\n            await self._fra_message(m)\n"
         "        elif kind == \"sweep\":\n            await self.sweeps.handle(m)\n")
t = once(t,
         "        if self.level_task is not None:  # the FRA page's level sweep plays tone 0 until it ends\n"
         "            t[\"message\"] = \"in use by the level sweep on the FRA page; the change was not made\"\n",
         "        if self.sweeps.uses_tone0():  # the Sweeps page's sweep plays tone 0 until it ends\n"
         "            t[\"message\"] = \"in use by the sweep on the Sweeps page; the change was not made\"\n")
t = once(t,
         "        k = int(min(max(int(m.get(\"slot\", 0)), 0), SOURCE_SLOTS - 1))\n        s = self.sources[k]\n",
         "        k = int(min(max(int(m.get(\"slot\", 0)), 0), SOURCE_SLOTS - 1))\n        s = self.sources[k]\n"
         "        if self.sweeps.uses_source(k):  # the twin tone of a sweep plays there until it ends (Section 26.3)\n"
         "            s[\"message\"] = \"in use by the sweep on the Sweeps page; the change was not made\"\n"
         "            return\n")
t = once(t,
         "        if gw.level_task is not None:  # the level sweep ends without playing the tone again\n"
         "            gw.level_cancel = \"stop\"\n",
         "        gw.sweeps.stop(\"stop\")  # a sweep ends without playing its stimulus again\n")
t = once(t,
         "    async def fra_page(request):\n",
         "    async def sweeps_page(request):\n"
         "        return web.FileResponse(WEB / \"sweeps.html\", headers={\"Cache-Control\": \"no-store\"})\n\n"
         "    async def fra_page(request):\n")
t = once(t, "    app.router.add_get(\"/fra\", fra_page)\n",
         "    app.router.add_get(\"/fra\", fra_page)\n    app.router.add_get(\"/sweeps\", sweeps_page)\n")

# the meters' harmonic readings (Section 26.6)
t = once(t,
         "        {type: \"meters\", action: \"reset\"} starts Leq, the largest levels and the holds again.\"\"\"\n",
         "        {type: \"meters\", action: \"reset\"} starts Leq, the largest levels and the holds again, and\n"
         "        {type: \"meters\", harmonics: {on, tone, window}} sets the harmonic readings (Section 26.6).\"\"\"\n"
         "        h = m.get(\"harmonics\")\n"
         "        if isinstance(h, dict):\n"
         "            c = self.meters_harm\n"
         "            if \"on\" in h:\n"
         "                c[\"on\"] = h[\"on\"] is True\n"
         "            if \"tone\" in h:\n"
         "                c[\"tone\"] = int(min(max(_num(h[\"tone\"], c[\"tone\"]), 0), 3))\n"
         "            if h.get(\"window\") in (\"periods\", \"hann\"):\n"
         "                c[\"window\"] = h[\"window\"]\n"
         "            self.state_dirty = True\n"
         "            await self._meters_harm_sync()\n"
         "            return\n")
t = once(t,
         "    async def _send_lockin(self, t):\n",
         "    def _meters_harm_want(self):\n"
         "        \"\"\"The harmonic readings as they should be in the engine now: ((on, tone, window), (engine, input)). On\n"
         "        while the setting is on, the meters run and at least one page shows the meters view.\"\"\"\n"
         "        c = self.meters_harm\n"
         "        on = bool(c[\"on\"] and self.engine is not None and self.results is not None and\n"
         "                  \"meters\" in self.results.slots and self.meters_interval > 0 and self._wanted(\"meters\"))\n"
         "        return (on, c[\"tone\"], c[\"window\"]) if on else (False,), (self.results_name, self.stream_key)\n"
         "\n"
         "    async def _meters_harm_sync(self):\n"
         "        \"\"\"Code 82 when the harmonic readings should change (interfaces.md, Section 26.6): on with the tone and\n"
         "        the window while a page shows the meters and the setting is on, off as soon as no page shows them, and\n"
         "        on again after a new engine or a new input stream. Off is sent only to the engine that had them on;\n"
         "        a new engine starts with them off.\"\"\"\n"
         "        if self.meters_harm_busy:\n"
         "            return\n"
         "        want = self._meters_harm_want()\n"
         "        sent = self.meters_harm_sent\n"
         "        if sent == want:\n"
         "            return\n"
         "        c = self.meters_harm\n"
         "        if not want[0][0] and (sent is None or not sent[0][0] or sent[1][0] != want[1][0] or\n"
         "                                self.engine is None):\n"
         "            self.meters_harm_sent = want\n"
         "            if c[\"active\"]:\n"
         "                c[\"active\"] = False\n"
         "                self.state_dirty = True\n"
         "            return\n"
         "        self.meters_harm_busy = True\n"
         "        try:\n"
         "            on = want[0][0]\n"
         "            r = await self._cmd(L.CMD_METERS_HARMONICS, iargs=(1 if on else 0, c[\"tone\"],\n"
         "                                                              1 if c[\"window\"] == \"hann\" else 0))\n"
         "            self.meters_harm_sent = want  # a refusal is not repeated until the setting or the engine changes\n"
         "            c[\"active\"] = bool(on and self._ok(r) and r[\"results\"][0] >= 1)\n"
         "            c[\"message\"] = \"\" if self._ok(r) else f\"harmonics refused: {r['reply']}\"\n"
         "            self.state_dirty = True\n"
         "        finally:\n"
         "            self.meters_harm_busy = False\n"
         "\n"
         "    async def _send_lockin(self, t):\n")
t = once(t,
         "            for k, s in enumerate(self.sources):\n"
         "                if s[\"on\"]:\n"
         "                    await self._cmd(L.CMD_SOURCE_OFF, target=k)\n"
         "        self._disconnect(\"gateway stopped\")\n",
         "            for k, s in enumerate(self.sources):\n"
         "                if s[\"on\"]:\n"
         "                    await self._cmd(L.CMD_SOURCE_OFF, target=k)\n"
         "            if self.meters_harm[\"active\"]:  # the meters spend nothing on harmonics once no page shows them\n"
         "                await self._cmd(L.CMD_METERS_HARMONICS, iargs=(0, 0, 0))\n"
         "        self._disconnect(\"gateway stopped\")\n")

if "level_task" in t or "level_cancel" in t or "LS." in t:
    raise SystemExit("a reference to the level sweep is left")
PATH.write_text(t, encoding="utf-8", newline="\n")
print("gateway.py edited")
