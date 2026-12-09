"""Interfaces 16.7 in the gateway and the Lock-in page: the bank's `means` (1 or 2) beside `rate`, sent as command
50's args[5] and kept in state.lockin.means; after a change of the means the other demodulators that are on are set
again (their filters start again anyway), so that their noise bandwidth and settling time are those in force; the
page offers the means beside the output rate, and names the fast demodulators' two filters "one section" and
"one-period mean and one section". Run once on the state before the change; it stops at the first anchor that is not
found exactly once.

    python lockin_means_gateway_page.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) / "frontend"


def patch(rel, pairs):
    p = ROOT / rel
    s = p.read_text(encoding="utf-8").replace("\r\n", "\n")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, a[:70], s.count(a))
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8", newline="\n")


patch("scm_client/lockin.py", [
    ('''    args = (float(s.get("freq_hz", 1000.0)), float(s.get("phase_deg", 0.0)) * np.pi / 180.0,
            float(s.get("tau", 0.1)), float(s.get("rate", 100.0)), float(s.get("window", 1.0)))
    return args, (i0, i1, i2, ratio)''',
     '''    # args[5]: the bank's means before each output, 1 or 2 (0 keeps them; interfaces.md, Section 16.7)
    args = (float(s.get("freq_hz", 1000.0)), float(s.get("phase_deg", 0.0)) * np.pi / 180.0,
            float(s.get("tau", 0.1)), float(s.get("rate", 100.0)), float(s.get("window", 1.0)),
            float(s.get("means", 0)))
    return args, (i0, i1, i2, ratio)'''),
])

patch("gateway.py", [
    ('''                           "rate": 100.0, "message": "",''',
     '''                           "rate": 100.0, "message": "",
                           # the bank's means before each output, 1 or 2, used at the next set (Section 16.7), and
                           # the value the engine has, so that a change sets the other demodulators again
                           "means": 2, "means_applied": 2,'''),
    ('''        if "rate" in m:
            c["rate"] = max(1.0, _num(m.get("rate"), c["rate"]))''',
     '''        if "rate" in m:
            c["rate"] = max(1.0, _num(m.get("rate"), c["rate"]))
        if "means" in m:
            c["means"] = 1 if int(_num(m.get("means"), c["means"])) == 1 else 2'''),
    ('''                args, iargs = LK.demod_command(dict(nd, rate=c["rate"]))
                r = await self._cmd(LK.CMD_LOCKIN_SET, j, args, iargs)
                if self._ok(r):
                    res = r["results"]
                    d.update(nd, on=True, enbw=float(res[0]), settle_s=float(res[1]))
                    say("demod", f"demodulator {j + 1}: ENBW {res[0]:.4f} Hz, settles in {res[1]:.2f} s, "
                                 f"output rate {res[2]:.1f} Sa/s")''',
     '''                args, iargs = LK.demod_command(dict(nd, rate=c["rate"], means=c["means"]))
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
                                o.update(enbw=float(r2["results"][0]), settle_s=float(r2["results"][1]))'''),
])

patch("web/lockin.js", [
    ('''    send(Object.assign({type: "lockin", action: action, index: demodIndex(), rate: num("li-rate", 100)}, extra || {}));''',
     '''    send(Object.assign({type: "lockin", action: action, index: demodIndex(), rate: num("li-rate", 100),
                        means: parseInt($("li-means").value, 10)}, extra || {}));'''),
    ('''    if (!$("li-rate").dataset.touched) $("li-rate").value = cfg.rate;''',
     '''    if (!$("li-rate").dataset.touched) $("li-rate").value = cfg.rate;
    if (!$("li-means").dataset.touched && cfg.means) $("li-means").value = String(cfg.means);'''),
    ('''$("li-rate").addEventListener("change", () => { $("li-rate").dataset.touched = "1"; });''',
     '''$("li-rate").addEventListener("change", () => { $("li-rate").dataset.touched = "1"; });
$("li-means").addEventListener("change", () => { $("li-means").dataset.touched = "1"; });'''),
])

patch("web/lockin.html", [
    ('''One rate serves all demodulators; the engine takes the nearest rate that divides the sample rate and is fast enough for the shortest filter. It applies at the next Set.</span></h2>''',
     '''One rate serves all demodulators; the engine takes the nearest rate that divides the sample rate and is fast enough for the shortest filter. Each output is one or two means of the filtered values over the frames since the output before, which keep what the filter leaves at multiples of the output rate from landing on 0 Hz; two (the default) reject more and delay by one output period, one by half of it. Both apply at the next Set, and a change of the means starts every filter again.</span></h2>'''),
    ('''                <label for="li-rate">Rate asked for (Sa/s)</label>
                <input id="li-rate" type="number" min="1" step="any" value="100">''',
     '''                <label for="li-rate">Rate asked for (Sa/s)</label>
                <input id="li-rate" type="number" min="1" step="any" value="100">
                <label for="li-means">Means before each output</label>
                <select id="li-means"><option value="2" selected>2</option><option value="1">1</option></select>'''),
    ('''<select id="li-f-poles"><option value="1">1 pole</option><option value="2">2 poles</option></select>''',
     '''<select id="li-f-poles"><option value="1">one section</option><option value="2">one-period mean and one section</option></select>'''),
])
print("done")
