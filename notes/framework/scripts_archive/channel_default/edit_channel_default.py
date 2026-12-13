"""Channels 1 and 2 by default on a stream with more channels (framework_plan.md, Section 67; the user's choices: on
every platform; the plots, the tone and the sources, and the Measurements tables).

  frontend/web/app.js
    - channelTicks: until a box is ticked or unticked (none kept in the browser under `<name>-hidden`), a stream with
      more than DEFAULT_CHANNELS channels shows its first two in the Scope and the Spectrum; a choice kept in the
      browser, an empty one included (every channel shown), stays;
    - showMeasurements: the columns of the Measurements tables are the channels the scope or the spectrum shows, and
      the units and prefixes come from those columns only (mtMixed, mtUnitSlot take the list);
    - showPeaks: the largest-tones line lists the channels the spectrum shows;
    - a tick redraws the tables and the line at once (redrawReadout).
  gateway/src/state_defaults.inc and gateway/src/generator.cpp
    - the tone, the three extra tones and sources 1 to 6 start on outputs 1 and 2 (mask 3) instead of every output
      (mask 0); sources 7 and 8 keep outputs 1 and 2 alone. A record without `channels` takes the same default.

Each anchor must occur as often as counted; the files' line endings are kept. Argument: the repository root.

    python edit_channel_default.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()


def edit(rel, pairs):
    path = ROOT / rel
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    for old, new, count in pairs:
        n = t.count(old)
        if n != count:
            raise SystemExit(f"{rel}: anchor found {n} times, not {count}: {old[:80]!r}")
        t = t.replace(old, new)
    path.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


APP = [
    ("""// The channels a plot shows (README, Display): a tickbox per input channel beside the plot's name in the Display panel,
// in the trace's colour, in the element `<name>-chs`; a channel unticked is not drawn. Kept in the browser per page
// under `<name>-hidden` (the channels unticked, from 0), as the plots' layout is. `word` names the plot in the
// tickboxes' tooltips; `changed` runs after a tick.
function channelTicks(name, word, changed) {
    const hidden = new Set();
    let built = -1;
    // with one channel there is no tickbox, so a channel hidden while there were more is shown again
    const shows = ch => built <= 1 || !hidden.has(ch);
    function build(n) {
        if (n === built) return;
        if (built < 0) {  // the first time: the channels hidden before the reload
            for (const v of (recalled(name + "-hidden") || "").split(",")) if (v !== "" && v >= 0) hidden.add(+v);
        }
        built = n;
""", """// The channels a plot shows (README, Display): a tickbox per input channel beside the plot's name in the Display panel,
// in the trace's colour, in the element `<name>-chs`; a channel unticked is not drawn. Kept in the browser per page
// under `<name>-hidden` (the channels unticked, from 0), as the plots' layout is. Until a box is ticked or unticked
// (nothing kept in the browser), a stream with more than DEFAULT_CHANNELS channels shows its first DEFAULT_CHANNELS
// only (framework_plan.md, Section 67): an interface that lists loopback or other channels beside its two analog ones
// starts with those two. `word` names the plot in the tickboxes' tooltips; `changed` runs after a tick.
const DEFAULT_CHANNELS = 2;  // the user's choice (framework_plan.md, Section 67)
function channelTicks(name, word, changed) {
    const hidden = new Set();
    let built = -1;
    let chosen = false;  // a box ticked or unticked, on this page or before the reload (an empty list kept counts)
    // with one channel there is no tickbox, so a channel hidden while there were more is shown again
    const shows = ch => built <= 1 || !hidden.has(ch);
    function build(n) {
        if (n === built) return;
        if (built < 0) {  // the first time: the channels hidden before the reload
            const kept = recalled(name + "-hidden");
            chosen = kept !== null && kept !== undefined;
            for (const v of (kept || "").split(",")) if (v !== "" && v >= 0) hidden.add(+v);
        }
        if (!chosen) {  // the default, again for each channel count until a choice is made
            hidden.clear();
            for (let ch = DEFAULT_CHANNELS; ch < n; ch++) hidden.add(ch);
        }
        built = n;
""", 1),
    ("""            cb.addEventListener("change", () => {
                if (cb.checked) hidden.delete(ch); else hidden.add(ch);
                remember(name + "-hidden", [...hidden].sort((a, b) => a - b).join(","));
""", """            cb.addEventListener("change", () => {
                chosen = true;
                if (cb.checked) hidden.delete(ch); else hidden.add(ch);
                remember(name + "-hidden", [...hidden].sort((a, b) => a - b).join(","));
""", 1),
    ("""// The scope's: a channel unticked is not drawn, not counted in Auto's range and left out of the persistence picture.
// Its trigger and its measurements stay.
const scopeTicks = channelTicks("scope", "scope", () => {
    persistCache = null;  // the picture painted again without the channel
    requestDraw();
});""", """// The scope's: a channel unticked is not drawn, not counted in Auto's range and left out of the persistence picture.
// Its trigger stays; its column in the Measurements tables goes when the spectrum does not show it either.
const scopeTicks = channelTicks("scope", "scope", () => {
    persistCache = null;  // the picture painted again without the channel
    requestDraw();
    redrawReadout();
});""", 1),
    ("""// The spectrum's: a channel unticked is not drawn, in the octave bands too. The cross-spectrum row keeps its own box
// (Cross, in the Spectrum panel), and the cursor's readout and the measurements keep every channel, as the scope's do.
const specTicks = channelTicks("spec", "spectrum", () => requestDraw());""",
     """// The spectrum's: a channel unticked is not drawn, in the octave bands too, nor listed in the largest-tones line. The
// cross-spectrum row keeps its own box (Cross, in the Spectrum panel), and the cursor's readout keeps every channel.
// The Measurements tables show the channels the scope or the spectrum shows (Section 67).
const specTicks = channelTicks("spec", "spectrum", () => {
    requestDraw();
    redrawReadout();
});""", 1),
    ("""function mtMixed(n) {
    const sig = c => [linUnit(c), lvlUnit(c), densUnit(c)].join("|");
    for (let c = 1; c < n; c++) if (sig(c) !== sig(0)) return true;
    return false;
}""", """function mtMixed(cs) {  // cs: the channels in the tables
    const sig = c => [linUnit(c), lvlUnit(c), densUnit(c)].join("|");
    return cs.some(c => sig(c) !== sig(cs[0]));
}""", 1),
    ("""function mtUnitSlot(n) {
    let w = "bits".length;
    for (let c = 0; c < Math.max(1, n); c++) {""", """function mtUnitSlot(cs) {  // cs: the channels in the tables
    let w = "bits".length;
    for (const c of cs.length ? cs : [0]) {""", 1),
    ("""    const n = Math.max(ms.waveform.length, ms.spectrum.length);
    const mixed = mtMixed(n), slot = mixed ? mtUnitSlot(n) : 0, colCh = MT_NUM + 1 + (mixed ? slot + 1 : 0);
    const cols = `<colgroup><col style="width: ${MT_LABEL}ch">` +
        Array.from({length: n}, () => `<col style="width: ${colCh}ch">`).join("") + "</colgroup>";
    const head = cols + `<tr><th class="mt-label"></th>` + Array.from({length: n}, (_, c) =>""",
     """    const n = Math.max(ms.waveform.length, ms.spectrum.length);
    // the columns: the channels the scope or the spectrum shows (Section 67); the units and the prefixes follow them
    const cs = Array.from({length: n}, (_, c) => c).filter(c => scopeShows(c) || specShows(c));
    const shownCol = c => cs.includes(c);
    const mixed = mtMixed(cs), slot = mixed ? mtUnitSlot(cs) : 0, colCh = MT_NUM + 1 + (mixed ? slot + 1 : 0);
    const cols = `<colgroup><col style="width: ${MT_LABEL}ch">` +
        cs.map(() => `<col style="width: ${colCh}ch">`).join("") + "</colgroup>";
    const head = cols + `<tr><th class="mt-label"></th>` + cs.map(c =>""", 1),
    ("""        const cells = Array.from({length: n}, (_, c) => cellOf(list[c] || null, c));""",
     """        const cells = cs.map(c => cellOf(list[c] || null, c));""", 1),
    ("""        const vals = base.map((_, c) => list[c] && list[c][k] != null ? list[c][k] * linFactor(c) : null);""",
     """        const vals = base.map((_, c) => shownCol(c) && list[c] && list[c][k] != null ? list[c][k] * linFactor(c) : null);""", 1),
    ("""        const vals = Array.from({length: n}, (_, c) => list[c] && list[c][k] != null ? list[c][k] : null);""",
     """        const vals = Array.from({length: n}, (_, c) => shownCol(c) && list[c] && list[c][k] != null ? list[c][k] : null);""", 1),
    ("""    const tableWidth = `${MT_LABEL + n * colCh}ch`;""", """    const tableWidth = `${MT_LABEL + cs.length * colCh}ch`;""", 1),
    ("""    showIn($("m-wave"), w.length ? head +""", """    showIn($("m-wave"), w.length && cs.length ? head +""", 1),
    ("""        const vals = base.map((_, c) => sp[c] ? densValue(sp[c], c) : null);""",
     """        const vals = base.map((_, c) => shownCol(c) && sp[c] ? densValue(sp[c], c) : null);""", 1),
    ("""    showIn($("m-spec"), sp.length ? head +""", """    showIn($("m-spec"), sp.length && cs.length ? head +""", 1),
    ("""    showIn($("peaks"), ((m && m.peaks) || []).map(p =>""",
     """    showIn($("peaks"), ((m && m.peaks) || []).filter(p => specShows(p.channel)).map(p =>""", 1),
    ("""function showReadout(m) {""", """// The largest-tones line and the Measurements tables again from the last readout, after a channel was ticked or
// unticked beside Scope or Spectrum (Section 67).
function redrawReadout() {
    if (lastReadout) { showPeaks(lastReadout, !!staleSince); showMeasurements(lastReadout, !!staleSince); }
}

function showReadout(m) {""", 1),
]

STATE = [
    ('"burst_on":0.0,"burst_period":0.0,"channels":0,"demod":0,', '"burst_on":0.0,"burst_period":0.0,"channels":3,"demod":0,', 6),
    ('R"json("applied_dbfs":null,"channels":0,"dbfs":-20.0,"fft_bin":null,',
     'R"json("applied_dbfs":null,"channels":3,"dbfs":-20.0,"fft_bin":null,', 1),
    ('R"json("applied_dbfs":null,"channels":0,"dbfs":-20.0,"freq_hz":', 'R"json("applied_dbfs":null,"channels":3,"dbfs":-20.0,"freq_hz":', 3),
]

GEN = [
    ("""static void tone_from(yyjson_val* o, GenTone* t, double freq) {""",
     """// A tone's or a source's outputs when its record names none: outputs 1 and 2 (a mask; 0 would be every output), as in
// state_defaults.inc (framework_plan.md, Section 67: the user's choice of channels 1 and 2 by default).
static const int64_t kDefaultOutputs = 3;

static void tone_from(yyjson_val* o, GenTone* t, double freq) {""", 1),
    ("""    t->channels = dint(o, "channels", 0);""", """    t->channels = dint(o, "channels", kDefaultOutputs);""", 1),
    ("""    s->channels = dint(o, "channels", 0);""", """    s->channels = dint(o, "channels", kDefaultOutputs);""", 1),
]


def main():
    edit("frontend/web/app.js", APP)
    edit("gateway/src/state_defaults.inc", STATE)
    edit("gateway/src/generator.cpp", GEN)


if __name__ == "__main__":
    main()
