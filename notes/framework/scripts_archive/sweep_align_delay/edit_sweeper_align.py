"""The gateway's sweeper shares the FRA's delay (framework_plan.md, Section 89.7; the user's choices): at its start it
reads the delay the engine keeps (code 79); without one and without a reference input it aligns first, as a stepped
FRA run would, with a pilot of the FRA's Align time at the sweep's highest level; with a reference input it never
aligns. With a delay kept, each step's window starts Settle after the stimulus's change reaches the input (the change's
output index from code 77, plus the delay), and the tone's phase is read by the delay (code 97, bit 21) rather than by
Delta. Run from the repository's root."""
import pathlib

p = pathlib.Path("gateway/src/sweeper.cpp")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")


def rep(old, new):
    global s
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"expected one {old[:70]!r}, found {n}")
    s = s.replace(old, new)


rep('''    int spectrum_harmonics = 9;
    std::string requested_json = "{}";
};''', '''    int spectrum_harmonics = 9;
    std::string requested_json = "{}";
    // The delay shared with the FRA (framework_plan.md, Section 89.7): the engine's delay kept for the streams open
    // now, n_in - n_out in frames, which places each step's window and the tone's phase; NaN when the sweep runs
    // without one, as before.
    bool use_kept = false;
    double kept_offset = std::numeric_limits<double>::quiet_NaN();
};''')

rep('''    uint32_t mask = 1u << plan.response;
    if (plan.reference >= 0) mask |= 1u << plan.reference;
    const int64_t i2 = sweep_harmonics_iarg(mask, window_code, plan.input == "filtered");''',
    '''    uint32_t mask = 1u << plan.response;
    if (plan.reference >= 0) mask |= 1u << plan.reference;
    // with the delay kept, the reference tone's phase is read by it rather than by Delta (code 97, bit 21)
    const int64_t i2 = sweep_harmonics_iarg(mask, window_code, plan.input == "filtered") |
                       (plan.use_kept && ref_tone >= 0 ? int64_t{1} << 21 : int64_t{0});''')

HELPERS = '''
// ---- the delay shared with the FRA (framework_plan.md, Section 89.7; interfaces.md, Section 26.3) ---------------

// The engine's delay kept for the streams open now (code 79, read): true with *frames (NaN when none is kept), false
// when the engine does not answer code 79 (an engine before it), which leaves the sweep as before.
bool read_kept_delay(double* frames) {
    CmdResult r = gw_cmd(CMD_FRA_ALIGN, 0, {}, {0});
    if (!cmd_ok(&r)) return false;
    *frames = r.results[0];
    return true;
}

// The delay for this sweep, into plan->use_kept and plan->kept_offset: the one kept, or, without one and without a
// reference input, one measured now as a stepped FRA run measures it (the user's choice: a pilot of the FRA's Align
// time at the sweep's highest level, on the sweep's outputs, found on its response input, on the input it reads).
// With a reference input none is measured. False when the alignment failed (*why says so) or was cancelled (*why
// empty).
bool sweep_delay(SweepPlan* plan, std::string* why) {
    double kept = kNaN;
    if (!read_kept_delay(&kept)) return true;
    if (std::isfinite(kept)) {
        plan->use_kept = true;
        plan->kept_offset = kept;
        return true;
    }
    if (plan->reference >= 0 || plan->levels.empty()) return true;
    const double level = *std::max_element(plan->levels.begin(), plan->levels.end());
    yyjson_mut_val* fs = jget(G->store.root, "fra_settings");
    const double seconds = fs != nullptr ? jnum(fs, "align_s", 1.0) : 1.0;
    uint32_t lowest = 0;
    while (lowest < 31 && !(plan->outputs >> lowest & 1u)) ++lowest;
    uint64_t packed = (static_cast<uint64_t>(plan->outputs) << 32) | lowest;
    if (plan->input == "filtered") packed |= uint64_t{1} << 16;
    say("measuring", "Aligning output and input.", nullptr);
    CmdResult r = gw_cmd_v(CMD_FRA_ALIGN, 0, {level, seconds}, {1, static_cast<int64_t>(packed), plan->response, 0}, "",
                           2.0);
    if (!cmd_ok(&r)) {
        *why = "The sweep failed: the alignment was " + gw_said(r) + ".";
        return false;
    }
    const int64_t run = static_cast<int64_t>(r.results[0]);
    const double deadline = now_seconds() + seconds + 10.0;
    for (;;) {
        if (!g_cancel_reason.empty()) {
            gw_cmd(CMD_FRA_CANCEL);
            return false;
        }
        CmdResult st = gw_cmd(CMD_FRA_STATUS, 0, {}, {0});
        // the FRA's states (fra_run.h): 3 complete, 4 cancelled, 5 failed
        if (cmd_ok(&st) && static_cast<int64_t>(st.results[0]) == run) {
            const int phase = static_cast<int>(st.results[1]);
            if (phase == 3) break;
            if (phase == 4 || phase == 5) {
                *why = std::string("The sweep failed: the alignment: ") + st.reply;
                return false;
            }
        }
        if (now_seconds() > deadline) {
            gw_cmd(CMD_FRA_CANCEL);
            *why = "The sweep failed: the alignment did not end.";
            return false;
        }
        sleep_seconds(0.05);
    }
    if (!read_kept_delay(&kept) || !std::isfinite(kept)) {
        *why = "The sweep failed: the alignment kept no delay.";
        return false;
    }
    plan->use_kept = true;
    plan->kept_offset = kept;
    return true;
}

// The output index of the stimulus's latest change: tone 0's phase reference, which moves at each of its changes
// (code 77, a tone), or for the two tones, which keep no phase, the generator's last applied change (code 77, 2).
bool stimulus_change(const SweepPlan& plan, uint64_t* index) {
    CmdResult r = plan.stimulus == STIM_TONE ? gw_cmd(CMD_GEN_REFERENCE, 0, {}, {0, 0})
                                             : gw_cmd(CMD_GEN_REFERENCE, 0, {}, {2, 0});
    if (!cmd_ok(&r)) return false;
    *index = static_cast<uint64_t>(r.results[0]);
    return true;
}

// The output index at which the stimulus just set took effect: the first change read that differs from the one read
// before it was set (`had` false: none was read). False on cancellation, or when none comes within 2 s.
bool await_change(const SweepPlan& plan, bool had, uint64_t before, uint64_t* change) {
    const double deadline = now_seconds() + 2.0;
    for (;;) {
        uint64_t index = 0;
        if (stimulus_change(plan, &index) && (!had || index != before)) {
            *change = index;
            return true;
        }
        if (!g_cancel_reason.empty() || now_seconds() > deadline) return false;
        sleep_seconds(0.005);
    }
}

// ---- runner task ---------------------------------------------------------------------------------------------------
'''
rep('''
// ---- runner task ---------------------------------------------------------------------------------------------------
''', HELPERS)

rep('''    if (rings_ok) {
        say("measuring", "Sweep started.", nullptr);
        bool broke = false;
        for (size_t i = 0; i < plan.steps.size(); ++i) {''', '''    if (rings_ok) {
        bool broke = false;
        // the delay shared with the FRA, measured first when the sweep needs one and none is kept (Section 89.7)
        if (!sweep_delay(&plan, &message)) broke = true;
        if (!broke) say("measuring", "Sweep started.", nullptr);
        for (size_t i = 0; !broke && i < plan.steps.size(); ++i) {''')

rep('''            CmdResult r = set_stimulus(plan, st.level_dbfs, st.freq_hz);''',
    '''            // with the delay kept: the stimulus's latest change before it is set, to tell the new one apart
            uint64_t before = 0;
            const bool had = plan.use_kept && stimulus_change(plan, &before);
            CmdResult r = set_stimulus(plan, st.level_dbfs, st.freq_hz);''')

rep('''            const uint64_t first = ring_write_count(raw, flt, want_filtered) + static_cast<uint64_t>(settle_n);
            const uint64_t end = first + static_cast<uint64_t>(dwell_n);''',
    '''            uint64_t first = ring_write_count(raw, flt, want_filtered) + static_cast<uint64_t>(settle_n);
            if (plan.use_kept) {
                // the window starts Settle after the change reaches the input: its output index plus the delay kept
                uint64_t change = 0;
                if (!await_change(plan, had, before, &change)) {
                    if (g_cancel_reason.empty())
                        message = "The sweep failed: the generator did not say when the stimulus changed at " +
                                  sweep_fmt_g(st.level_dbfs) + " dBFS, " + sweep_fmt_g(st.freq_hz) + " Hz.";
                    broke = true;
                    break;
                }
                const int64_t at = static_cast<int64_t>(change) + std::llround(plan.kept_offset);
                const int64_t now_in = static_cast<int64_t>(ring_write_count(raw, flt, want_filtered));
                const int64_t ten_s = static_cast<int64_t>(10.0 * fs);
                if (at < now_in - ten_s || at > now_in + ten_s) {
                    message = "The sweep failed: the delay kept does not fit the streams; align again.";
                    broke = true;
                    break;
                }
                first = static_cast<uint64_t>(std::max<int64_t>(at, 0)) + static_cast<uint64_t>(settle_n);
            }
            const uint64_t end = first + static_cast<uint64_t>(dwell_n);''')

p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("sweeper.cpp edited;", "crlf" if crlf else "lf")
