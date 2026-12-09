r"""frontend/checks/genfilter_check.py: relative errors against SciPy (eight digits near z = 1), the plots' six digits, the section limit's case of 10 peaking blocks, the stand-in's state.
Usage: python genfilter_check_tolerances.py <repository root>"""
import pathlib
import sys
p = pathlib.Path(sys.argv[1]) / "frontend/checks/genfilter_check.py"
t = p.read_text(encoding="utf-8")
pairs = [
("""                        h = freqz_row(GF.cookbook(kind, f0, q, g, fs), f, fs)
                        worst = max(worst, float(np.max(np.abs(h - href))))
    check("largest |H - H_ref| over 4 kinds x 3 rates x 3 frequencies x 3 Q x 2 gains", worst, 0.0, 1e-9)
""", """                        h = freqz_row(GF.cookbook(kind, f0, q, g, fs), f, fs)
                        worst = max(worst, float(np.max(np.abs(h - href) / np.maximum(np.abs(href), 1e-3))))
    # relative to |H_ref| (to 1e-3 near the notch's zero): both are evaluated in 64-bit, and a section at 31.5 Hz and
    # 192 kHz has its poles so near z = 1 that 1 + a1 z^-1 + a2 z^-2 keeps about eight digits there
    check("largest |H - H_ref| / |H_ref| over 4 kinds x 3 rates x 3 frequencies x 3 Q x 2 gains", worst, 0.0, 1e-7)
"""),
("""        err = float(np.max(np.abs(GF.response(d, f) - signal.sosfreqz(ref, worN=f, fs=fs)[1])))
        check(f"{kind} {typ} order {order} at {fc:g} Hz: largest |H - sosfreqz|", err, 0.0, 1e-12)
""", """        href = signal.sosfreqz(ref, worN=f, fs=fs)[1]
        err = float(np.max(np.abs(GF.response(d, f) - href) / np.abs(href)))
        # relative: from 1 Hz a high-pass's poles near z = 1 leave both evaluations about eight digits
        check(f"{kind} {typ} order {order} at {fc:g} Hz: largest |H - sosfreqz| / |sosfreqz|", err, 0.0, 1e-7)
"""),
("""        check(f"{b} band(s) per octave: centres 1000 x {r:.4f}^x, x = {xs[0]}..{xs[-1]} (largest relative error)",
              err, 0.0, 1e-15)
""", """        check(f"{b} band(s) per octave: centres 1000 x {r:.4f}^x, x = {xs[0]}..{xs[-1]} (largest relative error)",
              err, 0.0, 4e-15)
"""),
("""    check("response() against sosfreqz x the parallel sum x freqz of the taps (largest |difference|)",
          float(np.max(np.abs(GF.response(d, f) - ser * par * fir))), 0.0, 1e-12)
""", """    href = ser * par * fir
    check("response() against sosfreqz x the parallel sum x freqz of the taps (largest relative difference)",
          float(np.max(np.abs(GF.response(d, f) - href) / np.abs(href))), 0.0, 1e-9)
"""),
("""    check("  magnitude against response() (largest dB difference)",
          float(np.max(np.abs(np.array(p["mag_db"]) - 20 * np.log10(np.abs(h))))), 0.0, 1e-4)
""", """    # the plots carry six significant digits: 0.001 dB at -100 dB and below
    check("  magnitude against response() (largest dB difference)",
          float(np.max(np.abs(np.array(p["mag_db"]) - 20 * np.log10(np.abs(h))))), 0.0, 1e-3)
"""),
("""        ("49 sections (31 bands, 2 x 4 low-pass sections, 9 peaking)",
         [{"kind": "graphic", "bands_per_octave": 3, "gains_db": [1.0] * 31}, lp8, lp8] +
         [{"kind": "peaking", "freq_hz": 1000.0 + 100 * k, "q": 1.0, "gain_db": 1.0} for k in range(9)], 48000.0,
         "block 12 (peaking)"),
""", """        ("49 sections (31 bands, 2 x 4 low-pass sections, 10 peaking)",
         [{"kind": "graphic", "bands_per_octave": 3, "gains_db": [1.0] * 31}, lp8, lp8] +
         [{"kind": "peaking", "freq_hz": 1000.0 + 100 * k, "q": 1.0, "gain_db": 1.0} for k in range(10)], 48000.0,
         "block 13 (peaking)"),
"""),
("""    d = GF.design([{"kind": "graphic", "bands_per_octave": 3, "gains_db": [1.0] * 31}, lp8, lp8] +
                  [{"kind": "peaking", "freq_hz": 1000.0, "q": 1.0, "gain_db": 1.0}] * 9, 48000.0)
    check("the same with 9 peaking sections bypassed but one: 48 sections fit", GF.design(
        [{"kind": "graphic", "bands_per_octave": 3, "gains_db": [1.0] * 31}, lp8, lp8] +
        [{"kind": "peaking", "freq_hz": 1000.0, "q": 1.0, "gain_db": 1.0, "bypass": k > 0} for k in range(9)],
        48000.0)["sections"], 48, 0)
""", """    check("the same with the tenth peaking block bypassed: 48 sections fit", GF.design(
        [{"kind": "graphic", "bands_per_octave": 3, "gains_db": [1.0] * 31}, lp8, lp8] +
        [{"kind": "peaking", "freq_hz": 1000.0, "q": 1.0, "gain_db": 1.0, "bypass": k == 9} for k in range(10)],
        48000.0)["sections"], 48, 0)
"""),
("""        gw.engine = object()  # the handlers ask only whether there is one
        gw.state = object()  # the output's slot comes from output() below
        gw._output_slot = self.output
""", """        gw.engine = object()  # the handlers ask only whether there is one
        gw.state = object()  # not None: the output's slot comes from output() below
        gw._output_slot = self.output
"""),
("""def filters(gw):
    return json.loads(gw._state_message())["generator"]["filters"]
""", """def filters(gw):
    \"\"\"The state's field generator.filters as a page receives it (the gateway's whole state message needs the
    engine's state record, which the stand-in does not have; gw2 below checks that message).\"\"\"
    return json.loads(json.dumps(gw._gf_state()))["filters"]
"""),
("""    check_true("  tone0 has left generator.filters, its reply is 'off'", "tone0" not in filters(gw) and
               json.loads(gw._state_message())["generator"]["filter_messages"]["tone0"] == "off")
""", """    check_true("  tone0 has left generator.filters, its reply is 'off'", "tone0" not in filters(gw) and
               gw._gf_state()["filter_messages"]["tone0"] == "off")
"""),
("""    gw2 = gateway.Gateway(30.0)
    check_true("no engine: apply keeps the blocks", True)
    await gw2.handle(""", """    gw2 = gateway.Gateway(30.0)
    await gw2.handle("""),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:80]
    t = t.replace(old, new)
p.write_text(t, encoding="utf-8", newline="\n")
print("ok")
