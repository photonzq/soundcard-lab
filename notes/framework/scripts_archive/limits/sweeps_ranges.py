"""The Sweeps page's arbitrary caps removed (plan Section 57, the user's picks): any number of steps up to a memory
guard of 10^7, a settle of 0 s or more, any dwell above 0 that fits in the input ring the sweep reads (refused by name
when the run opens the ring), levels at or below full scale (no -140 dBFS floor), and the page's fields without their
arbitrary ranges. The harmonics stay 2 to 10 (fixed arrays). Run once from the repository's root; refuses if an
anchor is missing."""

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


patch("gateway/src/sweep_calc.h", [
    ("""constexpr int kSweepMaxSteps = 2000;
constexpr double kSweepSettleMin = 0.01, kSweepSettleMax = 10.0;  // s
constexpr double kSweepDwellMin = 0.02, kSweepDwellMax = 5.0;     // s
constexpr double kSweepLevelMin = -140.0, kSweepLevelMax = 0.0;   // dBFS""",
     """// Any number of steps, settle and dwell, and any level up to full scale (plan Section 57): the steps only below a
// memory guard, the dwell only inside the input ring the sweep reads (run_sweep refuses it by name), the times inside
// 10^9 s so that their frame counts stay in 64 bits.
constexpr int kSweepMaxSteps = 10000000;
constexpr double kSweepTimeMax = 1e9;     // s
constexpr double kSweepLevelMax = 0.0;   // dBFS, full scale"""),
])

patch("gateway/src/sweep_calc.cpp", [
    ("""    if (stop > kSweepLevelMax || start < kSweepLevelMin) {
        *err = "the levels must lie from " + sweep_fmt_g(kSweepLevelMin) + " to " + sweep_fmt_g(kSweepLevelMax) + " dBFS";
        return false;
    }""",
     """    if (stop > kSweepLevelMax) {
        *err = "the levels must lie at or below " + sweep_fmt_g(kSweepLevelMax) + " dBFS (full scale)";
        return false;
    }"""),
    ("""        *err = "at most " + std::to_string(kSweepMaxSteps) + " levels";""",
     """        *err = "at most " + std::to_string(kSweepMaxSteps) + " levels (a memory guard)";"""),
    ("""        *err = "at most " + std::to_string(kSweepMaxSteps) + " frequencies";""",
     """        *err = "at most " + std::to_string(kSweepMaxSteps) + " frequencies (a memory guard)";"""),
    ("""               std::to_string(total) + " steps; at most " + std::to_string(kSweepMaxSteps);""",
     """               std::to_string(total) + " steps; at most " + std::to_string(kSweepMaxSteps) + " (a memory guard)";"""),
])

patch("gateway/src/sweeper.cpp", [
    ("""    if (!(kSweepSettleMin <= plan->settle_s && plan->settle_s <= kSweepSettleMax)) {
        *err = "the settling time must be 10 ms to 10 s";
        return false;
    }
    if (!(kSweepDwellMin <= plan->dwell_s && plan->dwell_s <= kSweepDwellMax)) {
        *err = "the dwell must be 20 ms to 5 s";
        return false;
    }""",
     """    if (!(0.0 <= plan->settle_s && plan->settle_s <= kSweepTimeMax)) {
        *err = "the settling time must be 0 ms or more";
        return false;
    }
    if (!(0.0 < plan->dwell_s && plan->dwell_s <= kSweepTimeMax)) {  // the input ring bounds it (run_sweep)
        *err = "the dwell must be above 0 ms";
        return false;
    }"""),
    ("""    const bool want_filtered = plan.input == "filtered";

    if (rings_ok) {
        say("measuring", "Sweep started.", nullptr);""",
     """    // the dwell's one bound: it must fit in the input ring the sweep reads (plan Section 57)
    if (rings_ok && raw != nullptr &&
        static_cast<uint64_t>(dwell_n) + raw->v.hdr->largest_write_frames > raw->v.ring.capacity) {
        rings_ok = false;
        message = "The sweep failed: the dwell is longer than the input ring (" +
                  sweep_fmt_g(static_cast<double>(raw->v.ring.capacity) / fs) + " s).";
    }
    const bool want_filtered = plan.input == "filtered";

    if (rings_ok) {
        say("measuring", "Sweep started.", nullptr);"""),
])

patch("frontend/web/sweeps.html", [
    ('<input id="sw-lstart" type="number" min="-140" max="0" step="any"',
     '<input id="sw-lstart" type="number" max="0" step="any"'),
    ('<input id="sw-lstop" type="number" min="-140" max="0" step="any"',
     '<input id="sw-lstop" type="number" max="0" step="any"'),
    ('<input id="sw-lstep" type="number" min="0.1" max="60" step="any"',
     '<input id="sw-lstep" type="number" min="0" step="any"'),
    ('<input id="sw-fppd" type="number" min="1" max="100" step="1"',
     '<input id="sw-fppd" type="number" min="1" step="1"'),
    ('<input id="sw-settle" type="number" min="10" max="10000" step="any"',
     '<input id="sw-settle" type="number" min="0" step="any"'),
    ('<input id="sw-dwell" type="number" min="20" max="5000" step="any"',
     '<input id="sw-dwell" type="number" min="0" step="any"'),
    ('<input id="sw-target" type="number" min="0.0001" max="100" step="any"',
     '<input id="sw-target" type="number" min="0" step="any"'),
    ('<input id="sw-stop-thdn" type="number" min="-200" max="40" step="any"',
     '<input id="sw-stop-thdn" type="number" step="any"'),
    ('<input id="sw-stop-comp" type="number" min="0.01" max="60" step="any"',
     '<input id="sw-stop-comp" type="number" min="0" step="any"'),
])

patch("frontend/web/sweeps.js", [
    ("""const MAX_STEPS = 2000;""",
     """const MAX_STEPS = 10000000;  // the gateway's memory guard (kSweepMaxSteps; plan Section 57)"""),
])
