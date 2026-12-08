"""Gateway and client: the statistics window of all demodulators follows one setting (the page's chart span), with the
action `stats` (window, reset) sent as LOCKIN_STATS (65). Argument: the frontend folder."""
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


patch("scm_client/lockin.py", [
    ('''CMD_LOCKIN_SET, CMD_LOCKIN_OFF, CMD_LOCKIN_AUTOPHASE, CMD_LOCKIN_RESET, CMD_PLL_SET, CMD_PLL_OFF = 50, 51, 52, 53, 54, 55''',
     '''CMD_LOCKIN_SET, CMD_LOCKIN_OFF, CMD_LOCKIN_AUTOPHASE, CMD_LOCKIN_RESET, CMD_PLL_SET, CMD_PLL_OFF = 50, 51, 52, 53, 54, 55
# every demodulator's statistics window (args[0], s; 0 keeps it) and, iargs[0] bit 0, a new start of the statistics
CMD_LOCKIN_STATS = 65'''),
])

patch("gateway.py", [
    ('''                           "rate": 100.0, "message": "",''',
     '''                           "rate": 100.0, "message": "",
                           # one statistics window for all demodulators (s): the page's strip-chart span
                           "stats_window": 30.0,'''),
    ('''        if act in ("set", "off", "autophase", "reset") and 0 <= j < LK.MAX_DEMODS:
            d = c["demods"][j]
            for k, v in st.items():
                if k in d and k != "on":
                    d[k] = v if isinstance(d[k], str) else type(d[k])(_num(v, d[k]))
            if act == "set":''',
     '''        if act == "stats":  # the statistics window of all demodulators, and a new start of the statistics
            window = _num(m.get("window"), 0.0)
            window = window if window > 0 else 0.0
            reset = bool(m.get("reset"))
            r = await self._cmd(LK.CMD_LOCKIN_STATS, 0, (window,), (1 if reset else 0,))
            if self._ok(r) or r.get("reply") == "no lock-in":  # with no demodulator running the setting is kept
                if window > 0:
                    c["stats_window"] = window
                    for d in c["demods"]:
                        d["window"] = window
            c["message"] = f"statistics: {r['reply']}"
        elif act in ("set", "off", "autophase", "reset") and 0 <= j < LK.MAX_DEMODS:
            d = c["demods"][j]
            for k, v in st.items():
                if k in d and k != "on":
                    d[k] = v if isinstance(d[k], str) else type(d[k])(_num(v, d[k]))
            d["window"] = c["stats_window"]  # one window for all: the statistics setting, not the demodulator's
            if act == "set":'''),
    ('''        """Page message {type: \\"lockin\\", action, index, settings}: action set, off, autophase or reset for
        demodulator `index`, pll_set or pll_off for PLL `index` (commands 50 to 55), fast_set or fast_off for fast
        demodulator `index`, ctl_set or ctl_off for the controller (commands 56 to 59)."""''',
     '''        """Page message {type: \\"lockin\\", action, index, settings}: action set, off, autophase or reset for
        demodulator `index`, pll_set or pll_off for PLL `index` (commands 50 to 55), fast_set or fast_off for fast
        demodulator `index`, ctl_set or ctl_off for the controller (commands 56 to 59), stats with `window` (s) and
        `reset` for every demodulator's statistics (command 65)."""'''),
])
