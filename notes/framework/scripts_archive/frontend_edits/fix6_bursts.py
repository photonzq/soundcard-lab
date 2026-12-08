"""Usability review 1.4: a source's bursts survive a change of its settings and a start: the gateway sends them again
after every source set, stores burst values only when they are valid or accepted, and says so. Argument: the frontend
folder."""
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
    ('''        for key in ("freq", "freq2", "level_db", "value", "duty", "phase_deg", "length", "fade_ms", "repeat",
                    "ramp_ms", "burst_period", "burst_on"):
            if key in m:
                s[key] = _num(m[key], s[key])''',
     '''        for key in ("freq", "freq2", "level_db", "value", "duty", "phase_deg", "length", "fade_ms", "repeat",
                    "ramp_ms"):
            if key in m:
                s[key] = _num(m[key], s[key])
        # The bursts change only with "Set the bursts" (a message with `burst`), and are stored only when valid.
        period = _num(m.get("burst_period"), s["burst_period"]) if "burst" in m else s["burst_period"]
        on_s = _num(m.get("burst_on"), s["burst_on"]) if "burst" in m else s["burst_on"]'''),
    ('''        if "burst" in m:
            r = await self._cmd(L.CMD_SOURCE_BURST, target=k, args=(s["burst_period"], s["burst_on"]))
            s["message"] = r["reply"]
            return''',
     '''        if "burst" in m:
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
            return'''),
    ('''                s["info"] = r["results"][2]
                self.source_playing |= 1 << k
            s["message"] = r["reply"]''',
     '''                s["info"] = r["results"][2]
                self.source_playing |= 1 << k
            s["message"] = r["reply"]
            if self._ok(r) and s["burst_period"] > 0:
                # a source set makes a new source in the engine, without bursts: send them again (the generator
                # applies the two commands in order, so the bursts take hold from the new source's start)
                rb = await self._cmd(L.CMD_SOURCE_BURST, target=k, args=(s["burst_period"], s["burst_on"]))
                if not self._ok(rb):
                    s["burst_period"], s["burst_on"] = 0.0, 0.0
                    s["message"] += f"; bursts refused ({rb['reply']}), so it plays continuously"'''),
])
