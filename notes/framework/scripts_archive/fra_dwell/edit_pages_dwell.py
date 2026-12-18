"""The pages' part of the dwell per step (framework_plan.md, Section 90), and their checks:
- fra.js: the result line's "240 ms/point", or the range "240–16000 ms/point" where the steps' dwells differ
  (dwell_ms the shortest, dwell_max_ms the longest; a result without dwell_max_ms gives one value);
- sweeps.js: the steps line's time by Eq. 339, each step the longer of Dwell and 16 periods of its lowest tone (Eq. 338);
- fra_page_check.js and sweeps_page_check.js: both; the FRA range is checked through dwellText itself, since a
  further run delivered in the check entered the history that later checks rely on (FRA-9 failed).
Usage: python edit_pages_dwell.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        assert n == 1, f"{rel}: {n} matches for: {old[:90]!r}"
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel} edited;", "CRLF" if crlf else "LF")


edit("frontend/web/fra.js", [
    ("""            (data.at_peak ? "peak phase reference" : reference) : data.dwell_ms.toFixed(0) + " ms/point";""",
     """            (data.at_peak ? "peak phase reference" : reference) : dwellText(data);"""),
    ("""function durationText(s) {""",
     """// The dwell on the result line: one value where every step dwelt the same, the range where the steps dwelt by their
// own frequencies, dwell_ms the shortest and dwell_max_ms the longest (framework_plan.md, Section 90). A result without
// dwell_max_ms (stored before) gives its one value.
function dwellText(data) {
    const lo = Math.round(data.dwell_ms), hi = Math.round(data.dwell_max_ms ?? data.dwell_ms);
    return hi > lo ? `${lo}–${hi} ms/point` : `${lo} ms/point`;
}

function durationText(s) {"""),
])

edit("frontend/web/sweeps.js", [
    ("""// The steps' count and the time they take: settle, dwell and about 40 ms of command per step (plan, Eq. 106).
function stepsLine() {
    const nl = levelCount(), nf = freqCount();
    const line = $("sw-steps");
    if (nl === null || nf === null) { put(line, "textContent", ""); put(line, "title", ""); return; }
    const n = nl * nf;
    const s = n * (num("sw-settle") + num("sw-dwell") + 40) / 1000;""",
     """// The lowest tone a step at frequency f plays: f, or of a twin tone's pair the lower, 60, 250 and 41 Hz for SMPTE, DIN
// and AES17 and f for CCIF, as the gateway's sweep_twin_tones (Section 26.3).
const TWIN_LOW_HZ = {smpte: 60, din: 250, aes17: 41};
const lowestTone = f => TWIN_LOW_HZ[$("sw-stimulus").value] ?? f;

// The steps' frequencies, as the gateway spaces them: one, or nf evenly on a logarithmic axis with both ends.
function stepFrequencies(nf) {
    const a = num("sw-fstart");
    if (nf === 1) return [a];
    const b = num("sw-fstop");
    return Array.from({length: nf}, (_, k) => a * Math.pow(b / a, k / (nf - 1)));
}

// The steps' count and the time they take (plan, Eq. 339): settle, each step's dwell, the longer of Dwell and 16
// periods of its lowest tone (Eq. 338), and about 40 ms of command per step; every level plays every frequency.
function stepsLine() {
    const nl = levelCount(), nf = freqCount();
    const line = $("sw-steps");
    if (nl === null || nf === null) { put(line, "textContent", ""); put(line, "title", ""); return; }
    const n = nl * nf;
    const settle = num("sw-settle"), dwell = num("sw-dwell");
    const perLevel = stepFrequencies(nf).reduce((t, f) => t + settle + Math.max(dwell, 16000 / lowestTone(f)) + 40, 0);
    const s = nl * perLevel / 1000;"""),
])

edit("frontend/checks/fra_page_check.js", [
    ("""deliver(steppedRes);
check("FRA-17: a single-input result is relative to the stimulus, the word generator not used (1 = yes)",""",
     """deliver(steppedRes);
check(`dwell: one value where every step dwelt the same ("240 ms/point" in "${$("result-info").textContent}"; 1 = yes)`,
      $("result-info").textContent.includes(" 240 ms/point") ? 1 : 0, 1, 0);
// The range through the line's own function: a further run delivered here would enter the history that the checks
// below rely on (FRA-9 then failed).
const dwellLine = d => vm.runInContext(`dwellText(${JSON.stringify(d)})`, sandbox);
check(`dwell: the range where the steps' dwells differ (plan Section 90; ` +
      `"${dwellLine({dwell_ms: 240, dwell_max_ms: 1600})}"; 1 = yes)`,
      dwellLine({dwell_ms: 240, dwell_max_ms: 1600}) === "240–1600 ms/point" ? 1 : 0, 1, 0);
check("dwell: equal to the millisecond, one value (1 = yes)",
      dwellLine({dwell_ms: 240, dwell_max_ms: 240.2}) === "240 ms/point" ? 1 : 0, 1, 0);
check("dwell: a result stored before, without dwell_max_ms, one value (1 = yes)",
      dwellLine({dwell_ms: 500}) === "500 ms/point" ? 1 : 0, 1, 0);
check("FRA-17: a single-input result is relative to the stimulus, the word generator not used (1 = yes)","""),
])

edit("frontend/checks/sweeps_page_check.js", [
    ("""yes(`  the steps line ("${P.byId("sw-steps").textContent}")`,
    P.byId("sw-steps").textContent === "31 levels × 3 frequencies: 93 steps, about 78 s");""",
     """yes(`  the steps line ("${P.byId("sw-steps").textContent}")`,
    P.byId("sw-steps").textContent === "31 levels × 3 frequencies: 93 steps, about 78 s");
// each step dwells the longer of Dwell and 16 periods of its lowest tone (plan Section 90, Eqs. 338 and 339): from
// 10 Hz the first step takes 1.6 s, not 0.5 s, so 31 x (1.6 + 0.5 + 0.5 + 3 x 0.34) = 112.2 s
P.set("sw-fstart", "10");
P.set("sw-fstop", "1000");
yes(`  from 10 Hz the 10 Hz step dwells 16 periods, 1.6 s ("${P.byId("sw-steps").textContent}")`,
    P.byId("sw-steps").textContent === "31 levels × 3 frequencies: 93 steps, about 1.9 min");
P.set("sw-fstart", "100");
P.set("sw-fstop", "10000");"""),
])
