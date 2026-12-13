"""The checks of the lock-in's phase offsets on the knob: check_lockin_phase in
notes/framework/scripts_archive/engine_diagnostics/dsp_checks.cpp (the bank's demodulator turned at once, a value beyond
pi, a waiting Auto phase cancelled, the refusals; a fast demodulator turned at its next packet and still valid, a
retune and a new phase together, a Set after them), check_phase in gateway/checks/lockin_check.cpp (the page messages
phase and fast_phase), and the phase knobs in frontend/checks/lockin_units_check.js. Run from the repository's root."""
from pathlib import Path


def edit(path, pairs):
    p = Path(path)
    t = p.read_text(encoding="utf-8")
    for old, new in pairs:
        assert t.count(old) == 1, (path, old[:90])
        t = t.replace(old, new)
    p.write_text(t, encoding="utf-8")


ENGINE = r'''// A phase offset set live (command 78; interfaces.md, Section 16.9): a demodulator of the bank turned at once without
// settling again, a phase beyond pi taken to -pi to pi, a waiting Auto phase cancelled, the refusals; a fast
// demodulator turned at its next packet and still valid, a retune and a new phase taken together, a Set after them.
static void check_lockin_phase() {
    std::printf("lock-in: a phase offset set live\n");
    const double fs = kFs, f = 1000.0, A = 0.2, th = 0.7;
    auto tone = [&](uint64_t i) {  // x = A sin(2 pi f i / fs + th): theta = th with the offset 0
        return static_cast<float>(A * std::sin(2.0 * kPiD * f * static_cast<double>(i) / fs + th));
    };
    {
        LockinBank k;
        lockin_init(&k, fs, 1);
        DemodConfig c = demod_defaults();
        c.ref = REF_OSCILLATOR;
        c.freq = f;
        lockin_set_demod(&k, 0, &c, nullptr, nullptr);
        lockin_set_rate(&k, 100.0);
        uint64_t at = 0;
        std::vector<LockinOutput> out(4096);
        auto feed = [&](double seconds) {
            const uint64_t n = static_cast<uint64_t>(std::llround(seconds * fs));
            std::vector<float> x(n);
            for (uint64_t i = 0; i < n; ++i) x[i] = tone(at + i);
            for (uint64_t i = 0; i < n; i += 480)
                lockin_feed(&k, x.data() + i, at + i, std::min<uint64_t>(480, n - i), out.data(),
                            static_cast<uint32_t>(out.size()));
            at += n;
        };
        feed(1.5);
        check("before: theta equals the tone's phase (rad)", std::atan2(k.d[0].Y, k.d[0].X), th, 1e-6);
        const char* why = lockin_set_phase(&k, 0, th);
        check("the offset set to the tone's phase: accepted (1 = yes)", why == nullptr, 1, 0);
        check("  the latest output turned at once: Y (FS)", k.d[0].Y, 0.0, 1e-8);
        check("  the filter did not start again: still settled (1 = yes)", lockin_settled(&k, 0), 1, 0);
        feed(0.05);
        check("  one time constant later: Y, no settling (FS)", k.d[0].Y, 0.0, 1e-7);
        check("  one time constant later: X equals R (FS)", k.d[0].X, A / std::sqrt(2.0), 1e-7);
        check("  the offset in force (rad)", k.d[0].cfg.phase_offset, th, 0.0);
        why = lockin_set_phase(&k, 0, th + 2.0 * kPiD);
        check("th + 2 pi: taken to -pi to pi, th again (rad)", k.d[0].cfg.phase_offset, th, 1e-12);
        feed(0.05);
        check("  and Y stays 0 (FS)", k.d[0].Y, 0.0, 1e-7);
        lockin_restart_demod(&k, 0, at);
        feed(0.1);
        check("a Restart, then Auto phase asked while the filter settles: it waits (2 = waiting)",
              static_cast<double>(lockin_autophase(&k, 0)), LOCKIN_AP_WAITING, 0);
        why = lockin_set_phase(&k, 0, 0.1);
        check("  a phase set meanwhile cancels the wait (0 = none)",
              static_cast<double>(lockin_autophase_state(&k, 0, nullptr, nullptr)), LOCKIN_AP_NONE, 0);
        why = lockin_set_phase(&k, 1, 0.0);
        check("demodulator 2, off: refused as 'demodulator is off' (1 = yes)",
              why != nullptr && std::strcmp(why, "demodulator is off") == 0, 1, 0);
        why = lockin_set_phase(&k, 0, std::numeric_limits<double>::quiet_NaN());
        check("NaN: refused as 'phase offset is not a number' (1 = yes)",
              why != nullptr && std::strcmp(why, "phase offset is not a number") == 0, 1, 0);
        check("  the offset unchanged (rad)", k.d[0].cfg.phase_offset, 0.1, 0.0);
        why = lockin_set_phase(&k, 8, 0.0);
        check("demodulator 9, beyond the bank: refused (1 = yes)", why != nullptr, 1, 0);
        lockin_free(&k);
    }
    {
        // poles 2: the one-period mean, which nulls the 2f term, then one section of 20 ms
        FastLockin* fl = new FastLockin;
        fast_init(fl, fs, nullptr);
        FastConfig c = {true, 0, FAST_OSCILLATOR, 0, f, 1, 0.0, 2, 20e-3};
        check("fast demodulator, a one-period mean and one section: set (1 = yes)", fast_set(fl, 0, &c), 1, 0);
        TestRing ring(1 << 16, 1);
        fast_feed(fl, &ring.r, 0);
        std::vector<float> pkt(480);
        uint64_t written = 0;
        FastOut o = {};
        auto feed = [&](uint64_t frames) {
            for (uint64_t done = 0; done < frames; done += 480) {
                for (uint32_t i = 0; i < 480; ++i) pkt[i] = tone(written + i);
                ring.write(pkt.data(), 480);
                written += 480;
                fast_feed(fl, &ring.r, ring_write_count(&ring.r));
            }
            fast_latest(fl, 0, &o);
        };
        feed(kFs / 2);
        check("fast, before: valid (1 = yes)", o.valid, 1, 0);
        check("fast, before: theta equals the tone's phase (rad)", std::atan2(o.y, o.x), th, 1e-6);
        const uint64_t since = fl->frames_since_set[0];
        const char* why = fast_rephase(fl, 0, th);
        check("fast, the offset set to the tone's phase: accepted (1 = yes)", why == nullptr, 1, 0);
        feed(480);
        check("fast, one packet after: still valid, nothing settles again (1 = yes)", o.valid, 1, 0);
        check("  the frames since the Set go on (frames)", static_cast<double>(fl->frames_since_set[0] - since), 480, 0);
        check("  Y (FS)", o.y, 0.0, 1e-6);
        check("  X equals R (FS)", o.x, A / std::sqrt(2.0), 1e-6);
        why = fast_rephase(fl, 1, 0.0);
        check("fast demodulator 2, off: refused as 'fast demodulator is off' (1 = yes)",
              why != nullptr && std::strcmp(why, "fast demodulator is off") == 0, 1, 0);
        why = fast_rephase(fl, 0, std::numeric_limits<double>::quiet_NaN());
        check("fast, NaN: refused as 'phase offset is not a number' (1 = yes)",
              why != nullptr && std::strcmp(why, "phase offset is not a number") == 0, 1, 0);
        const uint64_t phase_before = fl->osc_phase[0];
        fast_retune(fl, 0, 1100.0);
        fast_rephase(fl, 0, -0.5);
        feed(480);
        check("fast, a retune and a new phase before one packet: the accumulator went on (1 = yes)",
              fl->osc_phase[0] == phase_before + 480 * nco_step(1100.0, fs), 1, 0);
        check("  the new phase taken (rad)", fl->cfg[0].phase_offset, -0.5, 0.0);
        check("  the new frequency taken (Hz)", fl->cfg[0].freq, 1100.0, 0.0);
        c.freq = f;
        fast_set(fl, 0, &c);
        feed(480);
        check("fast, a Set after them: the accumulator starts at 0 again (1 = yes)",
              fl->osc_phase[0] == 480 * nco_step(f, fs), 1, 0);
        check("  at the Set's phase (rad)", fl->cfg[0].phase_offset, 0.0, 0.0);
        delete fl;
    }
}

int main() {'''

edit("notes/framework/scripts_archive/engine_diagnostics/dsp_checks.cpp", [
    ("\nint main() {", "\n" + ENGINE),
    ("    check_autophase();\n", "    check_autophase();\n    check_lockin_phase();\n"),
])

GATEWAY = r'''
// ---- a phase offset set live: the page messages phase and fast_phase (command 78) -----------------------------------

static void check_phase() {
    std::printf("a phase offset set live: page messages phase and fast_phase (command 78)\n");
    G->engine = std::shared_ptr<EngineLink>(new EngineLink(), [](EngineLink*) {});
    gw_set_command_hook(ap_stand_in);
    g_refuse = nullptr;
    g_ap_answers = 0;
    auto handle = [](const std::string& text) {
        {
            std::lock_guard<std::mutex> g(g_sent_mu);
            g_sent.clear();
        }
        Msg m;
        if (!msg_parse(text.data(), text.size(), &m)) return;
        m.page = 0;
        gw_lock();
        gw_handle("lockin", &m);
        gw_unlock();
        msg_free(&m);
    };
    auto sent = []() {
        std::lock_guard<std::mutex> g(g_sent_mu);
        return g_sent;
    };
    const double kPiC = 3.14159265358979323846;
    std::string said;
    handle(R"({"type":"lockin","action":"set","index":0,"settings":{"ref":"oscillator","freq_hz":1000,"phase_deg":0}})");
    handle(R"({"type":"lockin","action":"phase","index":0,"phase_deg":30.25})");
    std::vector<Sent> s = sent();
    check_int("phase: commands sent", static_cast<int64_t>(s.size()), 1);
    if (s.size() == 1) {
        check_int("phase: code", s[0].code, CMD_LOCKIN_PHASE);
        check_int("phase: target (demodulator 1)", s[0].target, 0);
        check_int("phase: iargs[0] (0, the bank)", s[0].iargs.empty() ? -1 : s[0].iargs[0], 0);
        check_num("phase: args[0] (rad)", s[0].args.empty() ? NAN : s[0].args[0], 30.25 * kPiC / 180.0, 1e-15);
    }
    check_num("phase: state.lockin.demods[0].phase_deg", state_field("demods", 0, "phase_deg", "demod", &said), 30.25,
              0.0);
    const std::string want = "demodulator 1: phase offset set to 30.250°";
    report(said == want, "phase: the panel's line", said, want, said == want ? 0 : 1, 0);

    handle(R"({"type":"lockin","action":"fast_set","index":1,"settings":{"ref":"oscillator","freq_hz":1000}})");
    handle(R"({"type":"lockin","action":"fast_phase","index":1,"phase_deg":190})");
    s = sent();
    check_int("fast_phase: commands sent", static_cast<int64_t>(s.size()), 1);
    if (s.size() == 1) {
        check_int("fast_phase: target (fast demodulator 2)", s[0].target, 1);
        check_int("fast_phase: iargs[0] (1, a fast one)", s[0].iargs.empty() ? -1 : s[0].iargs[0], 1);
    }
    check_num("fast_phase 190: stored as -170 degrees", state_field("fast", 1, "phase_deg", "fast", &said), -170.0, 0.0);
    const std::string want_fast = "fast demodulator 2: phase offset set to -170.000°";
    report(said == want_fast, "fast_phase: the panel's line", said, want_fast, said == want_fast ? 0 : 1, 0);

    handle(R"({"type":"lockin","action":"phase","index":0})");
    check_int("phase without phase_deg: commands sent", static_cast<int64_t>(sent().size()), 0);
    state_field(nullptr, 0, nullptr, "demod", &said);
    const std::string want_none = "demodulator 1: refused: no phase given; the settings in force stay";
    report(said == want_none, "phase without phase_deg: the panel's line", said, want_none, said == want_none ? 0 : 1, 0);

    // a waiting Auto phase is cancelled by a phase set: no question follows it
    handle(R"({"type":"lockin","action":"autophase","index":0})");
    handle(R"({"type":"lockin","action":"phase","index":0,"phase_deg":-5})");
    gw_lock();
    lockin_tick(2000.0);
    lockin_tick(2000.6);
    gw_unlock();
    for (int i = 0; i < 3; ++i) {
        std::this_thread::sleep_for(std::chrono::milliseconds(30));
        gw_lock();
        gw_unlock();
    }
    check_int("a phase set while Auto phase waits: no question follows (commands 52 sent)", g_ap_answers, 1);
    gw_set_command_hook(nullptr);
    G->engine.reset();
}
'''

edit("gateway/checks/lockin_check.cpp", [
    ("""// ---- the pass of the main loop: the snapshot and the lock-in stream (gateway.py, _send_lockin) ----------------------------""",
     GATEWAY.lstrip("\n") + """
// ---- the pass of the main loop: the snapshot and the lock-in stream (gateway.py, _send_lockin) ----------------------------"""),
    ("    check_autophase_wait();\n", "    check_autophase_wait();\n    check_phase();\n"),
])

PAGE = r'''
    // the phase offsets (the user's request: the same knob as the frequencies; Section 16.9)
    later(2000);
    page("for (const f of Object.values(FORMS)) for (const id of f.fields) delete $(id).dataset.edited; 0");
    stateK(1000);
    sentNow();
    const saidP = m => (m ? `${m.type} ${m.action} ${m.index} ${m.phase_deg}` : "nothing");
    pageEls["li-phase-knob"].click();
    checkText("the phase knob: the dialog's title", text("knob-title"), "Demodulator 1: phase offset");
    checkText("  -180 to 180 degrees: a sign and three digits above the point, three below", text("knob-digits"),
              " 000.000");
    checkText("  the degree digit chosen first, written as 1°", text("knob-step"), "Step 1°");
    checkText("  a running demodulator set here: a step turns its phase at once", text("knob-note"),
              "Each step turns the demodulator's phase at once.");
    pageEls["knob-plus"].click();
    checkText("+: the field", pageEls["li-phase"].value, "1.000");
    checkText("+: phase sent at once", saidP(lastSent()), "lockin phase 0 1");
    check("+: the field not marked as edited (1 = marked)", pageEls["li-phase"].dataset.edited ? 1 : 0, 0, 0);
    pageEls["knob-digits"].dispatch("click", {target: digitAt(2)});
    later(100);
    pageEls["knob-plus"].click();
    later(100);
    pageEls["knob-plus"].click();
    fireTimers();
    checkText("the 100° digit up twice from 1°: 201° goes round to -159°", pageEls["li-phase"].value, "-159.000");
    checkText("  and that is sent", saidP(lastSent()), "lockin phase 0 -159");
    checkText("  no bound is reported: a phase has none", text("knob-note"),
              "Each step turns the demodulator's phase at once.");
    later(100);
    pageEls["knob-minus"].click();
    checkText("the 100° digit down from -159°: -259° goes round to 101°", pageEls["li-phase"].value, "101.000");
    checkText("  and that is sent", saidP(lastSent()), "lockin phase 0 101");
    later(2000);
    typeIn("li-tau", 0.3);
    later(100);
    pageEls["knob-plus"].click();
    checkText("another change of the form waiting: nothing sent", saidP(lastSent()), "nothing");
    check("  the field marked as edited (1 = yes)", pageEls["li-phase"].dataset.edited ? 1 : 0, 1, 0);
    checkText("  the dialog says Set applies it", text("knob-note"), "Not applied: press Set demodulator.");
    later(2000);
    pageEls["li-f-phase-knob"].click();
    checkText("the fast demodulator's phase knob: the dialog's title", text("knob-title"),
              "Fast demodulator 1: phase offset");
    pageEls["knob-plus"].click();
    checkText("  +: fast_phase sent at once", saidP(lastSent()), "lockin fast_phase 0 1");
    pageEls["knob-close"].click();
    check("Close shuts the dialog (1 = open)", dlg.open ? 1 : 0, 0, 0);
}
'''

edit("frontend/checks/lockin_units_check.js", [
    ("""    pageEls["knob-close"].click();
    check("Close shuts the dialog (1 = open)", dlg.open ? 1 : 0, 0, 0);
}
""", PAGE.lstrip("\n")),
])
print("ok")
