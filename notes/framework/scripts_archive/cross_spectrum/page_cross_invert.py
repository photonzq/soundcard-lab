"""The main page's Invert second tick in the Cross-spectrum box (plan Section 85.6, the user's case 3 of Section 85.5):

- frontend/web/index.html: the tick after Channels, shown while the cross-spectrum is on, with its information button
  and an empty tip that info_tips_apply.py then fills;
- frontend/web/app.js: the spectrum message carries `invert`; the state sets the tick (also when another page changed
  it); a change sends the spectrum's settings; the box's summary says "second inverted"; the correlation's line says
  "inverted" for a negative peak and no longer speaks of a positive value;
- notes/framework/scripts_archive/frontend_edits/info_tips_texts_main.py: the Cross-spectrum tip names the tick and
  describes the peak as the value of largest magnitude with its sign; a new tip for the tick.

Then run, from the repository root:
  python notes/framework/scripts_archive/frontend_edits/info_tips_apply.py . \
      notes/framework/scripts_archive/frontend_edits/info_tips_texts_main.py --only cross-help,cross-inv-help
Each replacement must find its text exactly once; refuses to run twice. Run from the repository root.
"""
from pathlib import Path

EDITS = []


def edit(path, old, new):
    EDITS.append((path, old, new))


edit("frontend/web/index.html",
     '                    <span class="pair" data-crosson="on"><select id="cross-a"></select> and <select id="cross-b"></select></span>\n'
     '                </div>\n',
     '                    <span class="pair" data-crosson="on"><select id="cross-a"></select> and <select id="cross-b"></select></span>\n'
     '                    <label for="cross-inv" data-crosson="on">Invert second<button type="button" class="info" id="cross-inv-help-i" '
     'data-info="cross-inv-help" aria-label="Information">&#xE946;</button><span id="cross-inv-help" class="info-pop" '
     'popover="manual"></span></label>\n'
     '                    <input id="cross-inv" type="checkbox" data-crosson="on" title="Takes the second channel with the '
     'opposite sign, for an input that inverts the signal the two share">\n'
     '                </div>\n')

edit("frontend/web/app.js",
     '                        pair: [listChannel("cross-a", kept[0], 0), listChannel("cross-b", kept[1], 1)],\n',
     '                        pair: [listChannel("cross-a", kept[0], 0), listChannel("cross-b", kept[1], 1)],\n'
     '                        invert: $("cross-inv").checked,  // the second channel with the opposite sign (Section 85.6)\n')
edit("frontend/web/app.js",
     '        $("cross").value = m.spectrum.cross;\n',
     '        $("cross").value = m.spectrum.cross;\n'
     '        $("cross-inv").checked = !!m.spectrum.invert;\n')
edit("frontend/web/app.js",
     '    if ($("avg-reject").checked !== !!m.spectrum.reject_overload) {  // another page changed it\n'
     '        $("avg-reject").checked = !!m.spectrum.reject_overload;\n'
     '        averagingInputs();\n'
     '    }\n',
     '    if ($("avg-reject").checked !== !!m.spectrum.reject_overload) {  // another page changed it\n'
     '        $("avg-reject").checked = !!m.spectrum.reject_overload;\n'
     '        averagingInputs();\n'
     '    }\n'
     '    if ($("cross-inv").checked !== !!m.spectrum.invert) {  // another page changed it\n'
     '        $("cross-inv").checked = !!m.spectrum.invert;\n'
     '        crossFields();\n'
     '    }\n')
edit("frontend/web/app.js",
     '["nfft", "window", "overlap", "avg-count", "avg-seconds", "cross", "cross-a", "cross-b"].forEach(id =>\n',
     '["nfft", "window", "overlap", "avg-count", "avg-seconds", "cross", "cross-a", "cross-b", "cross-inv"].forEach(id =>\n')
edit("frontend/web/app.js",
     '["cross", "cross-a", "cross-b"].forEach(id => $(id).addEventListener("change", () => crossFields()));\n',
     '["cross", "cross-a", "cross-b", "cross-inv"].forEach(id => $(id).addEventListener("change", () => crossFields()));\n')
edit("frontend/web/app.js",
     '        `Cross-spectrum: ${CROSS_TEXT[form] || form}, channels ${a} and ${b}${extra || ""}` :\n',
     '        `Cross-spectrum: ${CROSS_TEXT[form] || form}, channels ${a} and ${b}` +\n'
     '        `${$("cross-inv").checked ? ", second inverted" : ""}${extra || ""}` :\n')
edit("frontend/web/app.js",
     '        else if (!Number.isFinite(k.delay_s)) t = "No peak: the correlation has no positive value";\n'
     '        else t = `Ch ${k.b + 1} against Ch ${k.a + 1}: ${fnum(k.delay_s * 1e3, 3, 4, true)} ms, ` +\n'
     '                 `${fnum(k.lag_frames, 5, 2, true)} frames; peak ${fnum(k.peak, 1, 3, true)}`;\n',
     '        else if (!Number.isFinite(k.delay_s)) t = "No peak: the correlation is zero";\n'
     '        // a negative peak: the second input inverts the signal the two share (Section 85.6)\n'
     '        else t = `Ch ${k.b + 1} against Ch ${k.a + 1}: ${fnum(k.delay_s * 1e3, 3, 4, true)} ms, ` +\n'
     '                 `${fnum(k.lag_frames, 5, 2, true)} frames; peak ${fnum(k.peak, 1, 3, true)}` +\n'
     '                 (k.peak < 0 ? " (inverted)" : "");\n')

TEXTS = "notes/framework/scripts_archive/frontend_edits/info_tips_texts_main.py"
edit(TEXTS,
     "where it is not positive the row has a gap. The magnitude\n",
     "where it is not positive the row has a gap, and an input\n"
     "that inverts the common signal needs Invert second. The magnitude\n")
edit(TEXTS,
     "share. The line under the plot gives the delay of $b$ against $a$ in ms and in frames and the peak's height: the\n"
     "largest value $\\rho_0$, at lag $\\tau_0$,",
     "share. The line under the plot gives the delay of $b$ against $a$ in ms and in frames and the peak's height: the\n"
     "value of largest magnitude $\\rho_0$, at lag $\\tau_0$,")
edit(TEXTS,
     "or no peak when no value is positive. The averaging is that of the spectrum,",
     "or no peak when every value is zero. A negative height, marked inverted, means that the second input inverts the\n"
     "signal the two channels share; Invert second makes it positive. The averaging is that of the spectrum,")
edit(TEXTS,
     "frame overlap, and the division restores the height but not the noise of the overlap lost.\"\"\"\n",
     "frame overlap, and the division restores the height but not the noise of the overlap lost.\"\"\"\n"
     "\n"
     "TIPS[\"index.html\", \"cross-inv-help\"] = r\"\"\"Takes channel $b$, the one chosen in the second list of Channels, "
     "with the opposite sign, so that\n"
     "the averaged products become $\\langle X_{a,k}^{*}\\left(-X_{b,k}\\right)\\rangle$, the negative of the cross-spectrum "
     "without it,\n"
     "$X_{a,k}$ and $X_{b,k}$ being the transforms of channels $a$ and $b$ at bin $k$ and $\\langle\\cdot\\rangle$ their average\n"
     "over the FFT frames. Tick it when the second input inverts the signal the two channels share, as when the two legs\n"
     "of a balanced output go to the two inputs or one path has an inverting stage. The common signal's real part is\n"
     "then negative in every bin, so Real part (preferred) leaves a gap where the common signal lies, and the\n"
     "correlation's peak is negative. With the tick, Real part (preferred) draws the common signal and the correlation's\n"
     "peak is positive at the same lag; Magnitude is the same either way. Without the tick, a negative peak, marked\n"
     "inverted in the line under the correlation plot, says that the second input inverts. Changing it starts the\n"
     "average again.\"\"\"\n")


def main():
    if 'id="cross-inv"' in Path("frontend/web/index.html").read_text(encoding="utf-8"):
        raise SystemExit("the tick is there already: nothing written")
    texts = {}
    for path, old, new in EDITS:
        if path not in texts:
            raw = Path(path).read_bytes().decode("utf-8")
            texts[path] = [raw.replace("\r\n", "\n"), "\r\n" if "\r\n" in raw else "\n"]
        t = texts[path][0]
        if t.count(old) != 1:
            raise SystemExit(f"{path}: the text to replace occurs {t.count(old)} times, expected 1; nothing written:\n{old}")
        texts[path][0] = t.replace(old, new)
    for path, (t, nl) in texts.items():
        Path(path).write_bytes(t.replace("\n", nl).encode("utf-8"))
        print(f"{path}: edited")


if __name__ == "__main__":
    main()
