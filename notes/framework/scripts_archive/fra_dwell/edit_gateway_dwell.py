"""The gateway's part of the dwell per step (framework_plan.md, Section 90):
- fra.cpp: fra_result gives dwell_ms (the shortest step's dwell) and dwell_max_ms (the longest);
- sweeper.cpp: each step dwells the longer of the Dwell and 16 periods of its lowest tone (Eq. 338); the refusal of a
  dwell of fewer than 4 periods goes, since no step can have fewer than 16; the input ring must hold the longest.
Usage: python edit_gateway_dwell.py <repository root>"""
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


edit("gateway/src/fra.cpp", [
    ("""            jset_num(d, o, "dwell_ms", 1000.0 * info.dwell_s);""",
     """            // the shortest and the longest step's dwell: each step dwells by its own frequency (plan Section 90)
            jset_num(d, o, "dwell_ms", 1000.0 * info.dwell_s);
            jset_num(d, o, "dwell_max_ms", 1000.0 * std::max(info.dwell_max_s, info.dwell_s));"""),
])

edit("gateway/src/sweeper.cpp", [
    ("""        bool ok_band = true;
        double min_t = tones[0];
        for (int ti = 0; ti < nt; ++ti) {
            if (!(plan->f_lo < tones[ti] && tones[ti] < top)) ok_band = false;
            if (tones[ti] < min_t) min_t = tones[ti];
        }""",
     """        bool ok_band = true;
        for (int ti = 0; ti < nt; ++ti)
            if (!(plan->f_lo < tones[ti] && tones[ti] < top)) ok_band = false;"""),
    ("""            *err = what + " must lie from " + sweep_fmt_g(plan->f_lo) + " to " + sweep_fmt_g(top) + " Hz";
            return false;
        }
        if (plan->dwell_s * min_t < 4.0) {
            *err = "the dwell must hold at least 4 periods of " + sweep_fmt_g(min_t) + " Hz";
            return false;
        }
    }""",
     """            *err = what + " must lie from " + sweep_fmt_g(plan->f_lo) + " to " + sweep_fmt_g(top) + " Hz";
            return false;
        }
        // no floor on the dwell's periods: each step dwells at least 16 periods of its lowest tone (step_dwell_frames)
    }"""),
    ("""// ---- runner task ---------------------------------------------------------------------------------------------------

void run_sweep(SweepPlan plan) {
    const double fs = plan.sample_rate;
    const int64_t settle_n = static_cast<int64_t>(round_half_even(plan.settle_s * fs));
    const int64_t dwell_n = static_cast<int64_t>(round_half_even(plan.dwell_s * fs));""",
     """// ---- runner task ---------------------------------------------------------------------------------------------------

// The lowest tone a step at frequency f plays: f itself, or the lower of a twin tone's pair (sweep_twin_tones: 60, 250
// and 41 Hz for SMPTE, DIN and AES17, f for CCIF).
static double lowest_tone(const SweepPlan& plan, double f) {
    if (plan.stimulus == STIM_TONE) return f;
    double tones[2], amp[2];
    sweep_twin_tones(plan.stimulus, f, 0.0, plan.sample_rate, tones, amp);
    return std::min(tones[0], tones[1]);
}

// A step's dwell in frames (framework_plan.md, Section 90, Eq. 338): the longer of the Dwell and 16 periods of the
// step's lowest tone.
static int64_t step_dwell_frames(const SweepPlan& plan, double f) {
    const double seconds = std::max(plan.dwell_s, 16.0 / lowest_tone(plan, f));
    return static_cast<int64_t>(round_half_even(seconds * plan.sample_rate));
}

void run_sweep(SweepPlan plan) {
    const double fs = plan.sample_rate;
    const int64_t settle_n = static_cast<int64_t>(round_half_even(plan.settle_s * fs));
    int64_t longest_n = 0;  // the longest step's dwell, which the input ring must hold
    for (const SweepStep& s : plan.steps) longest_n = std::max(longest_n, step_dwell_frames(plan, s.freq_hz));"""),
    ("""    // the dwell's one bound: it must fit in the input ring the sweep reads (plan Section 57)
    if (rings_ok && raw != nullptr &&
        static_cast<uint64_t>(dwell_n) + raw->v.hdr->largest_write_frames > raw->v.ring.capacity) {""",
     """    // the dwell's one bound: the longest step's must fit in the input ring the sweep reads (plan Sections 57 and 90)
    if (rings_ok && raw != nullptr &&
        static_cast<uint64_t>(longest_n) + raw->v.hdr->largest_write_frames > raw->v.ring.capacity) {"""),
    ("""            const uint64_t end = first + static_cast<uint64_t>(dwell_n);""",
     """            const int64_t dwell_n = step_dwell_frames(plan, st.freq_hz);  // this step's own (Eq. 338)
            const uint64_t end = first + static_cast<uint64_t>(dwell_n);"""),
])
