r"""The spectrum's density view, the main page's side (framework_plan.md, Section 58; the user's choices of 13 December
2026): a Units list beside the spectrum's scale (dBFS per bin, or dBFS/sqrt(Hz)), kept by the page as the scale's
lists are; in the density view the spectrum, its cross-spectrum row, the octave bands (as band power per hertz), the
spectrogram and its slices, the cursors, the peak list and the spectrum's Save CSV (?units=density) take
-10 log10(ENBW x bin width) and the unit per sqrt(Hz), the scale's top moving with it. The measurements table's noise
density follows the gateway to a full-scale sine's power in 1 Hz as 0 dB (dBFS/sqrt(Hz)); its value in V/sqrt(Hz) is
unchanged. Run once from the repository's root; the files keep their line ends:

    python notes/framework/scripts_archive/spectrum_density/density_page.py"""
from pathlib import Path

ROOT = Path.cwd()


def edit(rel, pairs):
    p = ROOT / rel
    s = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    for a, b in pairs:
        a = a.replace("\n", nl)
        b = b.replace("\n", nl)
        k = s.count(a)
        if k != 1:
            raise SystemExit(f"{rel}: {k} matches for:\n{a[:300]}")
        s = s.replace(a, b)
    p.write_bytes(s.encode("utf-8"))
    print("edited", rel)


edit("frontend/web/index.html", [
    ("""<a class="small" href="/api/trace/spectrum.csv" download title="The spectrum shown, in dBFS, with the settings">""",
     """<a class="small" id="spec-csv" href="/api/trace/spectrum.csv" download title="The spectrum shown, in dBFS, with the settings">"""),
    ("""                    <option value="-60">-60 dBFS</option>
                </select>
                <label for="rta-on">""", """                    <option value="-60">-60 dBFS</option>
                </select>
                <label for="spec-units">Units<button type="button" class="info" id="spec-units-help-i" data-info="spec-units-help" aria-label="Information">&#xE946;</button><span id="spec-units-help" class="info-pop" popover="manual">dBFS per bin: each bin's power, a full-scale sine reading 0 dBFS; a tone reads its own level, and the noise floor moves with the FFT length and the window. dBFS/√Hz: the power spectral density, a full-scale sine's power in 1 Hz as 0 dB, each value less 10 log10 of the window's noise bandwidth in Hz (ENBW times the bin width); broadband noise then reads the same whatever the FFT length and window, and a tone reads lower by that amount. The cross-spectrum, the octave bands (band power per hertz), the spectrogram, the cursors, the peaks and Save CSV follow; the measurements and the band power stay as they are. With a calibration: dBV/√Hz, dBu/√Hz or dB SPL/√Hz.</span></label>
                <select id="spec-units" data-persist>
                    <option value="power" selected>dBFS per bin</option>
                    <option value="density">dBFS/√Hz</option>
                </select>
                <label for="rta-on">"""),
])

edit("frontend/web/app.js", [
    # ---- the measurements table's density: the gateway's reference, a full-scale sine's power in 1 Hz
    ("""// The noise density of the measurements is in dB relative to 1 FS^2/Hz (an rms of 1 FS in 1 Hz), not to a full-scale
// sine, whose rms is 1/sqrt 2 FS: in V^2/Hz it is K^2 times as large, which is the level's offset of Eq. (76) plus
// 20 log10 sqrt 2 = 3.01 dB, and the same holds for dBu and dB SPL (Eq. 79). The result is dB relative to 1 V/sqrt(Hz)
// (0.7746 V/sqrt(Hz) for dBu, 20 uPa/sqrt(Hz) for dB SPL), and K 10^(L/20) in V/sqrt(Hz) or Pa/sqrt(Hz).
const DENSITY_SINE_DB = 20 * Math.log10(Math.SQRT2);
const densConverts = ch => CalUnits.system() !== "fs" && chanOffset(ch) !== null;
const densOffset = ch => densConverts(ch) ? chanOffset(ch) + DENSITY_SINE_DB : 0;
const densUnit = ch => densConverts(ch) ? lvlUnit(ch) + "/√Hz" : "dB re FS²/Hz";
""", """// The noise density of the measurements is in dBFS/sqrt(Hz), a full-scale sine's power (0.5 FS^2) in 1 Hz as 0 dB
// (framework_plan.md, Section 58), the reference of the spectrum's levels: it takes the level's offset of Eq. (76) or
// (79) as a level does, giving dB relative to 1 V/sqrt(Hz) (0.7746 V/sqrt(Hz) for dBu, 20 uPa/sqrt(Hz) for dB SPL). In
// V/sqrt(Hz) or Pa/sqrt(Hz) it is K 10^(L/20) / sqrt 2, the rms of a full-scale sine being 1/sqrt 2 FS.
const densConverts = ch => CalUnits.system() !== "fs" && chanOffset(ch) !== null;
const densOffset = ch => densConverts(ch) ? chanOffset(ch) : 0;
const densUnit = ch => densConverts(ch) ? lvlUnit(ch) + "/√Hz" : "dBFS/√Hz";

// The spectrum's density view (framework_plan.md, Section 58): dBFS/sqrt(Hz), a full-scale sine's power in 1 Hz as
// 0 dB. A value in dBFS per bin less 10 log10 of the window's noise bandwidth in Hz (ENBW in bins times the bin width)
// is the density of broadband noise, the same whatever the FFT length and window; a tone reads lower by that amount.
// The page converts what it draws and shows; the engine and the gateway keep dBFS per bin, so the measurements, the
// band power and the peak finding are untouched. The cross-spectrum takes the same shift, as it scales as a power.
const densityView = () => $("spec-units").value === "density";
const densityShift = (enbwBins, binHz) =>
    densityView() && enbwBins > 0 && binHz > 0 ? -10 * Math.log10(enbwBins * binHz) : 0;
const perHz = unit => densityView() ? unit + "/√Hz" : unit;
// The scale's top in the density view: a full-scale sine's density rounded up to 10 dB, so the grid keeps round labels.
const densityTop = shift => shift ? 10 * Math.ceil(shift / 10 - 1e-9) + 0 : 0;  // + 0: no -0
"""),
    ("""    const densValue = (x, c) => x.noise_density_db == null ? null :
        linFactor(c) * Math.pow(10, x.noise_density_db / 20);
""", """    const densValue = (x, c) => x.noise_density_db == null ? null :
        linFactor(c) * Math.pow(10, x.noise_density_db / 20) / Math.SQRT2;  // re a full-scale sine's rms, 1/sqrt 2
"""),
    # ---- the spectrum's scale and drawing
    ("""function specScale() {
    const f = specFrame, cross = !!(f && (f.flags & FLAG_CROSS));
    const n = f ? f.channels - (cross ? 1 : 0) : inputChannels();
    const rows = chanRows(n, lvlUnit);
    if (cross) rows.push(["Cross", crossOffset() === null ? "dBFS" : CalUnits.SYSTEMS[CalUnits.system()].level]);
    return {top: levelTop(Array.from({length: n}, (_, c) => chanOffset(c))), rows};
}
""", """function specScale() {
    const f = specFrame, cross = !!(f && (f.flags & FLAG_CROSS));
    const n = f ? f.channels - (cross ? 1 : 0) : inputChannels();
    const rows = chanRows(n, c => perHz(lvlUnit(c)));
    if (cross) rows.push(["Cross", perHz(crossOffset() === null ? "dBFS" : CalUnits.SYSTEMS[CalUnits.system()].level)]);
    const shift = specShift(f);
    return {top: levelTop(Array.from({length: n}, (_, c) => chanOffset(c))) + densityTop(shift), rows, shift};
}

// The spectrum's density shift (densityShift): the window's ENBW in bins from the settings in force, the bin width
// from the frame shown or the settings.
const specShift = f => densityShift(spectrumEnbw(), f ? f.dx : (state && state.spectrum && state.spectrum.bin_hz) || 0);
"""),
    ("""        // Each row's levels in the units chosen: dBFS plus the channel's offset (interfaces.md, Section 22.6).
        const Yof = ch => {
            const o = ch === crossRow ? (crossOffset() ?? 0) : lvlOffset(ch);
            return o === 0 ? Y : db => Y(db + o);
        };
        if ($("rta-on").checked) {
            const b = parseInt($("rta-bands").value, 10) || 3;
            const enbw = spectrumEnbw();
            for (let ch = 0; ch < f.channels; ch++) {
                if (ch === crossRow) continue;
                const d = f.data.subarray(ch * f.points, (ch + 1) * f.points);
                const bands = octaveBands(f, d, enbw, b, ax.fmin);
                drawOctaveBands(P, ax, X, Yof(ch), bands, cssVar(TRACES[ch % TRACES.length]), ch === 0 ? 0.22 : 0.12);
            }
        } else {""", """        // Each row's levels in the units chosen: dBFS plus the channel's offset (interfaces.md, Section 22.6), and in the
        // density view the spectrum's shift (framework_plan.md, Section 58).
        const Yof = (ch, shift = sc.shift) => {
            const o = (ch === crossRow ? (crossOffset() ?? 0) : lvlOffset(ch)) + shift;
            return o === 0 ? Y : db => Y(db + o);
        };
        if ($("rta-on").checked) {
            const b = parseInt($("rta-bands").value, 10) || 3;
            const enbw = spectrumEnbw();
            for (let ch = 0; ch < f.channels; ch++) {
                if (ch === crossRow) continue;
                const d = f.data.subarray(ch * f.points, (ch + 1) * f.points);
                let bands = octaveBands(f, d, enbw, b, ax.fmin);
                // the density view: each band's power per hertz of its width
                if (densityView()) bands = bands.map(q => ({...q, db: q.db - 10 * Math.log10(q.fhi - q.flo)}));
                drawOctaveBands(P, ax, X, Yof(ch, 0), bands, cssVar(TRACES[ch % TRACES.length]), ch === 0 ? 0.22 : 0.12);
            }
        } else {"""),
    # ---- the cursor
    ("""            const cross = ch === crossRow, co = cross ? crossOffset() : null;
            const o = cross ? (co ?? 0) : lvlOffset(ch);
            const u = cross ? (co === null ? "dBFS" : CalUnits.SYSTEMS[CalUnits.system()].level) : lvlUnit(ch);
            parts.push(`${cross ? "Cross" : "Ch " + (ch + 1)} ${fnum(f.data[ch * f.points + i] + o, 3, 1, true)} ${u}`);""",
     """            const cross = ch === crossRow, co = cross ? crossOffset() : null;
            const o = (cross ? (co ?? 0) : lvlOffset(ch)) + specShift(f);
            const u = perHz(cross ? (co === null ? "dBFS" : CalUnits.SYSTEMS[CalUnits.system()].level) : lvlUnit(ch));
            parts.push(`${cross ? "Cross" : "Ch " + (ch + 1)} ${fnum(f.data[ch * f.points + i] + o, 3, 1, true)} ${u}`);"""),
    # ---- the peak list
    ("""        `${fnum(stale || p.level_dbfs == null ? null : p.level_dbfs + lvlOffset(p.channel), 3, 2, true)} ` +
        `${lvlUnit(p.channel)}</p>`).join(""));""", """        `${fnum(stale || p.level_dbfs == null ? null : p.level_dbfs + lvlOffset(p.channel) + specShift(specFrame), 3, 2,
                true)} ` +
        `${perHz(lvlUnit(p.channel))}</p>`).join(""));"""),
    # ---- the spectrogram
    ("""function sgScale() {
    const ch = sg.cap ? sg.channel : parseInt($("sg-chan").value || "0", 10) || 0;
    const shift = levelTop([chanOffset(ch)]);
    return {ch, off: lvlOffset(ch), shift, unit: lvlUnit(ch),
            top: parseFloat($("sg-top").value) + shift, bottom: parseFloat($("sg-bottom").value) + shift};
}
""", """function sgScale() {
    const ch = sg.cap ? sg.channel : parseInt($("sg-chan").value || "0", 10) || 0;
    // the density view (framework_plan.md, Section 58): the spectrogram's own window and bin width
    const sgWin = state && state.spectrogram ? state.spectrogram.window : $("sg-window").value;
    const binHz = sg.dx || (inputRate() / (parseInt($("sg-nfft").value, 10) || 8192));
    const dens = densityShift(FftDialog.enbwBins(sgWin), binHz);
    const shift = levelTop([chanOffset(ch)]) + densityTop(dens);
    return {ch, off: lvlOffset(ch) + dens, shift, unit: perHz(lvlUnit(ch)),
            top: parseFloat($("sg-top").value) + shift, bottom: parseFloat($("sg-bottom").value) + shift};
}
"""),
    # ---- the scale lists' texts follow the density view's top, which moves with the window and the FFT length
    ("""    FftDialog.refresh();
    refreshSpectralScales();
}
""", """    FftDialog.refresh();
    // in the density view the scale lists' texts carry a top that moves with the window and the FFT length
    if (densityView()) unitLabels(); else refreshSpectralScales();
}
"""),
    # ---- the Units list: everything shown follows at once, and the Save CSV link asks for the same units
    ("""$("rta-bands").addEventListener("change", () => { updateSpecInfo(); requestDraw(); });
""", """$("rta-bands").addEventListener("change", () => { updateSpecInfo(); requestDraw(); });
// The spectrum's Units (framework_plan.md, Section 58): the plots, the scale lists' texts, the cursors and the peaks
// follow at once (unitsChanged), and the Save CSV link asks the gateway for the same units.
let specCsvHref = null;  // the link's path as last set (the element's href reads back as a full address)
function specCsvLink() {
    const dens = densityView(), a = $("spec-csv");
    const href = "/api/trace/spectrum.csv" + (dens ? "?units=density" : "");
    if (specCsvHref !== href) a.href = specCsvHref = href;
    a.title = `The spectrum shown, in ${dens ? "dBFS/√Hz" : "dBFS"}, with the settings`;
}
$("spec-units").addEventListener("change", () => { specCsvLink(); unitsChanged(); });
"""),
    ("""kindFields();
unitLabels();
connect();
""", """kindFields();
unitLabels();
specCsvLink();
connect();
"""),
])
