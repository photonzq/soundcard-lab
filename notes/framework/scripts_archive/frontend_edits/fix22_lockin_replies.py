"""Usability review 2.2 and 2.3: the lock-in's replies go to the panel they answer (demodulator, PLL, fast
demodulators, controller, statistics), each panel shows only its own, refusals in the error colour; the last Set's ENBW
and settling time stay beside the selected demodulator's time constant; the gateway keeps a setting only when the
engine accepts it. Argument: the frontend folder."""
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
    ('''                                     "poles": 4, "tau": 0.1, "periods": 0, "ratio_to": -1, "window": 1.0}''',
     '''                                     "poles": 4, "tau": 0.1, "periods": 0, "ratio_to": -1, "window": 1.0,
                                     "enbw": 0.0, "settle_s": 0.0}'''),
    ('''                           "rate": 100.0, "message": "",''',
     '''                           "rate": 100.0, "message": "",
                           # the last reply per panel, so that each panel shows only its own (usability review 2.2)
                           "messages": {"demod": "", "pll": "", "fast": "", "ctl": "", "stats": ""},'''),
    # helpers and the handler body
    ('''        c = self.lockin_cfg
        act = m.get("action")
        j = int(_num(m.get("index"), 0))
        st = m.get("settings") or {}''',
     '''        c = self.lockin_cfg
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
            return f"refused: {r['reply']}" + ("; the settings in force stay" if was_on else "")'''),
    ('''            c["message"] = f"statistics: {r['reply']}"''',
     '''            say("stats", f"statistics: {r['reply']}")'''),
    ('''            d = c["demods"][j]
            for k, v in st.items():
                if k in d and k != "on":
                    d[k] = v if isinstance(d[k], str) else type(d[k])(_num(v, d[k]))
            d["window"] = c["stats_window"]  # one window for all: the statistics setting, not the demodulator's
            if act == "set":
                args, iargs = LK.demod_command(dict(d, rate=c["rate"]))
                r = await self._cmd(LK.CMD_LOCKIN_SET, j, args, iargs)
                if self._ok(r):
                    d["on"] = True
                    res = r["results"]
                    c["message"] = (f"demodulator {j + 1}: ENBW {res[0]:.4f} Hz, settles in {res[1]:.2f} s, "
                                    f"output rate {res[2]:.1f} Sa/s")
                else:
                    c["message"] = f"demodulator {j + 1}: {r['reply']}"''',
     '''            d = c["demods"][j]
            if act == "set":
                nd = merged(d)
                nd["window"] = c["stats_window"]  # one window for all: the statistics setting, not the demodulator's
                args, iargs = LK.demod_command(dict(nd, rate=c["rate"]))
                r = await self._cmd(LK.CMD_LOCKIN_SET, j, args, iargs)
                if self._ok(r):
                    res = r["results"]
                    d.update(nd, on=True, enbw=float(res[0]), settle_s=float(res[1]))
                    say("demod", f"demodulator {j + 1}: ENBW {res[0]:.4f} Hz, settles in {res[1]:.2f} s, "
                                 f"output rate {res[2]:.1f} Sa/s")
                else:
                    say("demod", f"demodulator {j + 1}: {refused(r, d['on'])}")'''),
    ('''                    elif act == "autophase":
                        d["phase_deg"] = math.degrees(r["results"][0])
                c["message"] = f"demodulator {j + 1}: {r['reply']}"''',
     '''                    elif act == "autophase":
                        d["phase_deg"] = math.degrees(r["results"][0])
                say("demod", f"demodulator {j + 1}: {r['reply']}")'''),
    ('''            p = c["plls"][j]
            for k, v in st.items():
                if k in p and k != "on":
                    p[k] = type(p[k])(_num(v, p[k]))
            if act == "pll_set":
                r = await self._cmd(LK.CMD_PLL_SET, j, (p["f_start"], p["bandwidth"], p["lock_limit"],
                                                        p["min_amplitude"]), (p["channel"],))
            else:
                r = await self._cmd(LK.CMD_PLL_OFF, j)
            if self._ok(r):
                p["on"] = act == "pll_set"
            c["message"] = f"PLL {j + 1}: {r['reply']}"''',
     '''            p = c["plls"][j]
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
                say("pll", f"PLL {j + 1}: {r['reply']}")'''),
    ('''            fs = c["fast"][j]
            for k, v in st.items():
                if k in fs and k != "on":
                    fs[k] = v if isinstance(fs[k], str) else type(fs[k])(_num(v, fs[k]))
            if act == "fast_set":
                args, iargs = LK.fast_command(fs)
                r = await self._cmd(LK.CMD_FAST_SET, j, args, iargs)
                if self._ok(r):
                    res = r["results"]
                    c["message"] = (f"fast demodulator {j + 1}: ENBW {res[0]:.4f} Hz, settles in {res[1]:.2f} s")
                else:
                    c["message"] = f"fast demodulator {j + 1}: {r['reply']}"
            else:
                r = await self._cmd(LK.CMD_FAST_OFF, j)
                c["message"] = f"fast demodulator {j + 1}: {r['reply']}"
            if self._ok(r):
                fs["on"] = act == "fast_set"''',
     '''            fs = c["fast"][j]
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
                say("fast", f"fast demodulator {j + 1}: {r['reply']}")'''),
    ('''            cc = c["ctl"]
            for k, v in st.items():
                if k in cc and k != "on":
                    cc[k] = v if isinstance(cc[k], str) else type(cc[k])(_num(v, cc[k]))
            if act == "ctl_set":
                args, iargs = LK.ctl_command(cc)
                r = await self._cmd(LK.CMD_CTL_SET, 0, args, iargs)
            else:
                r = await self._cmd(LK.CMD_CTL_OFF, 0)
            if self._ok(r):
                cc["on"] = act == "ctl_set"
            c["message"] = f"controller: {r['reply']}"''',
     '''            cc = c["ctl"]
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
                say("ctl", f"controller: {r['reply']}")'''),
])

patch("web/lockin.html", [
    ('''                <label for="li-ratio">Ratio to</label>
                <select id="li-ratio"><option value="-1">none</option></select>
            </div>''',
     '''                <label for="li-ratio">Ratio to</label>
                <select id="li-ratio"><option value="-1">none</option></select>
            </div>
            <p id="li-filter-info" class="small"></p>'''),
    ('''                <div id="li-f-read" class="small value"></div>''',
     '''                <div id="li-f-read" class="small value"></div>
                <p id="li-f-msg" class="small"></p>'''),
    ('''            <div class="buttons"><button id="li-pset">Start</button><button id="li-poff">Stop</button></div>''',
     '''            <div class="buttons"><button id="li-pset">Start</button><button id="li-poff">Stop</button></div>
            <p id="li-p-msg" class="small"></p>'''),
    ('''title="Empties the history of the strip chart and the X-Y plot and starts the engine's statistics again; the gateway's history for Save CSV is kept">Clear</button></div>''',
     '''title="Empties the history of the strip chart and the X-Y plot and starts the engine's statistics again; the gateway's history for Save CSV is kept">Clear</button>
                    <span id="li-stats-msg" class="small status-error"></span></div>'''),
])

patch("web/lockin.js", [
    ('''    $("li-msg").textContent = cfg.message || "";
    // the controller's own reply beside it (the gateway keeps one message for the whole lock-in): a refusal such as
    // "controller settings out of range" in the error colour, so that it is seen where Set was pressed
    if ((cfg.message || "").startsWith("controller:")) {
        const ok = /controller (set|off)$/.test(cfg.message);
        $("li-c-msg").textContent = ok ? cfg.message : cfg.message + (cfg.ctl.actuator === "amplitude" ?
            " (an amplitude limit is at most 1 FS peak, the minimum below the maximum)" : "");
        $("li-c-msg").className = "small" + (ok ? "" : " status-error");
    }''',
     '''    showReplies();'''),
    ('''// The offset: value in frames and milliseconds, where it came from, and whether it belongs to the present streams.''',
     '''// Each panel's own reply from the gateway (usability review 2.2): the demodulator's, the PLL's, the fast
// demodulators', the controller's, and under the strip chart only a refused statistics request. A refusal is shown in
// the error colour where its Set was pressed. The selected demodulator's filter as last set stays beside its time
// constant: the ENBW and the settling time to 99 %.
const isRefusal = t => /refused|out of range|no lock-in|no such|no output|not |failed|unknown/i.test(t || "");
function reply(id, text, hint) {
    const bad = isRefusal(text);
    $(id).textContent = (text || "") + (bad && hint ? ` (${hint})` : "");
    $(id).className = "small" + (bad ? " status-error" : "");
}

function showReplies() {
    const msgs = cfg.messages || {};
    const j = demodIndex();
    if (!engineOnly(j)) reply("li-msg", msgs.demod);
    reply("li-p-msg", msgs.pll);
    reply("li-f-msg", msgs.fast);
    reply("li-c-msg", msgs.ctl, cfg.ctl.actuator === "amplitude" ?
          "an amplitude limit is at most 1 FS peak, the minimum below the maximum" :
          cfg.ctl.actuator === "frequency" ? "frequency limits above 0 Hz and below half the sample rate" : "");
    $("li-stats-msg").textContent = isRefusal(msgs.stats) ? msgs.stats : "";
    const d = cfg.demods[j];
    $("li-filter-info").textContent = d.on && d.enbw > 0 ?
        `As set: ENBW ${fixedText(d.enbw, 4)} Hz, settles to 99 % in ${fixedText(d.settle_s, 2)} s` : "";
}

// The offset: value in frames and milliseconds, where it came from, and whether it belongs to the present streams.'''),
])
