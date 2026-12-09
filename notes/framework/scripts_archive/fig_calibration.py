"""Flow diagrams of the calibration plan (framework_plan.md, the section on calibration in physical units).

  framework_cal_sets: the chosen design: the engine keeps full-scale units, compensates the response curves and
      reports Windows' volume settings and their changes; the gateway turns full-scale readings into volts, dBu, dBV
      and dB SPL with the factors and offsets of the calibration file; a Calibration page runs the procedures with the
      reference instruments or imports CSV.
  framework_cal_typed: the limited design: a factor typed into each page, with no procedure and no record of what it
      depends on.
  framework_cal_engine: the rejected design: the engine scales the samples to volts before its rings.
  framework_comp_stage: the compensation as a stage ahead of the filtered ring, the raw readers corrected at their
      own frequencies (proposed).
  framework_comp_results: the compensation applied to the engine's spectra and responses only (limited).
  framework_comp_gateway: the compensation applied by the gateway to what it shows (rejected).

Diagrams with flow_style.py (the layout check must pass); no numbers in the images.
Run:  python fig_calibration.py
"""
from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "hw": ("Sound card and instruments", COLORS["neutral"], "#FFFFFF", "-"),
    "native": ("Engine (C++)", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "ui": ("Gateway and pages", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "store": ("Files in the data folder", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
})
flow_style.LINES["data"] = ("Samples or readings",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Factors, curves and changes",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.12, cell_h=0.86, gap_x=0.34, gap_y=0.50, legend_rows=2, legend_ncol=3)


def chain(d, keys, **kw):
    for a, b in zip(keys[:-1], keys[1:]):
        d.link(a, b, **kw)


def sets():
    d = Diagram(cols=5, rows=2, verdict="Chosen: full-scale units and the response compensation in the engine, "
                                         "volts and dB SPL from the gateway", verdict_kind="good", **GRID)
    d.block("card", 0, 0, "Sound card", ["one state of its", "gains, knobs", "and modes"], role="hw")
    d.block("eng", 1, 0, "Engine", ["full-scale rings;", "compensates", "curves; watches", "volumes"], role="native")
    d.block("gw", 2, 0, "Gateway", ["volts, dBu, dBV", "and dB SPL from", "factors, offsets"], role="ui")
    d.block("pages", 3, 0, "Pages", ["readings in", "physical units"], role="ui")
    d.block("csv", 4, 0, "Exports", ["CSV with both", "units and the", "calibration"], role="store")
    chain(d, ["card", "eng", "gw", "pages", "csv"])
    d.block("ref", 0, 1, "References", ["voltmeter,", "acoustic calibrator,", "microphone file"], role="hw")
    d.block("calp", 1, 1, "Calibration page", ["procedures and", "CSV import"], role="ui")
    d.block("file", 2, 1, "Calibration file", ["factors, offsets", "and curves", "for one state"], role="store")
    d.link("ref", "calp", kind="control")
    d.link("calp", "file", kind="control")
    d.link("file", "gw", sa="t", sb="b", fa=0.7, fb=0.7, kind="control")
    f, e = d.blocks["file"], d.blocks["eng"]
    y_mid = f.y + f.h + d.gy / 2
    d.link("file", "eng", sa="t", sb="b", fa=0.25, fb=0.8, kind="control",
           via=[(f.x + 0.25 * f.w, y_mid), (e.x + 0.8 * e.w, y_mid)])
    return d


def typed():
    d = Diagram(cols=4, rows=1, verdict="Limited: a factor typed into each page, with no procedure and no record of "
                                         "what it depends on", verdict_kind="limited", **{**GRID, "top_extra": 0.06})
    d.block("card", 0, 0, "Sound card", ["gains, knobs", "and modes"], role="hw")
    d.block("eng", 1, 0, "Engine", ["rings and results", "in full scale"], role="native")
    d.block("gw", 2, 0, "Gateway", ["passes full-scale", "values on"], role="ui")
    d.block("pages", 3, 0, "Each page", ["its own typed", "factor, kept in", "the browser"], role="ui")
    chain(d, ["card", "eng", "gw", "pages"])
    return d


def engine():
    d = Diagram(cols=4, rows=1, verdict="Rejected: the rings in volts lose full scale, and a new calibration changes "
                                         "what was recorded", verdict_kind="bad", **{**GRID, "top_extra": 0.06})
    d.block("card", 0, 0, "Sound card", ["gains, knobs", "and modes"], role="hw")
    d.block("eng", 1, 0, "Engine scales", ["every sample", "to volts before", "the rings"], role="native")
    d.block("ring", 2, 0, "Rings in volts", ["clipping, filters", "and recordings", "in volts"], role="native")
    d.block("all", 3, 0, "Every reader", ["scope, meters,", "FRA, lock-in,", "recorder"], role="native")
    chain(d, ["card", "eng", "ring", "all"])
    return d


def comp_stage():
    d = Diagram(cols=5, rows=2, verdict="Proposed: a compensation stage ahead of the filtered ring; the raw readers "
                                         "corrected at their own frequencies", verdict_kind="good", **GRID)
    d.block("ingest", 0, 0, "Ingest", ["full-scale", "frames"], role="native")
    d.block("raw", 1, 0, "Raw ring", ["as the converter", "gave them"], role="native")
    d.block("comp", 2, 0, "Compensation", ["the curve's inverse,", "then the input", "filter"], role="native")
    d.block("fring", 3, 0, "Filtered ring", ["compensated", "frames"], role="native")
    d.block("live", 4, 0, "Scope, spectrum", ["spectrogram", "and meters"], role="native")
    chain(d, ["ingest", "raw", "comp", "fring", "live"])
    d.block("rawr", 2, 1, "FRA and lock-in", ["read the raw ring;", "results divided by", "the curve"], role="native")
    d.block("rec", 0, 1, "Recorder", ["raw frames,", "unchanged"], role="native")
    r = d.blocks["raw"]
    rr, rec = d.blocks["rawr"], d.blocks["rec"]
    y_mid = rr.y + rr.h + d.gy / 2
    d.link("raw", "rawr", sa="b", sb="t", fa=0.7, fb=0.3,
           via=[(r.x + 0.7 * r.w, y_mid), (rr.x + 0.3 * rr.w, y_mid)])
    d.link("raw", "rec", sa="b", sb="t", fa=0.3, fb=0.7,
           via=[(r.x + 0.3 * r.w, y_mid), (rec.x + 0.7 * rec.w, y_mid)])
    return d


def comp_results():
    d = Diagram(cols=4, rows=2, verdict="Limited: spectra and responses corrected, but the scope, the meters and the "
                                         "recordings are not", verdict_kind="limited", **GRID)
    d.block("ingest", 0, 0, "Ingest", ["full-scale", "frames"], role="native")
    d.block("ring", 1, 0, "Rings", ["uncompensated", "frames"], role="native")
    d.block("fft", 2, 0, "Spectra, FRA", ["corrected after", "the transform"], role="native")
    d.block("out", 3, 0, "Corrected", ["spectra and", "responses"], role="native")
    chain(d, ["ingest", "ring", "fft", "out"])
    d.block("time", 2, 1, "Scope and meters", ["uncorrected", "levels"], role="native")
    ring, tm = d.blocks["ring"], d.blocks["time"]
    d.link("ring", "time", sa="b", sb="l", fa=0.5, fb=0.5, via=[(ring.x + 0.5 * ring.w, tm.y + tm.h / 2)])
    return d


def comp_gateway():
    d = Diagram(cols=4, rows=2, verdict="Rejected: the gateway corrects what it shows, but the engine's meters and "
                                         "results stay uncorrected", verdict_kind="bad", **GRID)
    d.block("eng", 0, 0, "Engine", ["meters, spectra", "and responses", "uncorrected"], role="native")
    d.block("gw", 1, 0, "Gateway", ["divides what it", "shows by the", "curve"], role="ui")
    d.block("pages", 2, 0, "Pages", ["corrected where", "the gateway", "reaches"], role="ui")
    d.block("files", 1, 1, "Recordings", ["and engine results", "uncorrected"], role="store")
    chain(d, ["eng", "gw", "pages"])
    e, fl = d.blocks["eng"], d.blocks["files"]
    d.link("eng", "files", sa="b", sb="l", fa=0.5, fb=0.5, via=[(e.x + 0.5 * e.w, fl.y + fl.h / 2)])
    return d


if __name__ == "__main__":
    FIG.mkdir(exist_ok=True)
    total = 0
    for name, make in (("framework_cal_sets", sets), ("framework_cal_typed", typed), ("framework_cal_engine", engine),
                       ("framework_comp_stage", comp_stage), ("framework_comp_results", comp_results),
                       ("framework_comp_gateway", comp_gateway)):
        d = make()
        problems = d.check()
        total += len(problems)
        for p in problems:
            print("   ", p)
        d.save(FIG / name, strict=False)
        print(f"saved {name}.png problems: {len(problems)}")
    print(f"total diagram problems: {total}")
