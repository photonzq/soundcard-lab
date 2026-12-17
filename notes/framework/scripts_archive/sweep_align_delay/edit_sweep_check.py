"""gateway/checks/sweep_check.cpp and its reference data, for the sweeper sharing the FRA's delay (framework_plan.md,
Section 89.7). The stand-in engine answers code 79 (none kept unless a scenario keeps one; its alignment keeps
kFakeOffset), code 72 (the alignment complete, or failed) and code 77 (tone 0's change index, and the generator's last
applied change), the stimulus reaching the input kFakeLatency frames after the input written at its command. The two
reference scenarios have a reference input and no delay kept, so they run as before after one read of code 79,
which their reference command lists gain (sweep_calc.json, a deliberate change). The cancel and Stop output checks
keep a delay, so that they still test what they were written for, and count the stimulus's commands rather than all.
New scenarios: no reference input and none kept (the sweep aligns first, at its highest level, and places its windows
and phase by the delay), a reference input with a delay kept (used, no alignment), a failed alignment, and a delay
kept that does not fit the streams. Run from the repository's root."""
import json
import pathlib

# ---- the reference data: one read of code 79 first in each scenario -------------------------------------------------
# inserted as text in the file's own layout (Python's json.dump with an indent of one space), so that nothing else in
# it changes
ref = pathlib.Path("gateway/checks/data/sweep_calc.json")
raw = ref.read_bytes()
crlf = b"\r\n" in raw
text = raw.decode("utf-8").replace("\r\n", "\n")
head = '   "cmds": [\n'
read79 = ('    {\n     "code": 79,\n     "target": 0,\n     "args": [],\n     "iargs": [\n      0\n     ],\n'
          '     "text": ""\n    },\n')
if text.count(head) != 2 or head + read79 in text:
    raise SystemExit("expected the two scenarios' command lists without the read of code 79")
text = text.replace(head, head + read79)
data = json.loads(text)
for name in ("tone_level_clip", "twin_ccif"):
    assert data["scenarios"][name]["cmds"][0] == {"code": 79, "target": 0, "args": [], "iargs": [0], "text": ""}
ref.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
print(ref, "two reads of code 79 inserted")

# ---- the check -------------------------------------------------------------------------------------------------------
p = pathlib.Path("gateway/checks/sweep_check.cpp")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")


def rep(old, new):
    global s
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"expected one {old[:70]!r}, found {n}")
    s = s.replace(old, new)


rep('''void send_hook(int target, int, const std::string& text) { g_sent.push_back({target, text}); }''',
    '''void send_hook(int target, int, const std::string& text) { g_sent.push_back({target, text}); }

// The FRA's delay kept (code 79; plan Section 89.7): NaN for none. The stand-in's alignment keeps kFakeOffset, or
// fails when g_fake_align_fails; the stimulus set by a command reaches the input kFakeLatency frames after the input
// written at that command, so that a window placed by the delay starts kFakeLatency + Settle after it.
constexpr double kFakeOffset = 60000.0;
double g_fake_kept = std::numeric_limits<double>::quiet_NaN();
bool g_fake_align_fails = false;
int64_t g_fake_align_run = 0;
int64_t g_fake_latency = 0;
bool g_tone_playing = false;     // tone 0 has a phase reference (code 77, a tone)
uint64_t g_tone_index0 = 0;      // its output index of change
uint64_t g_applied_index = 0;    // the generator's last applied change (code 77, 2)
void fake_delay_reset(double kept, int64_t latency) {
    g_fake_kept = kept;
    g_fake_align_fails = false;
    g_fake_align_run = 0;
    g_fake_latency = latency;
    g_tone_playing = false;
    g_tone_index0 = g_applied_index = 0;
}
// the output index at which a stimulus set now changes, such that it reaches the input at the written count plus the
// latency by the stand-in's offset
uint64_t fake_change_index() {
    return static_cast<uint64_t>(static_cast<int64_t>(g_wc) + g_fake_latency - static_cast<int64_t>(kFakeOffset));
}''')

rep('''    if (code == CMD_TONE_SET && args.size() >= 2) {
        g_cur_freq = args[0];''', '''    if (code == CMD_TONE_SET && args.size() >= 2) {
        g_tone_playing = true;
        g_tone_index0 = g_applied_index = fake_change_index();
        g_cur_freq = args[0];''')
rep('''    } else if (code == CMD_SOURCE_SET && text) {
        double f1 = 0, a1 = 0, f2 = 0, a2 = 0;''', '''    } else if (code == CMD_SOURCE_SET && text) {
        g_applied_index = fake_change_index();
        double f1 = 0, a1 = 0, f2 = 0, a2 = 0;''')
rep('''    } else if (code == CMD_HARMONICS_MEASURE && !args.empty()) {
        ++g_req_counter;''', '''    } else if (code == CMD_FRA_ALIGN) {
        const int64_t action = iargs.empty() ? -1 : iargs[0];
        if (action == 0) {
            out->results[0] = g_fake_kept;
            out->results[1] = std::isfinite(g_fake_kept) ? 0.9 : g_fake_kept;
            std::snprintf(out->reply, sizeof(out->reply), std::isfinite(g_fake_kept) ? "delay kept" : "no delay kept");
        } else if (action == 1) {
            g_fake_align_run = 43;
            out->results[0] = 43.0;
            std::snprintf(out->reply, sizeof(out->reply), "Aligning output and input.");
        } else {
            g_fake_kept = std::numeric_limits<double>::quiet_NaN();
        }
    } else if (code == CMD_FRA_STATUS) {
        // the alignment ends at once: complete (and keeps kFakeOffset), or failed
        out->results[0] = static_cast<double>(g_fake_align_run);
        out->results[1] = g_fake_align_fails ? 5.0 : 3.0;
        out->results[2] = 1.0;
        out->results[3] = 0.0;
        std::snprintf(out->reply, sizeof(out->reply), g_fake_align_fails ? "No alignment signal found." : "Delay aligned.");
        if (!g_fake_align_fails && g_fake_align_run > 0) g_fake_kept = kFakeOffset;
    } else if (code == CMD_GEN_REFERENCE) {
        const int64_t kind = iargs.empty() ? -1 : iargs[0];
        if (kind == 0 && g_tone_playing) {
            out->results[0] = static_cast<double>(g_tone_index0);
            std::snprintf(out->reply, sizeof(out->reply), "phase reference");
        } else if (kind == 2) {
            out->results[0] = static_cast<double>(g_applied_index);
            std::snprintf(out->reply, sizeof(out->reply), "applied index");
        } else {
            out->status = CS_FAILED;
            out->result_code = 3;
            std::snprintf(out->reply, sizeof(out->reply), "no phase: not playing");
        }
    } else if (code == CMD_HARMONICS_MEASURE && !args.empty()) {
        ++g_req_counter;''')

# scenarios A and B: no delay kept (reference input: they run as before)
rep('''    // Scenario A: tone_level_clip
    {
        sweep_init();''', '''    // Scenario A: tone_level_clip
    {
        sweep_init();
        fake_delay_reset(std::numeric_limits<double>::quiet_NaN(), 0);''')
rep('''    // Scenario B: twin_ccif
    {
        sweep_init();''', '''    // Scenario B: twin_ccif
    {
        sweep_init();
        fake_delay_reset(std::numeric_limits<double>::quiet_NaN(), 0);''')

# the cancel and Stop output checks: a delay kept, the stimulus's commands counted
TONE_SETS = '''
    // the stimulus's commands among those sent (the delay's reads aside), with their frequencies
    const auto tone_sets = [] {
        std::vector<double> f;
        for (const RecCmd& c : g_cmds)
            if (c.code == CMD_TONE_SET) f.push_back(c.args.empty() ? -1.0 : c.args[0]);
        return f;
    };
'''
rep('''    // Scenario C: cancel mid-sweep restores stimulus; Stop output does NOT restore stimulus
    {
        sweep_init();''', TONE_SETS + '''    // Scenario C: cancel mid-sweep restores stimulus; Stop output does NOT restore stimulus
    {
        sweep_init();
        fake_delay_reset(kFakeOffset, 0);  // a delay kept: no alignment before the first step''')
rep('''        check_bool("cancel mid-sweep: restored tone0 (440 Hz)",
                   g_cmds.size() == 2 && g_cmds[1].code == CMD_TONE_SET && std::fabs(g_cmds[1].args[0] - 440.0) < 1e-9, true);''',
    '''        check_bool("cancel mid-sweep: restored tone0 (440 Hz)",
                   tone_sets().size() == 2 && std::fabs(tone_sets()[1] - 440.0) < 1e-9, true);''')
rep('''        // Stop output
        sweep_init();''', '''        // Stop output
        sweep_init();
        fake_delay_reset(kFakeOffset, 0);''')
rep('''        check_num("stop output: no restore command sent", static_cast<double>(g_cmds.size()), 1.0, 0.0);
    }''', '''        check_num("stop output: no restore command sent (the stimulus's commands)", static_cast<double>(tone_sets().size()),
                  1.0, 0.0);
    }

    // ---- the delay shared with the FRA (plan Section 89.7) ----------------------------------------------------------
    // the harmonics command of step k (0 from the first), and a sent status's message
    const auto harm = [](size_t k) -> const RecCmd* {
        size_t n = 0;
        for (const RecCmd& c : g_cmds)
            if (c.code == CMD_HARMONICS_MEASURE && n++ == k) return &c;
        return nullptr;
    };
    const auto said = [](const char* text) {
        for (const auto& m : g_sent)
            if (m.second.find(text) != std::string::npos) return true;
        return false;
    };
    const std::string two_levels =
        R"({"type":"sweep","action":"start","levels":{"start_dbfs":-20,"stop_dbfs":-10,"step_db":10},)"
        R"("freqs":{"start_hz":1000},"outputs":1,"response":0,"settle_ms":30,"dwell_ms":100})";
    const int64_t kBit21 = int64_t{1} << 21;

    // D. No reference input, none kept: the sweep aligns first, at its highest level, and places each window Settle after
    // the stimulus reaches the input (here 480 frames after the input written at its command) and reads the phase by
    // the delay.
    {
        sweep_init();
        fake_delay_reset(std::numeric_limits<double>::quiet_NaN(), 480);
        g_cmds.clear();
        g_sent.clear();
        g_wc = 100000;
        g_req_counter = 0;
        handle_json(two_levels);
        sweep_wait_idle_for_check();
        const bool four = g_cmds.size() >= 4;
        check_num("aligns first: code 79 read, then measured", four ? static_cast<double>(g_cmds[1].code) : -1.0,
                  static_cast<double>(CMD_FRA_ALIGN), 0.0);
        check_num("  measured (iargs[0] 1)", four && !g_cmds[1].iargs.empty() ? static_cast<double>(g_cmds[1].iargs[0]) : -1.0,
                  1.0, 0.0);
        check_num("  at the sweep's highest level (dBFS)", four && !g_cmds[1].args.empty() ? g_cmds[1].args[0] : NAN, -10.0, 0.0);
        check_num("  for the FRA's Align time (s, default 1)", four && g_cmds[1].args.size() > 1 ? g_cmds[1].args[1] : NAN, 1.0, 0.0);
        check_num("  on the sweep's outputs (output 1, mask 1)", four && g_cmds[1].iargs.size() > 1 ?
                  static_cast<double>(g_cmds[1].iargs[1]) : -1.0, static_cast<double>(uint64_t{1} << 32), 0.0);
        check_num("  then its status read (code 72)", four ? static_cast<double>(g_cmds[2].code) : -1.0,
                  static_cast<double>(CMD_FRA_STATUS), 0.0);
        check_num("  then the delay read again (code 79)", four ? static_cast<double>(g_cmds[3].code) : -1.0,
                  static_cast<double>(CMD_FRA_ALIGN), 0.0);
        check_bool("  said: Aligning output and input., then Sweep started.",
                   said("Aligning output and input.") && said("Sweep started."), true);
        const RecCmd* h0 = harm(0);
        const RecCmd* h1 = harm(1);
        check_num("step 1: window from the change reaching the input plus Settle (frames)",
                  h0 ? static_cast<double>(h0->iargs[0]) : -1.0, 100000.0 + 480.0 + kSettleN, 0.0);
        check_num("step 2: likewise, after step 1's frames (frames)", h1 ? static_cast<double>(h1->iargs[0]) : -1.0,
                  100000.0 + (kSettleN + kDwellN + 100) + 480.0 + kSettleN, 0.0);
        check_bool("  the phase read by the delay (code 97, bit 21)",
                   h0 != nullptr && (h0->iargs[2] & kBit21) != 0 && h1 != nullptr && (h1->iargs[2] & kBit21) != 0, true);
        check_bool("  the sweep completed", said("\\"phase\\":\\"complete\\""), true);
    }

    // E. A reference input and a delay kept: used, and no alignment.
    {
        sweep_init();
        fake_delay_reset(kFakeOffset, 240);
        g_cmds.clear();
        g_sent.clear();
        g_wc = 100000;
        g_req_counter = 0;
        handle_json(R"({"type":"sweep","action":"start","levels":{"start_dbfs":-20,"stop_dbfs":-20},)"
                    R"("freqs":{"start_hz":1000},"outputs":1,"response":0,"reference":1,"settle_ms":30,"dwell_ms":100})");
        sweep_wait_idle_for_check();
        bool measured = false;
        for (const RecCmd& c : g_cmds)
            if (c.code == CMD_FRA_ALIGN && !c.iargs.empty() && c.iargs[0] == 1) measured = true;
        check_bool("reference input, delay kept: no alignment measured", measured, false);
        const RecCmd* h0 = harm(0);
        check_num("  the window placed by the delay kept (frames)", h0 ? static_cast<double>(h0->iargs[0]) : -1.0,
                  100000.0 + 240.0 + kSettleN, 0.0);
        check_bool("  the phase read by it (bit 21)", h0 != nullptr && (h0->iargs[2] & kBit21) != 0, true);
    }

    // F. The alignment fails: the sweep fails with its cause, and plays no step.
    {
        sweep_init();
        fake_delay_reset(std::numeric_limits<double>::quiet_NaN(), 0);
        g_fake_align_fails = true;
        g_cmds.clear();
        g_sent.clear();
        g_wc = 100000;
        handle_json(two_levels);
        sweep_wait_idle_for_check();
        check_bool("a failed alignment: the sweep fails with its cause",
                   said("The sweep failed: the alignment: No alignment signal found.") && said("\\"phase\\":\\"failed\\""),
                   true);
        check_bool("  no step measured", harm(0) == nullptr, true);
    }

    // G. A delay kept that does not fit the streams (10^9 frames): the sweep fails and says to align again.
    {
        sweep_init();
        fake_delay_reset(1e9, 0);
        g_cmds.clear();
        g_sent.clear();
        g_wc = 100000;
        handle_json(two_levels);
        sweep_wait_idle_for_check();
        check_bool("a delay kept that does not fit: the sweep fails, saying to align again",
                   said("The sweep failed: the delay kept does not fit the streams; align again."), true);
        check_bool("  no step measured", harm(0) == nullptr, true);
    }''')

p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print(p, "edited")
