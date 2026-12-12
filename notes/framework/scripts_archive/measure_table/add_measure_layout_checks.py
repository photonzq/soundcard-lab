"""Adds the checks of the measurements tables' fixed layout (interfaces.md, Section 9.4) to
frontend/checks/page_logic_check.js, before its block of multitone and crosstalk rows.
Run from the repository's root:  python add_measure_layout_checks.py
"""
from pathlib import Path

P = Path("frontend/checks/page_logic_check.js")
raw = P.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")

ANCHOR = "// ---- multitone TD+N and crosstalk rows in spectrum measurement table ---"
BLOCK = r'''// ---- the measurements tables in a fixed layout (interfaces.md, Section 9.4) ----------------------------------------
// A value keeps to MT_NUM (10) characters: its row's decimals, fewer while too long, then scientific notation.
console.log("the measurements tables in a fixed layout");
for (const [v, dec, want] of [[1000.02, 2, "1000.02"], [123456.789, 3, "123456.789"], [1234567.891, 3, "1234567.89"],
                             [-1234567.891, 3, "-1234567.9"], [12345678901, 2, "1.2346e+10"],
                             [-12345678901, 2, "-1.235e+10"], [0.0000123, 5, "0.00001"], [null, 2, "-"]])
    check(`mtFit(${v}, ${dec}) is "${want}" (1 = yes; got "${run(`mtFit(${v}, ${dec})`)}")`,
          run(`mtFit(${v}, ${dec})`) === want ? 1 : 0, 1, 0);
// The columns of both tables, from the colgroup: their widths in characters.
const mtCols = id => [...elements[id].innerHTML.matchAll(/<col style="width: (\d+)ch">/g)].map(x => +x[1]);
const extreme = (f, k) => ({type: "readout", peaks: [], triggered: true, missed_frames: 0, segments: 4, target: 0,
    complete: false, hold: false, data_seconds: 1.0, source: "engine", run_state: "running",
    measurements: {
        waveform: [0, 1].map(() => ({mean: 0.001 * k, rms: 0.07 * k, ac_rms: 0.07 * k, max: 0.1 * k, min: -0.1 * k,
                                     pp: 0.2 * k, crest: 1.414 * k, rms_dbfs: -20 * k, freq_hz: f})),
        spectrum: [0, 1].map(() => ({f1_hz: f, level_dbfs: -20 * k, harmonics: [{n: 2, dbc: -61.3 * k}],
            thd_pct: 0.086 * k, thd_db: -61.3, thdn_pct: 65.7 * k, thdn_db: -3.6, sinad_db: 3.6, snr_db: 5.7,
            enob: 4.6, noise_dbfs: -31.6 * k, noise_density_db: -130 * k, noise_a_dbfs: -33 * k, snr_a_db: 7,
            band_hz: [20, 20000]}))}});
deliver(JSON.stringify(extreme(1000.02, 1)));
const colsSmall = {wave: mtCols("m-wave"), spec: mtCols("m-spec"), width: elements["m-wave"].style.width};
deliver(JSON.stringify(extreme(123456789.123, 1e6)));
const colsLarge = {wave: mtCols("m-wave"), spec: mtCols("m-spec"), width: elements["m-wave"].style.width};
check(`both tables share their columns: label ${colsSmall.wave[0]} ch, channels ${colsSmall.wave.slice(1).join(" and ")} ch, ` +
      `table ${colsSmall.width} (1 = yes)`,
      colsSmall.wave.length === 3 && colsSmall.wave.join() === colsSmall.spec.join() &&
      elements["m-spec"].style.width === colsSmall.width ? 1 : 0, 1, 0);
check(`values a million times larger leave every column as it was (${colsLarge.wave.join(", ")} ch; 1 = yes)`,
      colsLarge.wave.join() === colsSmall.wave.join() && colsLarge.spec.join() === colsSmall.spec.join() &&
      colsLarge.width === colsSmall.width ? 1 : 0, 1, 0);
{
    const texts = ["m-wave", "m-spec"].flatMap(id => mtRows(id).flatMap(r => r.cells.map(c => c.t)));
    const longest = texts.reduce((a, t) => t.length > a.length ? t : a, "");
    check(`and every value keeps to 10 characters (longest "${longest}", ${longest.length})`,
          longest.length <= 10 ? 1 : 0, 1, 0);
    const freq = (mtRows("m-wave").find(r => r.label === "Frequency") || {cells: [{}]}).cells[0].t;
    check(`a frequency of 123456789.123 Hz, two decimals asked, reads "${freq}" (1 = 123456789, decimals dropped)`,
          freq === "123456789" ? 1 : 0, 1, 0);
    check(`its cell's tooltip holds the full value (1 = yes)`,
          /<td class="mt-label">Frequency<\/td><td class="num" title="123456789.1 Hz">/
              .test(elements["m-wave"].innerHTML) ? 1 : 0, 1, 0);
}
// The unit slot: as wide as the longest unit the settings give, here "dB re FS²/Hz" in full scale (12 characters), so
// a channel column of 10 + 1 + 12 = 23 characters.
check("in full scale the unit slot holds dB re FS²/Hz: channel columns of 23 characters", colsSmall.wave[1], 23, 0);
check("the units sit in their slots, the label without one (Level: dBFS, dBFS; 1 = yes)",
      (mtRows("m-spec").find(r => r.label === "Level") || {cells: []}).cells.map(c => c.u).join() === "dBFS,dBFS" ?
          1 : 0, 1, 0);
deliver(JSON.stringify(extreme(1000.02, 1)));

'''
assert s.count(ANCHOR) == 1
s = s.replace(ANCHOR, BLOCK + ANCHOR)
P.write_bytes(s.replace("\n", nl).encode("utf-8"))
print("patched", P)
