"""Checks of plan Section 93.9's build: the Meters page's Note reading and the samples, s and RPM units in the page's
check (frontend/checks/meters_page_check.js: the lists, the Note panel's note, octave and side lines, its units, the
gate, the reference, the rounding at 50 cents, MIDI numbers past 127 and a negative octave, the source, refused
settings, the trend's note-name ticks, the trace sent to the gateway's log, the CSV's units; the frequency units with
their prefix and machine), in the gateway's log check (gateway/checks/meters_log_check.cpp: the same values from a
readout, and the CSV's unit column), and the readout's new `rate` in the main check's reference
(gateway/checks/data/main_gateway.json, deliberately updated). Each edit replaces text that must occur exactly once;
nothing is written unless every edit applies. Run from the repository's root.
"""
from pathlib import Path

PAGE_ANCHOR = """console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
"""
PAGE_BLOCK = """// ---- the Note reading and the samples, s and RPM units (framework_plan.md, Section 93.9) ----------------------------
console.log("the Note reading and the samples, s and RPM units");
{
    const N = openPage({});
    N.socket.onopen();
    // channel 1's spectrum gives f1 Hz at `level` dBFS and its crossings xf Hz; channel 2's fundamental is at -70 dBFS
    const ro = (f1, level, xf, extra) => Object.assign({type: "readout", peaks: [], rate: 48000, measurements: {
        spectrum: [{f1_hz: f1, level_dbfs: level, thd_pct: 0.01, thdn_pct: 0.02, snr_db: 90},
                   {f1_hz: 440, level_dbfs: -70, thd_pct: 0.01, thdn_pct: 0.02, snr_db: 90}],
        waveform: [{freq_hz: xf}, {freq_hz: 440}]}}, extra || {});
    const optionsOf = el => el.options.map(o => o.value).join(",");
    const noteText = p => p.querySelector(".note-name").textContent + "|" + p.querySelector(".note-oct").textContent;
    const sides = p => p.querySelectorAll(".note-side .fw").map(e => e.textContent).join("|");
    const noteValue = () => N.ev("valueFs(panels.find(p => p.reading === 'note'))");
    check("Note in the lists of readings and of trend traces (1 = yes)",
          optionsOf(N.byId("mt-add-reading")).split(",").includes("note") &&
          optionsOf(N.byId("mt-tr-reading")).split(",").includes("note") ? 1 : 0, 1, 0);
    check("  no Note panel among the default panels (panels)",
          N.panels().filter(p => titleOf(p).includes("Note")).length, 0, 0);
    N.byId("mt-add-ch").value = "0";
    N.byId("mt-add-reading").value = "note";
    N.byId("mt-add").fire("click");
    const np = panelTitled(N, "Ch 1 · Note");
    check("a Note panel added, titled Ch 1 · Note (1 = yes)", np ? 1 : 0, 1, 0);
    check("  its settings: Source Peak frequency, A4 (Hz) 440, Gate (dBFS) -60, no Machine (1 = yes)",
          !np.querySelector('[data-f="source"]').hidden && np.querySelector('[data-f="source"]').value === "peak" &&
          np.querySelector('[data-f="ref"]').value === "440" && np.querySelector('[data-f="gate"]').value === "-60" &&
          np.querySelector('[data-f="kind"]').hidden && np.querySelector('[data-f="weighting"]').hidden ? 1 : 0, 1, 0);
    check("  its units: Note and Cents (1 = yes)", np.querySelector('[data-f="unit"]').options
          .map(o => `${o.value}:${o.textContent}`).join(",") === "note:Note,cents:Cents" ? 1 : 0, 1, 0);
    check("  a dash before any readout (1 = yes)", noteText(np) === "-|" && sides(np) === "-|-|-" ? 1 : 0, 1, 0);
    // 463 Hz: n = 12 log2(463 / 440) = 0.8821, N = 1, c = -11.79 cents, m = 70, A♯4; the note's own frequency
    // 440 x 2^(1/12) = 466.16 Hz, so 463 - 466.16 = -3.16 Hz
    N.deliver(ro(463.0, -20, 82.40689));
    check("463 Hz against A4 = 440 Hz names A♯ and octave 4 (1 = yes)", noteText(np) === "A♯|4" ? 1 : 0, 1, 0);
    check("  its side lines: 466.16 Hz, -11.8 cents with Digits 1, -3.16 Hz (1 = yes)",
          sides(np) === "466.16|-11.8|-3.16" ? 1 : 0, 1, 0);
    check("  the value kept with unit Note: the MIDI number", noteValue(), 70, 0);
    check("  the panel's markup: a Note class of its own and the octave as a subscript (1 = yes)",
          np.querySelector(".meter-value").className.includes("meter-note") &&
          np.querySelector(".note-oct").tagName === "SUB" ? 1 : 0, 1, 0);
    setting(np, "unit", "cents");
    check("unit Cents: the value kept is the offset, 100 (12 log2(463/440) - 1)", noteValue(),
          100 * (12 * Math.log2(463 / 440) - 1), 1e-9);
    check("  the panel looks the same (1 = yes)", noteText(np) === "A♯|4" && sides(np) === "466.16|-11.8|-3.16" ? 1 : 0,
          1, 0);
    setting(np, "unit", "note");
    // the gate, on the spectrum's fundamental level
    N.deliver(ro(463.0, -65, 82.40689));
    check("the fundamental at -65 dBFS, below the gate of -60: dashes (1 = yes)",
          noteText(np) === "-|" && sides(np) === "-|-|-" ? 1 : 0, 1, 0);
    check("  the reason in the title (1 = yes)",
          /-65\\.0 dBFS, is below the gate, -60 dBFS/.test(np.querySelector(".meter-value .num").title) ? 1 : 0, 1, 0);
    check("  nothing kept (1 = none)", noteValue() === null ? 1 : 0, 1, 0);
    setting(np, "gate", "-80");
    check("a gate of -80 dBFS lets it through: A♯4 (1 = yes)", noteText(np) === "A♯|4" ? 1 : 0, 1, 0);
    setting(np, "gate", "abc");
    check("  a gate that is no number is refused: -80 kept and shown (1 = yes)",
          N.ev("panels.find(p => p.reading === 'note').gate") === -80 &&
          np.querySelector('[data-f="gate"]').value === "-80" ? 1 : 0, 1, 0);
    // the reference, any positive value
    setting(np, "ref", "442");
    N.deliver(ro(442.0, -20, 82.40689));
    check("A4 = 442 Hz: 442 Hz names A4 at 0 cents and 0 Hz (1 = yes)",
          noteText(np) === "A|4" && sides(np) === "442.00|0.0|0.00" ? 1 : 0, 1, 0);
    setting(np, "ref", "0");
    check("  an A4 of 0 Hz is refused: 442 kept", N.ev("panels.find(p => p.reading === 'note').ref"), 442, 0);
    setting(np, "ref", "440");
    // the nearest semitone, N = floor(n + 1/2)
    N.deliver(ro(440 * 2 ** (0.4999 / 12), -20, 82.40689));
    check("49.99 cents above A4 names A4, +50.0 with Digits 1 (1 = yes)",
          noteText(np) === "A|4" && sides(np).split("|")[1] === "50.0" ? 1 : 0, 1, 0);
    N.deliver(ro(440 * 2 ** (0.5001 / 12), -20, 82.40689));
    check("50.01 cents above A4 names A♯4, -50.0 (1 = yes)",
          noteText(np) === "A♯|4" && sides(np).split("|")[1] === "-50.0" ? 1 : 0, 1, 0);
    // past 127, and below 0: 20 Hz against A4 = 10 kHz, n = 12 log2(20/10000) = -107.59, N = -108, m = -39, A of
    // octave floor(-39/12) - 1 = -5
    N.deliver(ro(19912.13, -20, 82.40689));
    check("19 912.13 Hz names D♯10 (1 = yes)", noteText(np) === "D♯|10" ? 1 : 0, 1, 0);
    check("  its MIDI number past 127", noteValue(), 135, 0);
    setting(np, "ref", "10000");
    N.deliver(ro(20, -20, 82.40689));
    check("20 Hz against A4 = 10 kHz: A of octave -5, the minus sign typographic (1 = yes)",
          noteText(np) === "A|\\u22125" ? 1 : 0, 1, 0);
    check("  its MIDI number below 0", noteValue(), -39, 0);
    setting(np, "ref", "440");
    // the source: the crossings
    setting(np, "source", "crossings");
    N.deliver(ro(463.0, -20, 82.40689));
    check("Source Frequency (crossings): 82.40689 Hz names E2, the panel titled Ch 1 · Note (crossings) (1 = yes)",
          noteText(np) === "E|2" && titleOf(np) === "Ch 1 · Note (crossings)" ? 1 : 0, 1, 0);
    check("  its MIDI number", noteValue(), 40, 0);
    // the frequency units of a Peak frequency panel
    const fp = panelTitled(N, "Ch 1 · Peak frequency");
    check("the Peak frequency's units: Hz, samples, s, RPM (1 = yes)",
          optionsOf(fp.querySelector('[data-f="unit"]')) === "Hz,samples,s,RPM" ? 1 : 0, 1, 0);
    check("  no Machine while in Hz, nor a Note's settings (1 = yes)", fp.querySelector('[data-f="kind"]').hidden &&
          fp.querySelector('[data-f="ref"]').hidden ? 1 : 0, 1, 0);
    setting(fp, "unit", "samples");
    check("in samples: 48000 / 463 = 103.67", shown(fp), 103.67, 0);
    check("  its unit samples (1 = yes)", unitOf(fp) === "samples" ? 1 : 0, 1, 0);
    setting(fp, "unit", "s");
    check("in s: 1 / 463 = 2.16 ms", shown(fp), 2.16, 0);
    check("  its unit ms (1 = yes)", unitOf(fp) === "ms" ? 1 : 0, 1, 0);
    setting(fp, "unit", "RPM");
    check("in RPM, one event per revolution: 60 x 463 = 27780", shown(fp), 27780, 0);
    check("  Machine and Events 1 shown (1 = yes)", !fp.querySelector('[data-f="kind"]').hidden &&
          fp.querySelector("[data-count]").textContent === "Events" &&
          fp.querySelector('[data-f="count"]').value === "1" ? 1 : 0, 1, 0);
    setting(fp, "kind", "four");
    setting(fp, "count", "4");
    check("a four-stroke engine of 4 cylinders: 60 x 463 / 2 = 13890", shown(fp), 13890, 0);
    check("  the count named Cylinders (1 = yes)", fp.querySelector("[data-count]").textContent === "Cylinders" ? 1 : 0,
          1, 0);
    setting(fp, "count", "2.5");
    check("  a count of 2.5 is refused: 4 kept", N.ev("panels.find(p => p.reading === 'peak_freq').count"), 4, 0);
    // the trend: a Note trace and an RPM trace, from their panels
    for (const id of N.ev("trend.traces.map(t => t.id)"))
        N.byId("mt-tr-list").fire("click", {target: {dataset: {remove: String(id)}}});
    np.querySelector('[data-act="trend"]').fire("click");
    fp.querySelector('[data-act="trend"]').fire("click");
    const nt = N.ev("trend.traces.find(t => t.reading === 'note')"), rt = N.ev("trend.traces.find(t => t.unit === 'RPM')");
    check("Add to trend: a Note trace with the panel's source, A4 and gate (1 = yes)",
          nt && nt.source === "crossings" && nt.ref === 440 && nt.gate === -80 && nt.unit === "note" ? 1 : 0, 1, 0);
    check("  and an RPM trace with the panel's machine (1 = yes)", rt && rt.kind === "four" && rt.count === 4 ? 1 : 0, 1, 0);
    const logged = N.sent.filter(m => m.log_traces).at(-1).log_traces;
    const ln = logged.find(t => t.reading === "note"), lr = logged.find(t => t.unit === "RPM");
    check("  sent to the gateway's log: the Note's key, settings and CSV unit (1 = yes)",
          ln && ln.key === "note|0|note|crossings|440|-80" && ln.source === "crossings" && ln.ref === 440 &&
          ln.gate === -80 && ln.csv_unit === "MIDI (A4=440 Hz)" ? 1 : 0, 1, 0);
    check("  the RPM trace's key, machine and CSV unit (1 = yes)",
          lr && lr.key === "peak_freq|0|RPM|four|4" && lr.kind === "four" && lr.count === 4 &&
          lr.csv_unit === "RPM (four-stroke, 4 cylinders)" ? 1 : 0, 1, 0);
    for (let i = 0; i < 3; i++) {
        clock += 0.2;
        N.deliver(ro(463.0, -20, 82.40689));
    }
    const plot = N.byId("mt-tr-plot");
    plot.ctx.texts.length = 0;
    N.flush();
    check("the trend's Note axis names its ticks: E2 among them, no fractional MIDI number (1 = yes)",
          plot.ctx.texts.includes("E2") && !plot.ctx.texts.some(t => /^\\d+\\.\\d+$/.test(t) && +t > 30 && +t < 50) ? 1 : 0,
          1, 0);
    const rows = csvSplit(N.ev("trendCsv()")).rest;
    check("the page's CSV: a Note row of 40 in MIDI (A4=440 Hz) (1 = yes)",
          rows.some(r => r.endsWith(',40,MIDI (A4=440 Hz)')) ? 1 : 0, 1, 0);
    check("  an RPM row of 13890 with its machine, quoted for its comma (1 = yes)",
          rows.some(r => r.endsWith(',13890,"RPM (four-stroke, 4 cylinders)"')) ? 1 : 0, 1, 0);
    check("  the Note trace's title gives its source, A4 and gate (1 = yes)",
          rows.some(r => r.includes('"Channel 1: note of the frequency (crossings), A4 = 440 Hz, gate -80 dBFS"')) ? 1 : 0,
          1, 0);
    // a readout without the sample rate: no periodicity, and why
    setting(fp, "unit", "samples");
    N.deliver(ro(463.0, -20, 82.40689, {rate: null}));
    check("no rate in the readout: no periodicity, and the reason (1 = yes)", Number.isNaN(shown(fp)) &&
          fp.querySelector(".meter-value .num").title === "The gateway gives no sample rate for the periodicity" ? 1 : 0,
          1, 0);
    check("the information text describes the Note, its gate and the units (1 = yes)",
          N.byId("mt-help").textContent.includes("A Note panel names") &&
          N.byId("mt-help").textContent.includes("Gate (dBFS)") &&
          N.byId("mt-help").textContent.includes("Four-stroke engine") ? 1 : 0, 1, 0);
}

"""

LOG_ANCHOR = """    std::printf("off: nothing written\\n");
"""
LOG_BLOCK = """    std::printf("the Note and the samples, s and RPM units (framework_plan.md, Section 93.9)\\n");
    const std::string nr = "{\\"type\\":\\"readout\\",\\"rate\\":48000,\\"measurements\\":{\\"spectrum\\":[{\\"f1_hz\\":463.0,"
                           "\\"level_dbfs\\":-20.0},{\\"f1_hz\\":440.0,\\"level_dbfs\\":-70.0}],\\"waveform\\":[{\\"freq_hz\\":"
                           "82.40689},{\\"freq_hz\\":440.0}]}}";
    MlogTrace nt = trace("note", 0, "note");
    check("Note of 463 Hz against A4 = 440 Hz: the MIDI number 69 + 1", mlog_value(nt, "readout", nr, &fed), 70, 0);
    check("  fed by a readout (1 = yes)", fed ? 1 : 0, 1, 0);
    mlog_value(nt, "meters", mm, &fed);
    check("  not by a meters message (1 = fed)", fed ? 1 : 0, 0, 0);
    nt.unit = "cents";
    check("  in cents: 100 (12 log2(463/440) - 1)", mlog_value(nt, "readout", nr, &fed),
          100.0 * (12.0 * std::log2(463.0 / 440.0) - 1.0), 1e-9);
    nt.unit = "note";
    nt.source = "crossings";
    check("Source crossings: 82.40689 Hz is E2", mlog_value(nt, "readout", nr, &fed), 40, 0);
    nt.source = "peak";
    nt.ref = 442.0;
    check("A4 = 442 Hz: 463 Hz, n = 12 log2(463/442) = 0.80, is still 70", mlog_value(nt, "readout", nr, &fed), 70, 0);
    nt.ref = 440.0;
    MlogTrace n2 = trace("note", 1, "note");
    check("channel 2's fundamental at -70 dBFS, below the gate of -60: no value", mlog_value(n2, "readout", nr, &fed),
          NAN, 0);
    n2.gate = -80.0;
    check("  with a gate of -80 dBFS: A4", mlog_value(n2, "readout", nr, &fed), 69, 0);
    const auto at = [](double f) {
        char buf[300];
        std::snprintf(buf, sizeof(buf), "{\\"type\\":\\"readout\\",\\"rate\\":48000,\\"measurements\\":{\\"spectrum\\":"
                      "[{\\"f1_hz\\":%.17g,\\"level_dbfs\\":-20.0}],\\"waveform\\":[]}}", f);
        return std::string(buf);
    };
    check("49.99 cents above A4: A4", mlog_value(nt, "readout", at(440.0 * std::pow(2.0, 0.4999 / 12.0)), &fed), 69, 0);
    check("50.01 cents above A4: A sharp 4", mlog_value(nt, "readout", at(440.0 * std::pow(2.0, 0.5001 / 12.0)), &fed),
          70, 0);
    check("19 912.13 Hz: D sharp 10, past 127", mlog_value(nt, "readout", at(19912.13), &fed), 135, 0);
    nt.ref = 10000.0;
    check("20 Hz against A4 = 10 kHz: below 0", mlog_value(nt, "readout", at(20.0), &fed), -39, 0);
    nt.ref = 440.0;
    check("a spectrum without the fundamental's level: no value", mlog_value(nt, "readout",
          "{\\"type\\":\\"readout\\",\\"measurements\\":{\\"spectrum\\":[{\\"f1_hz\\":440.0}]}}", &fed), NAN, 0);
    check("Peak frequency in samples: 48000 / 463", mlog_value(trace("peak_freq", 0, "samples"), "readout", nr, &fed),
          48000.0 / 463.0, 1e-12);
    check("  a readout without the rate: no value", mlog_value(trace("peak_freq", 0, "samples"), "readout", ro, &fed),
          NAN, 0);
    check("in s: 1 / 463", mlog_value(trace("peak_freq", 0, "s"), "readout", nr, &fed), 1.0 / 463.0, 1e-15);
    MlogTrace rp = trace("peak_freq", 0, "RPM");
    check("in RPM, one event per revolution: 60 x 463", mlog_value(rp, "readout", nr, &fed), 27780.0, 1e-9);
    rp.kind = "two";
    rp.count = 3;
    check("  a two-stroke engine of 3 cylinders: 60 x 463 / 3", mlog_value(rp, "readout", nr, &fed), 9260.0, 1e-9);
    rp.kind = "four";
    rp.count = 4;
    check("  a four-stroke engine of 4 cylinders: 60 x 463 / 2", mlog_value(rp, "readout", nr, &fed), 13890.0, 1e-9);
    check("Frequency (crossings) in s: 1 / 82.40689", mlog_value(trace("freq", 0, "s"), "readout", nr, &fed),
          1.0 / 82.40689, 1e-15);
    {
        MetersLog nl;
        nl.enabled = true;
        mlog_set_recording(&nl, true);
        MlogTrace cn = trace("note", 0, "note");
        cn.key += "|peak|440|-60";
        cn.csv_unit = "MIDI (A4=440 Hz)";
        MlogTrace cr = trace("peak_freq", 0, "RPM");
        cr.kind = "four";
        cr.count = 4;
        cr.key += "|four|4";
        cr.csv_unit = "RPM (four-stroke, 4 cylinders)";
        mlog_set_page_traces(&nl, 1, {cn, cr});
        mlog_sample(&nl, (base / "note").string(), "readout", nr, 3000.0);
        const auto ends = [](const std::string& s, const std::string& e) {
            return s.size() >= e.size() && s.compare(s.size() - e.size(), e.size(), e) == 0;
        };
        const std::vector<std::string> nrows = csv_lines(&nl);
        check("the CSV's Note row ends with 70 and MIDI (A4=440 Hz) (1 = yes)",
              nrows.size() == 3 && ends(nrows[1], ",70,MIDI (A4=440 Hz)") ? 1 : 0, 1, 0);
        check("  its RPM row with the machine, quoted for its comma (1 = yes)",
              nrows.size() == 3 && ends(nrows[2], ",13890,\\"RPM (four-stroke, 4 cylinders)\\"") ? 1 : 0, 1, 0);
        std::map<std::string, MlogConversion> nconv;
        nconv[cr.key] = {"RPM (four-stroke, 4 cylinders)", 1.0, 0.0, false};
        const std::vector<std::string> prows = csv_lines(&nl, &nconv, "cal");
        check("under physical units the RPM row keeps its unit in both unit columns, quoted (1 = yes)",
              prows.size() == 3 && ends(prows[2], ",13890,\\"RPM (four-stroke, 4 cylinders)\\",13890,"
                                                  "\\"RPM (four-stroke, 4 cylinders)\\",\\"cal\\"") ? 1 : 0, 1, 0);
        check("  and the Note row its own (1 = yes)",
              prows.size() == 3 && ends(prows[1], ",70,MIDI (A4=440 Hz),70,MIDI (A4=440 Hz),\\"cal\\"") ? 1 : 0, 1, 0);
        mlog_clear(&nl);
    }

    std::printf("off: nothing written\\n");
"""

REF = Path("gateway/checks/data/main_gateway.json")
REF_OLD = '"data_seconds": 1.3653333333333333, "equivalent_segments": 15.0}'
REF_NEW = '"data_seconds": 1.3653333333333333, "equivalent_segments": 15.0, "rate": 48000.0}'


def replace_once(path, old, new):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"{path}: the anchor occurs {n} times, nothing written")
    text = text.replace(old, new)
    return path, (text.replace("\n", "\r\n") if crlf else text)


def main():
    out = [replace_once(Path("frontend/checks/meters_page_check.js"), PAGE_ANCHOR, PAGE_BLOCK + PAGE_ANCHOR),
           replace_once(Path("gateway/checks/meters_log_check.cpp"), LOG_ANCHOR, LOG_BLOCK),
           replace_once(REF, REF_OLD, REF_NEW)]
    for path, text in out:
        if "Section 93.9" in path.read_bytes().decode("utf-8"):
            raise SystemExit(f"{path}: already applied, nothing written")
    for path, text in out:
        path.write_bytes(text.encode("utf-8"))
        print("edited", path)


if __name__ == "__main__":
    main()
