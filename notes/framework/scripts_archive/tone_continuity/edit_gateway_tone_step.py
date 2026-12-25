"""One-off edit of gateway/src/generator.cpp for plan Section 154, case B2, as the user chose it: a tone message marked
`"continuous": true` (a knob's step) sends `TONE_SET` with `iargs[1]` = 1 when the tone plays, takes no phase from
the message, and afterwards reads the tone's new phase counted from output frame 0 from code 77 (kind 4) in a task of
its own, once the reference's step is the new frequency's; that phase becomes the tone's `phase_deg`, so that the
Generator page's phase field, the row and a preset say what plays. The task counts in `gen_tasks`.

Argument: the repository root (the Drive checkout or a copy of it).
"""
import sys
from pathlib import Path

REL = "gateway/src/generator.cpp"

EDITS = [
    ("""static void tone_send(GenTone& t, uint32_t target, bool on, const std::string& label) {
    CmdResult r;
    if (on) {
        GenCommandArgs a = gen_tone_command(t);
        r = gw_cmd_v(CMD_TONE_SET, target, a.args, a.iargs, "", 2.0);
""", """// After a knob's step (framework_plan.md, Section 154): the tone's new phase counted from output frame 0, from code 77
// (kind 4: p(n0) - n0 * step, Eq. 542) once the render thread has applied the step, which shows as the reference's
// step being the new frequency's; it becomes the tone's phase_deg, so that the phase field, the row and a preset say
// what plays. A newer step of the same tone leaves an older task's answer unused; a tone that stopped ends the task.
static int g_phase_tasks = 0;
static uint64_t g_phase_gen[kMaxTones] = {};

static void phase_readback(uint32_t target, double freq_hz) {
    if (target >= kMaxTones) return;
    const uint64_t generation = ++g_phase_gen[target];
    ++g_phase_tasks;
    gw_spawn([target, freq_hz, generation]() {
        for (int round = 0; round < 40 && generation == g_phase_gen[target]; ++round) {
            const CmdResult r = gw_cmd(CMD_GEN_REFERENCE, 0, {}, {4, static_cast<int64_t>(target)}, "", 1.0);
            if (generation != g_phase_gen[target]) break;  // the lock was released while it waited
            if (!cmd_ok(&r)) {
                if (r.result_code == 3) break;  // the tone does not play
            } else {
                const int o = gw_output_slot();
                const double fs = o >= 0 && G->have_state ? static_cast<double>(G->state.streams[o].sample_rate) : 0.0;
                // the step as a double is exact to 1e-16 of the frequency: far below the knob's 1 mHz
                if (fs > 0.0 && std::fabs(r.results[3] / 18446744073709551616.0 * fs - freq_hz) < 1e-6) {
                    const uint64_t origin = (static_cast<uint64_t>(r.results[1]) << 32) |
                                            static_cast<uint64_t>(r.results[2]);
                    GenTone* t = gen_tone_data(static_cast<int>(target));
                    if (t != nullptr) t->phase_deg = static_cast<double>(origin) * (360.0 / 18446744073709551616.0);
                    G->state_dirty = true;
                    break;
                }
            }
            gw_sleep(0.005);  // the step waits for the render thread's next block
        }
        --g_phase_tasks;
    });
}

static void tone_send(GenTone& t, uint32_t target, bool on, const std::string& label, bool step = false) {
    CmdResult r;
    // a knob's step of a tone that plays: the phase runs on through the change (iargs[1] bit 0; Section 154)
    const bool marked = step && on && t.on;
    if (on) {
        GenCommandArgs a = gen_tone_command(t);
        if (marked) a.iargs.push_back(1);
        r = gw_cmd_v(CMD_TONE_SET, target, a.args, a.iargs, "", 2.0);
"""),
    ("""    if (cmd_ok(&r)) {
        t.on = on;
""", """    if (cmd_ok(&r)) {
        if (marked) phase_readback(target, t.freq_hz);
        t.on = on;
"""),
    ("""    if (mhas(m, "phase_deg")) t.phase_deg = py_mod(mnum(m, "phase_deg", 0.0), 360.0);  // absent: kept (Section 8.6)
""", """    const bool step = mbool(m, "continuous", false);  // a knob's step: no phase taken from it (Section 154)
    if (mhas(m, "phase_deg") && !step)
        t.phase_deg = py_mod(mnum(m, "phase_deg", 0.0), 360.0);  // absent: kept (Section 8.6)
"""),
    ("""    tone_send(t, 0, on, "tone 1");
""", """    tone_send(t, 0, on, "tone 1", step);
"""),
    ("""    if (mhas(m, "phase_deg")) t.phase_deg = py_mod(mnum(m, "phase_deg", 0.0), 360.0);
    bool on = mbool(m, "on", t.on);
""", """    const bool step = mbool(m, "continuous", false);  // a knob's step: no phase taken from it (Section 154)
    if (mhas(m, "phase_deg") && !step) t.phase_deg = py_mod(mnum(m, "phase_deg", 0.0), 360.0);
    bool on = mbool(m, "on", t.on);
"""),
    ("""    tone_send(t, static_cast<uint32_t>(k), on, "tone " + std::to_string(k + 1));
""", """    tone_send(t, static_cast<uint32_t>(k), on, "tone " + std::to_string(k + 1), step);
"""),
    ("""int gen_tasks() { return g_tasks; }
""", """int gen_tasks() { return g_tasks + g_phase_tasks; }
"""),
]


def main():
    path = Path(sys.argv[1]) / REL
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    for old, new in EDITS:
        if text.count(old) != 1:
            sys.exit(f"{REL}: the text to replace is there {text.count(old)} times: {old[:80]!r}")
        text = text.replace(old, new)
    long_lines = [i + 1 for i, line in enumerate(text.split("\n")) if len(line) > 120]
    if crlf:
        text = text.replace("\n", "\r\n")
    path.write_bytes(text.encode("utf-8"))
    print(REL, "edited; lines over 120 characters:", long_lines)


if __name__ == "__main__":
    main()
