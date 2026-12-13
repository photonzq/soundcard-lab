"""The engine's checks of Auto phase from the newest 10 time constants of settled outputs
(notes/framework/scripts_archive/engine_diagnostics/dsp_checks.cpp): the generator check's Auto phase through the new
functions, and check_autophase (the wait and the time it says, the newest outputs only, a statistics window shorter than
10 time constants, what cancels a wait, a retune). Run from the repository's root."""
from pathlib import Path

P = Path("notes/framework/scripts_archive/engine_diagnostics/dsp_checks.cpp")
t = P.read_text(encoding="utf-8")


def swap(old, new):
    global t
    assert t.count(old) == 1, old[:90]
    t = t.replace(old, new)


swap("""        // Auto-phase: the mean phase becomes 0 and R stays.
        double off = lockin_autophase(&k, 0);
        check("auto-phase: the new offset equals the phase (rad)", off, th, 1e-6);""",
     """        // Auto-phase: the mean phase of the newest 10 time constants of settled outputs becomes 0, and R stays; 3 s of
        // the tone hold them, so it applies at once.
        check("auto-phase: applied at once with 10 tau of settled outputs in hand (1 = applied)",
              lockin_autophase(&k, 0) == LOCKIN_AP_APPLIED ? 1 : 0, 1, 0);
        double off = 0.0;
        lockin_autophase_state(&k, 0, &off, nullptr);
        check("auto-phase: the new offset equals the phase (rad)", off, th, 1e-6);""")

swap("""static void check_lockin_retune() {""",
     """// Auto phase from the newest 10 time constants of settled outputs, the user's choice (interfaces.md, Section 16.4;
// framework_plan.md, Section 58): asked while too few are in hand it waits and says the time it still needs, then
// applies on its own; it averages the newest 10 time constants only, whatever the statistics window; a Set, a Restart
// and a restart of every filter cancel a wait, and a retune starts its sums again while the wait goes on.
static void check_autophase() {
    std::printf("lock-in: auto phase from the newest 10 time constants of settled outputs\\n");
    const double fs = kFs, f = 1000.0, A = 0.2, tau = 0.05;  // 4 poles of 50 ms (demod_defaults): 10 tau = 0.5 s
    const double th1 = 0.4, th2 = -1.1;
    // x = A sin(2 pi f n / fs + theta) from capture index `first` on: the fixed oscillator's sine at phase theta
    auto tone = [&](uint64_t first, uint64_t count, double th) {
        std::vector<float> x(count);
        for (uint64_t i = 0; i < count; ++i)
            x[i] = static_cast<float>(A * std::sin(2.0 * kPiD * f * static_cast<double>(first + i) / fs + th));
        return x;
    };
    auto feed = [&](LockinBank* k, uint64_t* at, double seconds, double th) {
        const std::vector<float> x = tone(*at, static_cast<uint64_t>(std::llround(seconds * fs)), th);
        std::vector<LockinOutput> out(4096);
        for (uint64_t i = 0; i < x.size(); i += 480) {
            const uint64_t m = std::min<uint64_t>(480, x.size() - i);
            lockin_feed(k, x.data() + i, *at + i, m, out.data(), static_cast<uint32_t>(out.size()));
        }
        *at += x.size();
    };
    auto start = [&](LockinBank* k, double* settle) {
        lockin_init(k, fs, 1);
        DemodConfig c = demod_defaults();
        c.ref = REF_OSCILLATOR;
        c.freq = f;
        lockin_set_demod(k, 0, &c, nullptr, nullptr);
        lockin_set_rate(k, 100.0);  // outputs every 10 ms
        *settle = k->d[0].settle_s;  // the chain's, with the means at this rate's D
    };
    auto state = [](const LockinBank* k, double* off, double* left) {
        return static_cast<double>(lockin_autophase_state(k, 0, off, left));
    };
    double off = 0.0, left = 0.0, settle = 0.0;
    {
        LockinBank k;
        start(&k, &settle);
        uint64_t at = 0;
        feed(&k, &at, 0.25, th1);
        check("asked 0.25 s after the Set, the filter still settling: it waits (2 = waiting)",
              static_cast<double>(lockin_autophase(&k, 0)), LOCKIN_AP_WAITING, 0);
        state(&k, &off, &left);
        check("waiting: the offset stays as set (rad)", off, 0.0, 0.0);
        check("waiting: the time still needed, the settling still to come and 10 tau (s)", left,
              settle - 0.25 + 10.0 * tau, 1e-9);
        feed(&k, &at, settle - 0.25 + 10.0 * tau - 0.05, th1);
        check("50 ms short of 10 tau of settled outputs: still waiting (2 = waiting)", state(&k, &off, &left),
              LOCKIN_AP_WAITING, 0);
        check("  the time still needed: 50 ms, to within an output (s)", left, 0.05, 0.0101);
        feed(&k, &at, 0.1, th1);
        check("100 ms later: applied on its own (1 = applied)", state(&k, &off, &left), LOCKIN_AP_APPLIED, 0);
        // The 10 tau start as the filter has settled to 99 %, when the start-up transient of the 2 f term, which the
        // first section passes at about 1 / (4 pi f tau) = 1/628 of its size at first, still turns the phase by about
        // 1e-6 rad: hence 1e-5 rad here, and 1e-6 FS on outputs of 0.14 FS.
        check("  the new offset equals the tone's phase (rad)", off, th1, 1e-5);
        check("  the latest output turned with it: Y (FS)", k.d[0].Y, 0.0, 1e-6);
        check("  the latest output turned with it: X equals R (FS)", k.d[0].X, A / std::sqrt(2.0), 1e-6);
        feed(&k, &at, 0.2, th1);
        check("  the outputs 0.2 s after it: Y, no kick from the turn (FS)", k.d[0].Y, 0.0, 1e-6);
        lockin_free(&k);
    }
    {
        // the tone's phase steps from th1 to th2 after 2 s; 1.5 s later the newest 10 tau lie 1 to 1.5 s after the
        // step, when the four sections have let through all but about 3e-6 of it
        LockinBank k;
        start(&k, &settle);
        lockin_set_stats(&k, 3.0, false);  // a statistics window of 3 s, holding both phases
        uint64_t at = 0;
        feed(&k, &at, 2.0, th1);
        feed(&k, &at, 1.5, th2);
        double mx, my;
        lockin_stats(&k, 0, &mx, &my, nullptr, nullptr);
        std::printf("  the statistics window's mean phase (3 s, both phases), the rule before: %.4f rad\\n",
                    std::atan2(my, mx));
        check("phase stepped 1.5 s ago: applied at once (1 = applied)", static_cast<double>(lockin_autophase(&k, 0)),
              LOCKIN_AP_APPLIED, 0);
        state(&k, &off, nullptr);
        check("  the offset is the phase after the step: the newest 10 tau only (rad)", off, th2, 1e-5);
        lockin_free(&k);
    }
    {
        LockinBank k;
        start(&k, &settle);
        lockin_set_stats(&k, 0.1, false);  // a statistics window of 0.1 s, a fifth of 10 tau
        uint64_t at = 0;
        feed(&k, &at, 1.5, th1);
        check("statistics window 0.1 s, shorter than 10 tau: applied at once all the same (1 = applied)",
              static_cast<double>(lockin_autophase(&k, 0)), LOCKIN_AP_APPLIED, 0);
        state(&k, &off, nullptr);
        check("  the offset equals the tone's phase (rad)", off, th1, 1e-6);
        lockin_free(&k);
    }
    {
        LockinBank k;
        start(&k, &settle);
        uint64_t at = 0;
        feed(&k, &at, 0.25, th1);
        lockin_autophase(&k, 0);
        lockin_restart_demod(&k, 0, at);
        check("a Restart while it waits cancels it (0 = none)", state(&k, &off, &left), LOCKIN_AP_NONE, 0);
        lockin_autophase(&k, 0);
        lockin_restart(&k, at);
        check("a restart of every filter while it waits cancels it (0 = none)", state(&k, &off, &left), LOCKIN_AP_NONE, 0);
        lockin_autophase(&k, 0);
        DemodConfig c = demod_defaults();
        c.ref = REF_OSCILLATOR;
        c.freq = f;
        lockin_set_demod(&k, 0, &c, nullptr, nullptr);
        check("a Set while it waits cancels it (0 = none)", state(&k, &off, &left), LOCKIN_AP_NONE, 0);
        feed(&k, &at, 1.5, th1);
        lockin_autophase(&k, 0);
        state(&k, &off, nullptr);
        check("asked again with 1.5 s in hand: the offset equals the tone's phase (rad)", off, th1, 1e-6);
        lockin_free(&k);
    }
    {
        LockinBank k;
        start(&k, &settle);
        uint64_t at = 0;
        feed(&k, &at, 1.5, th1);
        lockin_autophase(&k, 0);  // applied: 1.5 s holds the settling (0.51 s at this rate) and 10 tau
        state(&k, &off, nullptr);
        check("before the retune: applied, the offset equals the phase (rad)", off, th1, 1e-6);
        DemodConfig c = demod_defaults();  // Set again, at phase offset 0: the filter from rest
        c.ref = REF_OSCILLATOR;
        c.freq = f;
        lockin_set_demod(&k, 0, &c, nullptr, nullptr);
        feed(&k, &at, 0.25, th1);
        lockin_autophase(&k, 0);
        bool restarted = true;
        lockin_retune(&k, 0, 1100.0, at, &restarted);
        check("a retune while it waits: the wait goes on (2 = waiting)", state(&k, &off, &left), LOCKIN_AP_WAITING, 0);
        check("  the time still needed: the settling from the retune and 10 tau, the sums started again (s)", left,
              settle + 10.0 * tau, 1e-9);
        lockin_free(&k);
    }
}

static void check_lockin_retune() {""")

swap("""    check_lockin();
""", """    check_lockin();
    check_autophase();
""")
P.write_text(t, encoding="utf-8")
print("ok")
