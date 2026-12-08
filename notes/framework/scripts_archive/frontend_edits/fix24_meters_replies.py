"""Usability review 2.4 and 2.5: the engine's replies to the meters' interval and reset reach the Meters page's
toolbar (a refusal in the error colour), and a panel's Add to trend opens the folded trend box so that its result or
refusal is seen. Argument: the frontend folder."""
import sys

root = sys.argv[1]


def patch(rel, reps):
    path = f"{root}/{rel}"
    s = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in reps:
        old = old.replace("\n", nl)
        new = new.replace("\n", nl)
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", rel)


patch("gateway.py", [
    ('''        if m.get("action") == "reset":
            await self._cmd(MT.CMD_METERS_RESET)
            return
        if "interval_s" in m:
            self.meters_interval = float(m["interval_s"])
            await self._cmd(MT.CMD_METERS_SET, args=(self.meters_interval,))''',
     '''        if m.get("action") == "reset":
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
            self.state_dirty = True'''),
    ('''             "counters_message": self.counters_message,''',
     '''             "counters_message": self.counters_message,
             "meters_message": self.meters_message, "meters_interval": self.meters_interval,'''),
    ('''        self.meters_interval = 0.1''',
     '''        self.meters_interval = 0.1
        self.meters_message = ""  # the engine's reply to the last refused interval or to a reset, for the Meters page'''),
])

patch("web/meters.html", [
    ('''        <span id="mt-info" class="small value"></span>''',
     '''        <span id="mt-info" class="small value"></span>
        <span id="mt-msg" class="small" role="status"></span>'''),
])

patch("web/meters.js", [
    ('''function showState(m) {
    const st = $("status");
    st.textContent = m.status;
    st.className = "status-" + m.level;
}''',
     '''function showState(m) {
    const st = $("status");
    st.textContent = m.status;
    st.className = "status-" + m.level;
    // the engine's reply to the interval or the reset; a refusal in the error colour (usability review 2.4)
    const msg = m.meters_message || "";
    $("mt-msg").textContent = msg;
    $("mt-msg").className = "small" + (/refused/.test(msg) ? " status-error" : "");
}'''),
    ('''    el.querySelector('[data-act="trend"]').addEventListener("click", () => addTrace(traceSpec(panel)));''',
     '''    el.querySelector('[data-act="trend"]').addEventListener("click", () => {
        $("mt-trend-box").open = true;  // the trend's answer (added, or why not) is written inside that box
        addTrace(traceSpec(panel));
    });'''),
])
