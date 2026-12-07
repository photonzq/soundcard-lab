"""Figures for framework_plan.md: data path, control path, capture loop, shared-memory layout, the two recording
formats and the milestones, one diagram each.

Writes figures/framework_<name>.png (600 dpi) and .pdf with flow_style.py; the layout check must pass for every figure.
Run:  python fig_framework.py
"""

from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "hw": ("Audio interface", COLORS["neutral"], "#FFFFFF", "-"),
    "os": ("Windows driver", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "native": ("Engine (C++)", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "python": ("Python", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "ui": ("Interface (window or web page, open)", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "file": ("File on disk", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "dut": ("Device under test", COLORS["neutral"], "#FFFFFF", "--"),
})
flow_style.LINES["data"] = ("Samples, results or commands",) + flow_style.LINES["data"][1:]
flow_style.LINES["optional"] = ("Optional or later",) + flow_style.LINES["optional"][1:]
flow_style.LINES["control"] = ("Branch",) + flow_style.LINES["control"][1:]
flow_style.LINES["info"] = ("Settings or a measured offset",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.02, cell_h=0.86, gap_x=0.16, gap_y=0.42, legend_rows=2, legend_ncol=3)


def chain(d, keys, **kw):
    for a, b in zip(keys[:-1], keys[1:]):
        d.link(a, b, **kw)


def data_path():
    d = Diagram(cols=6, rows=2, verdict="Planned: the engine captures and records every sample; Python and the "
                                         "interface read shared memory", verdict_kind="good", **GRID)
    d.block("hw", 0, 0, "Audio interface", ["converters,", "USB firmware"], role="hw")
    d.block("drv", 1, 0, "Windows driver", ["maker's driver or", "USB Audio 2.0", "class driver"], role="os")
    d.block("cap", 2, 0, "Capture thread", ["exclusive mode;", "positions, gaps,", "block records"], role="native")
    d.block("ring", 3, 0, "Sample ring", ["shared memory;", "64-bit counts"], role="native")
    d.block("py", 4, 0, "Processing", ["first in Python:", "spectra, lock-in,", "response, MCA"], role="python")
    d.block("res", 5, 0, "Results", ["shared memory,", "latest wins"], role="python")
    chain(d, ["hw", "drv", "cap", "ring", "py", "res"])
    d.block("rec", 3, 1, "Recorder", ["samples and", "block log"], role="native")
    d.block("ui", 5, 1, "Interface", ["plots and", "controls"], role="ui")
    d.link("ring", "rec", sa="b", sb="t")
    d.link("res", "ui", sa="b", sb="t")
    return d


def control_path():
    d = Diagram(cols=4, rows=2, verdict="Planned: commands act between blocks; state returns through shared memory",
                verdict_kind="good",
                **{**GRID, "gap_x": 0.40})
    d.block("ui", 0, 0, "Interface", ["or a script"], role="ui")
    d.block("srv", 1, 0, "Control server", ["named pipe or", "TCP on localhost"], role="native")
    d.block("cmd", 2, 0, "Commands", ["a queue of", "fixed-size records"], role="native")
    d.block("thr", 3, 0, "Engine threads", ["apply a command", "between blocks"], role="native")
    chain(d, ["ui", "srv", "cmd", "thr"])
    d.block("st", 2, 1, "Shared state", ["state record and", "event ring in", "shared memory"], role="native")
    thr, st, ui = d.blocks["thr"], d.blocks["st"], d.blocks["ui"]
    d.link("thr", "st", sa="b", sb="r")
    d.link("st", "ui", sa="l", sb="b")
    return d


def capture_loop():
    d = Diagram(cols=5, rows=2, verdict="Planned: the thread follows the device position within a tolerance and "
                                         "never waits for a reader", verdict_kind="good",
                **{**GRID, "gap_x": 0.40, "top_extra": 0.30})
    d.block("wait", 0, 0, "Wait", ["poll every few", "milliseconds, or", "wait for the event"], role="native")
    d.block("get", 1, 0, "Get packet", ["frames, device", "position, time,", "flags"], role="os")
    d.block("cmp", 2, 0, "Compare", ["position with", "the write count"], role="native")
    d.block("wr", 3, 0, "Write", ["samples and a", "block record;", "publish count"], role="native")
    d.block("rel", 4, 0, "Release packet", ["return the", "buffer to the", "driver"], role="os")
    d.link("wait", "get")
    d.link("get", "cmp")
    d.link("cmp", "wr", label="in step")
    d.link("wr", "rel")
    d.block("err", 1, 1, "Error", ["device gone:", "stop, record,", "reopen"], role="native")
    d.block("gap", 2, 1, "Gap", ["write zeros and", "a gap record"], role="native")
    d.link("get", "err", sa="b", sb="t", kind="control")
    d.link("cmp", "gap", sa="b", sb="t", kind="control")
    d.link("gap", "wr", sa="r", sb="b", kind="control")
    rel, wait = d.blocks["rel"], d.blocks["wait"]
    y_top = rel.y + rel.h + 0.18
    d.link("rel", "wait", sa="t", sb="t", via=[(rel.x + rel.w / 2, y_top), (wait.x + wait.w / 2, y_top)])
    return d


def shm_layout():
    d = Diagram(cols=4, rows=3, verdict="Planned: a control mapping, a mapping per opened stream and one per "
                                         "results producer", verdict_kind="good",
                **{**GRID, "gap_y": 0.56, "top_extra": 0.16, "margin": 0.26})
    d.block("hdr", 0, 0, "Header", ["identity, version,", "heartbeat"], role="native")
    d.block("st", 1, 0, "State record", ["one writer:", "settings, counts,", "errors"], role="native")
    d.block("ev", 2, 0, "Event ring", ["many writers;", "each record has", "its own count"], role="native")
    d.group(["hdr", "st", "ev"], "Control mapping, for the engine's lifetime", pad=0.16)
    d.block("sh", 0, 1, "Stream header", ["format, capacity,", "largest write"], role="native")
    d.block("blk", 1, 1, "Block records", ["one per packet:", "index, position,", "time, flags"], role="native")
    d.block("smp", 2, 1, "Sample ring", ["frames,", "write count,", "recorder's count"], role="native")
    d.group(["sh", "blk", "smp"], "Stream mapping, one per opened stream", pad=0.16)
    d.block("rh", 0, 2, "Header", ["identity,", "slot directory"], role="python")
    d.block("s1", 1, 2, "Result slot", ["sequence count,", "index range,", "values"], role="python")
    d.block("s2", 2, 2, "Result slot", ["for example a", "spectrum or a", "histogram"], role="python")
    d.block("sn", 3, 2, "More slots", ["one per result", "stream"], role="python")
    d.group(["rh", "s1", "s2", "sn"], "Results mapping, one per process that computes results", pad=0.16)
    return d


def recording_raw():
    d = Diagram(cols=3, rows=3, verdict="Open: three plain files; NumPy reads them directly", verdict_kind="open",
                **{**GRID, "gap_x": 0.40, "gap_y": 0.20})
    d.block("ring", 0, 1, "Sample ring", ["read with the", "recorder's count"], role="native")
    d.block("rec", 1, 1, "Recorder thread", ["writes in large", "chunks"], role="native")
    d.block("smp", 2, 0, "Sample file", ["raw interleaved", "frames"], role="file")
    d.block("log", 2, 1, "Block log file", ["one record", "per packet"], role="file")
    d.block("side", 2, 2, "Sidecar file", ["device, rate,", "format, first", "index, times"], role="file")
    d.link("ring", "rec")
    d.link("rec", "smp", sa="r", sb="l", fa=0.75)
    d.link("rec", "log")
    d.link("rec", "side", sa="r", sb="l", fa=0.25)
    return d


def recording_rf64():
    d = Diagram(cols=3, rows=1, verdict="Open: one file for audio editors; sizes written at the end", verdict_kind="open",
                **{**GRID, "gap_x": 0.40})
    d.block("ring", 0, 0, "Sample ring", ["read with the", "recorder's count"], role="native")
    d.block("rec", 1, 0, "Recorder thread", ["writes in large", "chunks"], role="native")
    d.block("f", 2, 0, "RF64 file", ["64-bit sizes,", "samples, block", "log as a chunk"], role="file")
    chain(d, ["ring", "rec", "f"])
    return d


def reference_from_index():
    d = Diagram(cols=5, rows=2, verdict="Limited: exact only while the offset is known: one clock, no glitches, "
                                         "re-measured per session", verdict_kind="limited",
                **{**GRID, "gap_x": 0.30, "top_extra": 0.30})
    d.block("gen", 0, 0, "Generator", ["sine from the", "64-bit oscillator,", "output index"], role="native")
    d.block("dac", 1, 0, "Output", ["DAC of the", "interface"], role="hw")
    d.block("dut", 2, 0, "Device", ["under test"], role="dut")
    d.block("adc", 3, 0, "Input 1", ["ADC, the same", "clock as the DAC"], role="hw")
    d.block("li", 4, 0, "Lock-in", ["reference at", "the output index", "minus the offset"], role="native")
    chain(d, ["gen", "dac", "dut", "adc", "li"])
    d.block("lb", 3, 1, "Loopback probe", ["measures the", "offset per pair", "of sessions"], role="native")
    li, lb, gen = d.blocks["li"], d.blocks["lb"], d.blocks["gen"]
    d.link("lb", "li", sa="r", sb="b", kind="info")
    y_top = li.y + li.h + 0.18
    d.link("gen", "li", sa="t", sb="t", kind="info",
           via=[(gen.x + gen.w / 2, y_top), (li.x + li.w / 2, y_top)], label="settings", label_at=1)
    return d


def reference_recorded():
    d = Diagram(cols=5, rows=2, verdict="Planned for frequency responses: the reference is measured, so offset "
                                         "and glitches cancel", verdict_kind="good",
                **{**GRID, "gap_x": 0.30})
    d.block("gen", 0, 0, "Generator", ["any stimulus,", "output index"], role="native")
    d.block("dac", 1, 0, "Output", ["DAC of the", "interface"], role="hw")
    d.block("dut", 2, 0, "Device", ["under test"], role="dut")
    d.block("adc1", 3, 0, "Input 1", ["ADC: the", "response"], role="hw")
    d.block("li", 4, 0, "Lock-in", ["or response:", "input 1 against", "input 2"], role="native")
    chain(d, ["gen", "dac", "dut", "adc1", "li"])
    d.block("adc2", 3, 1, "Input 2", ["ADC: the", "stimulus, by", "cable"], role="hw")
    d.link("dac", "adc2", sa="b", sb="l")
    d.link("adc2", "li", sa="r", sb="b")
    return d


def output_path():
    d = Diagram(cols=5, rows=2, verdict="Planned: the output is a function of its index, written ahead and "
                                         "recorded", verdict_kind="good", **{**GRID, "gap_x": 0.30})
    d.block("cmd", 0, 0, "Commands", ["settings at a", "given output", "index"], role="native")
    d.block("gen", 1, 0, "Generator", ["frame from its", "output index"], role="native")
    d.block("rt", 2, 0, "Render thread", ["level limit,", "ramps; writes", "ahead"], role="native")
    d.block("buf", 3, 0, "Endpoint buffer", ["frames queued", "(padding)"], role="os")
    d.block("dac", 4, 0, "Output", ["DAC of the", "interface"], role="hw")
    chain(d, ["cmd", "gen", "rt", "buf", "dac"])
    d.block("ring", 2, 1, "Output ring", ["frames sent,", "block records"], role="native")
    d.block("cl", 3, 1, "Clients", ["reference,", "recording"], role="python")
    d.link("rt", "ring", sa="b", sb="t")
    d.link("ring", "cl")
    return d


def milestones():
    d = Diagram(cols=5, rows=3, verdict="Planned order: capture and recording first, processing in Python next, "
                                         "native processing last", verdict_kind="good", **GRID)
    d.block("build", 0, 0, "Build", ["toolchain and", "core checks"], role="native")
    d.block("list", 1, 0, "Device lister", ["endpoints,", "formats, periods"], role="native")
    d.block("cap", 2, 0, "Capture probe", ["FFT demo,", "gapless test,", "recorder"], role="native")
    d.block("loop", 3, 0, "Loopback probe", ["playback, offsets,", "channel delay"], role="native")
    d.block("asio", 4, 0, "ASIO host probe", ["same logging,", "GPLv3 build"], role="native")
    chain(d, ["build", "list", "cap", "loop"])
    d.link("loop", "asio", kind="optional")
    d.block("shm", 2, 1, "Shared memory", ["Python reader", "of the ring"], role="python")
    d.block("pyd", 3, 1, "Measurements", ["spectra, lock-in,", "response in", "Python"], role="python")
    d.block("mca", 4, 1, "MCA", ["pulse shaping,", "histograms,", "in Python"], role="python")
    d.link("cap", "shm", sa="b", sb="t")
    chain(d, ["shm", "pyd", "mca"])
    d.block("ui", 2, 2, "Interface", ["window or web", "page"], role="ui")
    d.block("nat", 4, 2, "Native code", ["port the settled", "algorithms"], role="native")
    d.link("shm", "ui", sa="b", sb="t")
    d.link("mca", "nat", sa="b", sb="t")
    return d


FIGURES = {
    "framework_data_path": data_path,
    "framework_control_path": control_path,
    "framework_capture_loop": capture_loop,
    "framework_shm_layout": shm_layout,
    "framework_recording_raw": recording_raw,
    "framework_recording_rf64": recording_rf64,
    "framework_milestones": milestones,
    "framework_reference_from_index": reference_from_index,
    "framework_reference_recorded": reference_recorded,
    "framework_output_path": output_path,
}

if __name__ == "__main__":
    total = 0
    for name, build in FIGURES.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", (FIG / name).with_suffix(".png").name, "problems:", len(problems))
    print("total problems:", total)
