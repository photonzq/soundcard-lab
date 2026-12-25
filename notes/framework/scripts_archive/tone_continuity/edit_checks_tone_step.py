"""One-off edit of the checks for plan Section 154, case B2, as the user chose it.

- engine/diagnostics/command_checks.cpp, `check_knob_step`: a change of frequency marked continuous adds no source
  (no cross-fade); the published reference holds at the step's frame with the old grid's phase there and the new step;
  Eq. (542) at a later frame; the commanded phase stays the one last set; the samples through the step against one
  sine whose phase runs on; a change of level sent with the phase last set keeps the running phase; a typed phase lands
  the tone on its frame-0 grid; two marked steps in one batch, and a marked step with a change of level in one batch.
- gateway/checks/gen_check.cpp, group 12: a tone message marked continuous sends `TONE_SET` with `iargs[1]` = 1 only
  while the tone plays, takes no phase from the message, reads code 77 kind 4 back and keeps its phase; a typed change
  is not marked and sends that phase; tones 2 to 4 alike.
- frontend/checks/page_logic_check.js and generator_page_check.js: both frequency knobs send their steps marked
  continuous (the Generator page's without the phase), the main page's level knob does not, and the knob's line.

Argument: the repository root (the Drive checkout or a copy of it).
"""
import sys
from pathlib import Path

COMMAND_CHECK = r'''// A knob's step (framework_plan.md, Section 154): a change of frequency marked continuous keeps the phase running,
// with no cross-fade, and the tone stays counted from frame 0, at p(n_k) - n_k s' there (Eq. 542); a change of level
// sent with the phase last set keeps the running phase; a typed phase lands the tone on its frame-0 grid again; several
// commands for the tone in one batch keep the mark when the later ones keep the frequency and phase.
static void check_knob_step() {
    std::printf("a knob's step: the phase runs on through a change of frequency\n");
    const uint32_t fs = 48000;
    const double two64 = 18446744073709551616.0;
    Generator g;
    gen_init(&g, 1, fs);
    GenCommandQueue q;
    gen_commands_init(&q, 480);
    uint64_t n = 0;
    std::vector<float> buf(480), out;
    const auto render = [&](uint32_t blocks) {
        for (uint32_t b = 0; b < blocks; ++b) {
            gen_commands_apply(&q, &g, n);
            gen_render(&g, n, 480, buf.data());
            out.insert(out.end(), buf.begin(), buf.end());
            n += 480;
        }
    };
    const auto cycles = [&](uint64_t d) {  // a 64-bit phase difference as a signed fraction of a cycle
        return static_cast<double>(static_cast<int64_t>(d)) / two64;
    };
    const double f1 = 1000.0, f2 = 1001.0, a = 0.5, phi = kPiD / 3;
    GenCommand on = {GC_TONE_SET, 0, 1, 0, f1, a, phi};
    gen_commands_post(&q, &on);
    render(10);
    const uint64_t nk = n, s1 = nco_step(f1, fs), s2 = nco_step(f2, fs);
    const uint64_t p_old = gen_tone_phase(&g, q.source[0], nk);  // the old grid's phase at the step's frame
    const uint32_t sources = g.n_sources;
    GenCommand step = {GC_TONE_SET, 0, 1, 1, f2, a, 0.0};  // marked continuous; its phase is not used
    gen_commands_post(&q, &step);
    render(10);
    check("the step adds no source, so no cross-fade (sources)", g.n_sources, sources, 0);
    uint64_t i0 = 0, p0 = 0, st = 0;
    gen_commands_tone_reference(&q, 0, &i0, &p0, &st);
    check("the published reference holds at the step's frame (frames after it)", static_cast<double>(i0 - nk), 0, 0);
    check("the phase there is the old grid's: no jump (64-bit units)", static_cast<double>(p0 - p_old), 0, 0);
    check("the step is the new frequency's (64-bit units)", static_cast<double>(st - s2), 0, 0);
    const uint64_t origin = p0 - i0 * st;  // Eq. (542), as code 77's kind 4 gives it
    const uint64_t later = nk + 4800123;
    check("Eq. (542): a later frame's phase is the origin's plus n steps (64-bit units)",
          static_cast<double>(gen_tone_phase(&g, q.source[0], later) - (origin + later * s2)), 0, 0);
    check("the commanded phase stays the one last set (rad)", q.phase[0], phi, 0);
    double worst = 0;  // the samples through the step against one sine whose phase runs on
    for (uint64_t k = nk - 960; k < nk + 2880; ++k) {
        const uint64_t ph = k < nk ? p_old - (nk - k) * s1 : p_old + (k - nk) * s2;
        worst = std::fmax(worst, std::fabs(out[k] - a * std::sin(nco_radians(ph))));
    }
    check("the samples through the step against one sine whose phase runs on (largest difference)", worst, 0, 1e-7);
    // a change of level sent with the phase last set, as the gateway sends it before it has read the new phase back
    const uint64_t nl = n, p_l = gen_tone_phase(&g, q.source[0], n);
    GenCommand level = {GC_TONE_SET, 0, 1, 0, f2, 0.25, phi};
    gen_commands_post(&q, &level);
    render(5);
    check("a change of level with the phase last set keeps the running phase (cycles)",
          cycles(gen_tone_phase(&g, q.source[0], nl + 10000) - (p_l + 10000 * s2)), 0, 1e-15);
    // a typed phase lands the tone on its frame-0 grid: pi/2 at frame 0 is a quarter cycle, 2^62 exactly
    GenCommand typed = {GC_TONE_SET, 0, 1, 0, f2, 0.25, kPiD / 2};
    gen_commands_post(&q, &typed);
    render(5);
    check("a typed phase: a quarter cycle plus n steps from frame 0 again (cycles)",
          cycles(gen_tone_phase(&g, q.source[0], n) - ((uint64_t{1} << 62) + n * s2)), 0, 1e-15);
    // two marked steps in one batch: the later one's frequency, the phase running on
    const uint64_t nb = n, pb = gen_tone_phase(&g, q.source[0], n);
    const uint32_t sb = g.n_sources;
    GenCommand s3 = {GC_TONE_SET, 0, 1, 1, 1003.0, 0.25, kPiD / 2};
    GenCommand s4 = {GC_TONE_SET, 0, 1, 1, 1004.0, 0.25, kPiD / 2};
    gen_commands_post(&q, &s3);
    gen_commands_post(&q, &s4);
    render(3);
    gen_commands_tone_reference(&q, 0, &i0, &p0, &st);
    check("two marked steps in one batch: no source added (sources)", g.n_sources, sb, 0);
    check("  the later one's frequency (64-bit units)", static_cast<double>(st - nco_step(1004.0, fs)), 0, 0);
    check("  no jump at the batch's frame (64-bit units)", static_cast<double>(p0 - pb), 0, 0);
    check("  at the batch's frame (frames after it)", static_cast<double>(i0 - nb), 0, 0);
    // a marked step and a change of level in one batch: the step stays continuous, the level cross-fades at its phase
    const uint64_t nc = n, pc = gen_tone_phase(&g, q.source[0], n);
    GenCommand s5 = {GC_TONE_SET, 0, 1, 1, 1005.0, 0.25, kPiD / 2};
    GenCommand lv = {GC_TONE_SET, 0, 1, 0, 1005.0, 0.2, kPiD / 2};
    gen_commands_post(&q, &s5);
    gen_commands_post(&q, &lv);
    render(3);
    check("a marked step and a change of level in one batch: the phase at the batch's frame runs on (cycles)",
          cycles(gen_tone_phase(&g, q.source[0], nc) - pc), 0, 1e-15);
    check("  the new level (peak)", q.amplitude[0], 0.2, 0);
    check("  the new frequency (Hz)", q.freq[0], 1005.0, 0);
    gen_free(&g);
}

'''

GATEWAY_CHECK = r'''// 12. A knob's step (framework_plan.md, Section 154): a tone message marked continuous sends TONE_SET with iargs[1] =
// 1 while the tone plays, takes no phase from the message, and reads the tone's phase at frame 0 back from code 77
// (kind 4) once the reference's step is the frequency sent; a typed change goes as before, with the phase read back.
static double g_ks_freq[4] = {};

static void knob_step_stand_in(uint32_t code, uint32_t target, const std::vector<double>& args,
                               const std::vector<int64_t>& iargs, const char* text, CmdResult* out) {
    std::lock_guard<std::mutex> lk(g_hook_mu);
    g_sent.push_back(SentCommand{code, target, args, iargs, text});
    out->status = CS_DONE;
    out->result_code = 0;
    std::snprintf(out->reply, sizeof(out->reply), "ok");
    for (double& r : out->results) r = 0.0;
    if (code == CMD_TONE_SET && target < 4) {
        g_ks_freq[target] = args[0];
        out->results[0] = 96000.0;
        out->results[1] = args[1];
    } else if (code == CMD_GEN_REFERENCE && iargs.size() >= 2 && iargs[0] == 4 && iargs[1] >= 0 && iargs[1] < 4) {
        // as the engine answers kind 4: the step of the frequency last sent, and a phase at frame 0 of 0.3 cycle for
        // tone 1, a tenth of a cycle more for each further tone
        const double cyc = 0.3 + 0.1 * static_cast<double>(iargs[1]);
        const uint64_t origin = static_cast<uint64_t>(cyc * 18446744073709551616.0);
        out->results[0] = 96480.0;
        out->results[1] = static_cast<double>(origin >> 32);
        out->results[2] = static_cast<double>(origin & 0xffffffffull);
        out->results[3] = std::round(g_ks_freq[iargs[1]] / 48000.0 * 18446744073709551616.0);
    }
}

static void knob_step_checks() {
    std::printf("12. A knob's step: marked continuous, the tone's phase from frame 0 read back\n");
    gw_lock();
    json_store_init(&G->store);
    gen_init();
    genfilter_init();
    gw_set_command_hook(knob_step_stand_in);
    std::shared_ptr<EngineLink> fake(new EngineLink(), [](EngineLink* e) { delete e; });
    StreamMap* in = new StreamMap();
    in->rate = 48000;
    in->channels = 2;
    G->engine = fake;
    G->stream = in;
    set_output(1);
    const double rad = 3.14159265358979323846 / 180.0;
    const auto sent = [](uint32_t code, uint32_t target) {  // the commands of one code and target since the last clear
        std::lock_guard<std::mutex> lk(g_hook_mu);
        std::vector<SentCommand> v;
        for (const SentCommand& s : g_sent)
            if (s.code == code && s.target == target) v.push_back(s);
        return v;
    };
    const auto clear = []() {
        std::lock_guard<std::mutex> lk(g_hook_mu);
        g_sent.clear();
    };
    clear();
    page_says("{\"type\": \"tone\", \"on\": true, \"freq_hz\": 1000, \"dbfs\": -20, \"channels\": 1, "
              "\"phase_deg\": 90}");
    auto t = sent(CMD_TONE_SET, 0);
    check_num("tone 1 started: TONE_SET sent (commands)", static_cast<double>(t.size()), 1, 0);
    check_num("  not marked, since it did not play (integer arguments)",
              t.empty() ? -1.0 : static_cast<double>(t[0].iargs.size()), 1, 0);
    check_num("  no reference read (commands)", static_cast<double>(sent(CMD_GEN_REFERENCE, 0).size()), 0, 0);
    clear();
    page_says("{\"type\": \"tone\", \"freq_hz\": 1001, \"dbfs\": -20, \"continuous\": true}");
    t = sent(CMD_TONE_SET, 0);
    check_num("a knob step of the playing tone 1: TONE_SET sent (commands)", static_cast<double>(t.size()), 1, 0);
    check_num("  marked: iargs[1]", t.size() == 1 && t[0].iargs.size() > 1 ? static_cast<double>(t[0].iargs[1]) : -1.0,
              1, 0);
    check_num("  at 1001 Hz", t.size() == 1 ? t[0].args[0] : -1.0, 1001, 0);
    const auto refs = sent(CMD_GEN_REFERENCE, 0);
    check_num("  the reference read back with kind 4 for tone 1 (1 = yes)",
              !refs.empty() && refs.back().iargs.size() >= 2 && refs.back().iargs[0] == 4 && refs.back().iargs[1] == 0
                  ? 1.0 : 0.0, 1, 0);
    check_num("  the tone's phase is the one read back (degrees)", gen_tone_data(0)->phase_deg, 108.0, 1e-9);
    clear();
    page_says("{\"type\": \"tone\", \"freq_hz\": 1002, \"dbfs\": -20, \"phase_deg\": 45, \"continuous\": true}");
    t = sent(CMD_TONE_SET, 0);
    check_num("a knob step that carries a phase: the phase sent is the tone's, not the message's (degrees)",
              t.size() == 1 ? t[0].args[2] / rad : -1.0, 108.0, 1e-9);
    clear();
    page_says("{\"type\": \"tone\", \"freq_hz\": 1003, \"dbfs\": -20}");
    t = sent(CMD_TONE_SET, 0);
    check_num("a typed change: not marked (integer arguments)",
              t.size() == 1 ? static_cast<double>(t[0].iargs.size()) : -1.0, 1, 0);
    check_num("  the phase sent is the tone's, as read back (degrees)", t.size() == 1 ? t[0].args[2] / rad : -1.0,
              108.0, 1e-9);
    check_num("  no reference read (commands)", static_cast<double>(sent(CMD_GEN_REFERENCE, 0).size()), 0, 0);
    clear();
    page_says("{\"type\": \"tone\", \"index\": 1, \"freq_hz\": 2001, \"dbfs\": -20, \"continuous\": true}");
    check_num("tone 2 off, a knob step: nothing sent (commands)", static_cast<double>(sent(CMD_TONE_SET, 1).size()),
              0, 0);
    page_says("{\"type\": \"tone\", \"index\": 1, \"on\": true, \"freq_hz\": 2001, \"dbfs\": -20, \"channels\": 2}");
    clear();
    page_says("{\"type\": \"tone\", \"index\": 1, \"freq_hz\": 2002, \"dbfs\": -20, \"continuous\": true}");
    t = sent(CMD_TONE_SET, 1);
    check_num("tone 2 playing, a knob step: marked (iargs[1])",
              t.size() == 1 && t[0].iargs.size() > 1 ? static_cast<double>(t[0].iargs[1]) : -1.0, 1, 0);
    check_num("  its phase read back (degrees)", gen_tone_data(1)->phase_deg, 144.0, 1e-9);
    gw_set_command_hook(nullptr);
    G->engine.reset();
    G->stream = nullptr;
    G->have_state = false;
    gw_unlock();
    delete in;
}

'''

EDITS = {
    "engine/diagnostics/command_checks.cpp": [
        ("""// The filter on each generator source (interfaces.md, Section 25.3)""",
         COMMAND_CHECK + """// The filter on each generator source (interfaces.md, Section 25.3)"""),
        ("""    check_coherence();
""", """    check_coherence();
    check_knob_step();
"""),
    ],
    "gateway/checks/gen_check.cpp": [
        ("""int main() {
""", GATEWAY_CHECK + """int main() {
"""),
        ("""    pulse_width_checks();
""", """    pulse_width_checks();
    knob_step_checks();
"""),
    ],
    "frontend/checks/page_logic_check.js": [
        ("""          elements["knob-note"].textContent === "Each step retunes the tone (a short cross-fade)." ? 1 : 0, 1, 0);
""", """          elements["knob-note"].textContent === "Each step retunes the tone, its phase running on." ? 1 : 0, 1, 0);
"""),
        ("""    check("the tone playing, +: one tone message with 1001.1 Hz, on (1 = yes)",
          sent.length - n0 === 1 && m.type === "tone" && m.on === true && m.freq_hz === 1001.1 ? 1 : 0, 1, 0);
""", """    check("the tone playing, +: one tone message with 1001.1 Hz, on, marked continuous (1 = yes)",
          sent.length - n0 === 1 && m.type === "tone" && m.on === true && m.freq_hz === 1001.1 &&
          m.continuous === true ? 1 : 0, 1, 0);
"""),
        ("""    check("the tone playing, +: the tone message with -18 dBFS (1 = yes)",
          sent.length - n0 === 1 && m.type === "tone" && m.dbfs === -18 ? 1 : 0, 1, 0);
""", """    check("the tone playing, +: the tone message with -18 dBFS, not marked continuous (1 = yes)",
          sent.length - n0 === 1 && m.type === "tone" && m.dbfs === -18 && m.continuous === undefined ? 1 : 0, 1, 0);
"""),
    ],
    "frontend/checks/generator_page_check.js": [
        ("""    check("+: the tone's settings sent with 1001 Hz, for tone 1 (1 = yes)",
          sent.length - n0 === 1 && m.type === "tone" && m.freq_hz === 1001 && m.index === undefined ? 1 : 0, 1, 0);
""", """    check("+: the tone's frequency sent with 1001 Hz, marked continuous and without the phase, for tone 1 (1 = yes)",
          sent.length - n0 === 1 && m.type === "tone" && m.freq_hz === 1001 && m.index === undefined &&
          m.continuous === true && m.phase_deg === undefined ? 1 : 0, 1, 0);
"""),
    ],
}


def main():
    root = Path(sys.argv[1])
    for rel, edits in EDITS.items():
        path = root / rel
        raw = path.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        text = raw.replace("\r\n", "\n")
        for old, new in edits:
            if text.count(old) != 1:
                sys.exit(f"{rel}: the text to replace is there {text.count(old)} times: {old[:80]!r}")
            text = text.replace(old, new)
        if crlf:
            text = text.replace("\n", "\r\n")
        path.write_bytes(text.encode("utf-8"))
        print(rel, "edited")


if __name__ == "__main__":
    main()
