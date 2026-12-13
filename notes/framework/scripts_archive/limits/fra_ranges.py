"""The FRA's and the Impedance page's arbitrary ranges removed (plan Section 57, the user's picks): settle and dwell keep
only what the generator and the rings need, the start frequency only that it is above 0 Hz (Nyquist stays), the
stimulus only that it is finite (the level limit stays), the sweep, decay tail and trigger timeout only that they are
above 0 s (the rings and the impulse result stay as bounds), the sequence order 4 to 20 (the noise table's 16 samples,
the MLS taps table) with the period inside the impulse result, and the swept record only the input ring (no 2^20-frame
cap). Run once from the repository's root; refuses if an anchor is missing."""

import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")


def patch(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        if s.count(a) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(a)} times: {a[:70]!r}")
        s = s.replace(a, b)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("patched", rel)


patch("engine/src/fra_run.cpp", [
    # the swept record: the input ring is the bound
    ("""constexpr uint64_t kMaxSweepRecord = 1u << 20;
""", ""),
    ("""    // kMaxSweepRecord or the ring, an interrupted or clipped stretch, gives no noise estimate rather than a failure.""",
     """    // the ring, an interrupted or clipped stretch, gives no noise estimate rather than a failure."""),
    ("""    if (plan.record + extra <= kMaxSweepRecord &&
        extra <= input.ring.capacity - input.hdr->largest_write_frames &&""",
     """    if (extra <= input.ring.capacity - input.hdr->largest_write_frames &&"""),
    # the stepped sine: settle at least the ramp, dwell above 0 and inside the ring
    ("""    if (!(cfg.settle_s >= 0.01 && cfg.settle_s <= 2.0)) return fit("Settle: 10 to 2000 ms.");
    if (!(cfg.dwell_s >= 0.05 && cfg.dwell_s <= 2.0)) return fit("Minimum dwell: 50 to 2000 ms.");""",
     """    // settle at least the 5 ms ramp it holds; the dwell above 0 and inside the input ring (checked below); no other
    // bound (plan Section 57), the 10^9 s only keeping the frame counts inside 64 bits
    if (!(cfg.settle_s >= 0.005 && cfg.settle_s <= 1e9)) return fit("Settle: at least 5 ms.");
    if (!(cfg.dwell_s > 0.0 && cfg.dwell_s <= 1e9)) return fit("Minimum dwell: above 0 ms.");"""),
    # the sweeps and the periodic excitations
    ("""    if (!periodic && !(cfg.tail_s >= 0.05 && cfg.tail_s <= 5.0)) return fit("Decay tail: 0.05 to 5 s.");
    if (cfg.high_hz - cfg.low_hz < 10.0) return fit("Stop must be 10 Hz above start.");""",
     """    // the tail above 0 s, bounded by the impulse result and the ring below (plan Section 57)
    if (!periodic && !(cfg.tail_s > 0.0 && cfg.tail_s <= 1e9)) return fit("Decay tail: above 0 s.");
    if (!(cfg.high_hz > cfg.low_hz)) return fit("Stop must be above start.");"""),
    ("""    if (periodic && (cfg.order < 10 || cfg.order > 17)) return fit("Sequence order: 10 to 17.");""",
     """    // 4 to 20: the periodic noise's table needs 16 samples, the MLS taps reach order 20; the period must fit the
    // impulse result, which holds one period (checked below)
    if (periodic && (cfg.order < 4 || cfg.order > 20)) return fit("Sequence order: 4 to 20.");"""),
    ("""    if (!periodic && !(cfg.sweep_s >= 0.25 && cfg.sweep_s <= 8.0)) return fit("Sweep: 0.25 to 8 s.");""",
     """    if (!periodic && !(cfg.sweep_s > 0.0 && cfg.sweep_s <= 1e9)) return fit("Sweep: above 0 s.");"""),
    ("""        if (period > in_room || period > out_room || record > in_room) return fit("Period too long for buffers.");""",
     """        if (period > in_room || period > out_room || record > in_room) return fit("Period too long for buffers.");
        if (period > kImpulseMaxFrames) return fit("Period too long for results.");"""),
    ("""        if (record > kMaxSweepRecord) return fit("Sweep too long at this rate.");
        if (before + search + tail > kImpulseMaxFrames) return fit("Tail too long at this rate.");""",
     """        if (before + search + tail > kImpulseMaxFrames) return fit("Tail too long at this rate.");"""),
    # the start of every method: above 0 Hz, a finite stimulus
    ("""    if (!(cfg.low_hz >= 10)) return fit("Start: 10 Hz or more.");
    if (!(cfg.high_hz > cfg.low_hz)) return fit("Stop must be above start.");
    if (!(cfg.high_hz < 0.5 * fs)) return fit("Stop must be below Nyquist.");
    if (!(cfg.level_dbfs >= -75.0)) return fit("Stimulus: -75 dBFS or more.");""",
     """    if (!(cfg.low_hz > 0)) return fit("Start: above 0 Hz.");
    if (!(cfg.high_hz > cfg.low_hz)) return fit("Stop must be above start.");
    if (!(cfg.high_hz < 0.5 * fs)) return fit("Stop must be below Nyquist.");
    if (!std::isfinite(cfg.level_dbfs)) return fit("Stimulus level must be finite.");"""),
    # the external trigger
    ("""    if (!(cfg.sweep_s >= 0.25 && cfg.sweep_s <= 60)) return fit("Trigger timeout: 0.25 to 60 s.");
    if (!(cfg.tail_s >= 0.05 && cfg.tail_s <= 5)) return fit("Decay tail: 0.05 to 5 s.");""",
     """    if (!(cfg.sweep_s > 0 && cfg.sweep_s <= 1e9)) return fit("Trigger timeout: above 0 s.");
    if (!(cfg.tail_s > 0 && cfg.tail_s <= 1e9)) return fit("Decay tail: above 0 s.");"""),
    ("""    if (!(cfg.low_hz >= 10)) return fit("Start: 10 Hz or more.");
    if (!(cfg.high_hz - cfg.low_hz >= 10)) return fit("Stop must be 10 Hz above start.");""",
     """    if (!(cfg.low_hz > 0)) return fit("Start: above 0 Hz.");
    if (!(cfg.high_hz > cfg.low_hz)) return fit("Stop must be above start.");"""),
])

patch("gateway/src/impedance.cpp", [
    ("""    Clamp clamps[] = {{"dbfs", &c.dbfs, -75.0, 0.0},          {"low_hz", &c.low_hz, 1.0, 1e6},
                      {"high_hz", &c.high_hz, 1.0, 1e6},      {"settle_ms", &c.settle_ms, 10.0, 2000.0},
                      {"dwell_ms", &c.dwell_ms, 50.0, 2000.0}, {"spot_hz", &c.spot_hz, 1.0, 1e6},
                      {"spot_tau", &c.spot_tau, 1e-3, 100.0}};""",
     """    // only the genuine bounds (plan Section 57): full scale, the 5 ms ramp a step's settle holds; the engine refuses a
    // frequency at or below 0 Hz or at Nyquist, a dwell at 0 and one too long for the rings
    constexpr double kInf = std::numeric_limits<double>::infinity();
    Clamp clamps[] = {{"dbfs", &c.dbfs, -kInf, 0.0},        {"low_hz", &c.low_hz, 0.0, kInf},
                      {"high_hz", &c.high_hz, 0.0, kInf},   {"settle_ms", &c.settle_ms, 5.0, kInf},
                      {"dwell_ms", &c.dwell_ms, 0.0, kInf}, {"spot_hz", &c.spot_hz, 0.0, kInf},
                      {"spot_tau", &c.spot_tau, 1e-3, 100.0}};"""),
])

patch("frontend/web/fra.html", [
    ('<input id="fra-low" type="number" min="10" step="any" value="100" required>',
     '<input id="fra-low" type="number" min="0" step="any" value="100" required>'),
    ('<input id="fra-high" type="number" min="10" step="any" value="10000" required>',
     '<input id="fra-high" type="number" min="0" step="any" value="10000" required>'),
    ('<input id="fra-level" type="number" min="-75" max="0" step="0.5" value="-24" data-fra-generated required>',
     '<input id="fra-level" type="number" max="0" step="0.5" value="-24" data-fra-generated required>'),
    ('<input id="fra-settle" type="number" min="10" max="2000" value="70" data-fra-step required>',
     '<input id="fra-settle" type="number" min="5" step="any" value="70" data-fra-step required>'),
    ('<input id="fra-dwell" type="number" min="50" max="2000" value="240" data-fra-step required>',
     '<input id="fra-dwell" type="number" min="0" step="any" value="240" data-fra-step required>'),
    ('<input id="fra-sweep" type="number" min="0.25" max="8" step="any" value="2"',
     '<input id="fra-sweep" type="number" min="0" step="any" value="2"'),
    ('<input id="fra-order" type="number" min="10" max="17" value="15"',
     '<input id="fra-order" type="number" min="4" max="20" value="15"'),
    ('<input id="fra-timeout" type="number" min="0.25" max="60" step="any" value="10"',
     '<input id="fra-timeout" type="number" min="0" step="any" value="10"'),
    ('<input id="fra-tail" type="number" min="0.05" max="5" step="any" value="1"',
     '<input id="fra-tail" type="number" min="0" step="any" value="1"'),
])

patch("frontend/web/impedance.html", [
    ('<input id="imp-level" type="number" min="-75" max="0" step="0.5" value="-20">',
     '<input id="imp-level" type="number" max="0" step="0.5" value="-20">'),
    ('<input id="imp-low" type="number" min="1" step="any" value="20">',
     '<input id="imp-low" type="number" min="0" step="any" value="20">'),
    ('<input id="imp-high" type="number" min="1" step="any" value="20000">',
     '<input id="imp-high" type="number" min="0" step="any" value="20000">'),
    ('<input id="imp-settle" type="number" min="10" max="2000" value="70">',
     '<input id="imp-settle" type="number" min="5" step="any" value="70">'),
    ('<input id="imp-dwell" type="number" min="50" max="2000" value="240">',
     '<input id="imp-dwell" type="number" min="0" step="any" value="240">'),
    ('<input id="imp-spot-f" type="number" min="1" step="any" value="1000">',
     '<input id="imp-spot-f" type="number" min="0" step="any" value="1000">'),
])

patch("engine/src/fra_run.cpp", [
    ("""    const uint64_t dwell = frames(std::max(cfg.dwell_s, 16.0 / min_frequency));""",
     """    // at least 16 periods of the lowest frequency; one longer than any ring becomes UINT64_MAX before it becomes a
    // frame count, which the ring's check below refuses
    const double dwell_s = std::max(cfg.dwell_s, 16.0 / min_frequency);
    const uint64_t dwell = dwell_s * fs < static_cast<double>(input.ring.capacity) ? frames(dwell_s) : UINT64_MAX;"""),
])
