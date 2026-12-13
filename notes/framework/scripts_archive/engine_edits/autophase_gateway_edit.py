"""The gateway's part of Auto phase from the newest 10 time constants (gateway/src/lockin.cpp): a reply that says the
engine waits, its state asked for every half second while it does (command 52 with iargs[0] 1, on a thread of its own),
the time left said in the demodulator's reply line, the offset stored when it applies, a wait dropped at Set, Off,
Restart and when the engine's results close; and the check of it in gateway/checks/lockin_check.cpp with a stand-in
engine that waits twice and then applies. Run from the repository's root."""
from pathlib import Path


def edit(path, pairs):
    p = Path(path)
    t = p.read_text(encoding="utf-8")
    for old, new in pairs:
        assert t.count(old) == 1, (path, old[:90])
        t = t.replace(old, new)
    p.write_text(t, encoding="utf-8")


edit("gateway/src/lockin.cpp", [
    ("""void lockin_tick(double t) {
    if (G->results == nullptr || results_slot(G->results, "lockin") == nullptr) return;""",
     """// ---- Auto phase waiting in the engine (command 52; interfaces.md, Section 16.4) ---------------------------------------
//
// With too few settled outputs in hand the engine waits for the newest 10 time constants of them and applies Auto phase
// on its own. Meanwhile the gateway asks for its state every half second (iargs[0] 1), one demodulator at a time on a
// thread of its own, says the time left in the demodulator's reply line when the whole seconds change, and stores the
// new offset once it applies; each of these replies goes to the page that asked for Auto phase. A Set, Off or Restart
// of the demodulator, which cancel the wait in the engine, drop it here too and say their own reply.
struct ApWait {
    bool on;
    double next;  // the tick's time of the next question; below 0: at the first tick
    int page;     // the page connection that asked (reply.h)
    long said;    // the whole seconds last said
};
static ApWait g_ap[kLockinDemods] = {};
static bool g_ap_asking = false;

static void say(const char* panel, const std::string& text);  // the page messages' part, below
static std::string reply_of(const CmdResult& r);
static std::string panel_text(const char* what, int j, const std::string& text);

static std::string ap_waiting_text(double left_s) {
    char buf[96];
    std::snprintf(buf, sizeof(buf), "Auto phase averaging the newest 10 time constants, %.0f s left",
                  std::ceil(std::max(0.0, left_s)));
    return buf;
}

static void ap_tick(double t) {
    if (g_ap_asking || G->engine == nullptr) return;
    for (int j = 0; j < kLockinDemods; ++j) {
        ApWait& w = g_ap[j];
        if (!w.on) continue;
        if (w.next < 0) w.next = t + 0.5;
        if (t < w.next) continue;
        w.next = t + 0.5;
        g_ap_asking = true;
        const int page = w.page;
        gw_spawn([j, page]() {
            const GwOrigin o(page);  // the answer goes to the page that asked
            LockinArgs q = {};
            q.iargs[0] = 1;
            q.niargs = 1;
            const CmdResult r = send(CMD_LOCKIN_AUTOPHASE, j, &q);
            g_ap_asking = false;
            ApWait& a = g_ap[j];
            if (!a.on) return;  // a Set, Off or Restart came while the question waited, and said its own reply
            const long state = cmd_ok(&r) ? std::lround(r.results[2]) : -1;
            if (state == LOCKIN_AP_WAITING) {
                const long s = std::lround(std::ceil(std::max(0.0, r.results[1])));
                if (s != a.said) {
                    a.said = s;
                    say("demod", panel_text("demodulator", j, ap_waiting_text(r.results[1])));
                }
                return;
            }
            a.on = false;
            if (state == LOCKIN_AP_APPLIED) {
                yyjson_mut_val* d = cfg_rec("demods", j);
                if (d != nullptr) jset_num(G->store.doc, d, "phase_deg", r.results[0] * (180.0 / kPi));
                say("demod", panel_text("demodulator", j, reply_of(r)));
            } else {
                say("demod", panel_text("demodulator", j, "Auto phase cancelled: " +
                                                              (cmd_ok(&r) ? std::string("the filter started again")
                                                                          : reply_of(r))));
            }
        });
        return;  // one question at a time
    }
}

void lockin_tick(double t) {
    ap_tick(t);
    if (G->results == nullptr || results_slot(G->results, "lockin") == nullptr) return;"""),
    ("""void lockin_results_closed() {
    close_stream();
    g_n = 0;
}""",
     """void lockin_results_closed() {
    close_stream();
    g_n = 0;
    for (ApWait& w : g_ap) w.on = false;  // the engine is gone, and its waits with it
}"""),
    ("""            CmdResult r = send(CMD_LOCKIN_SET, j, &a);
            if (cmd_ok(&r)) {
                yyjson_mut_val* d = store_replace("demods", j, nd);""",
     """            CmdResult r = send(CMD_LOCKIN_SET, j, &a);
            if (cmd_ok(&r)) {
                g_ap[j].on = false;  // a Set cancels a wait for Auto phase
                yyjson_mut_val* d = store_replace("demods", j, nd);"""),
    ("""            CmdResult r = send(code, j, nullptr);
            if (cmd_ok(&r)) {
                yyjson_mut_val* d = cfg_rec("demods", j);
                if (act == "off")
                    jset_bool(G->store.doc, d, "on", false);
                else if (act == "autophase")
                    jset_num(G->store.doc, d, "phase_deg", r.results[0] * (180.0 / kPi));  // math.degrees
            }
            say("demod", panel_text("demodulator", j, gw_said(r)));""",
     """            CmdResult r = send(code, j, nullptr);
            bool waiting = false;
            if (cmd_ok(&r)) {
                yyjson_mut_val* d = cfg_rec("demods", j);
                g_ap[j].on = false;  // Off and Restart cancel a wait; Auto phase asked again starts it afresh
                if (act == "off")
                    jset_bool(G->store.doc, d, "on", false);
                else if (act == "autophase" && std::lround(r.results[2]) == LOCKIN_AP_WAITING) {
                    // too few settled outputs yet: the engine waits for them, and the gateway follows it (ap_tick)
                    waiting = true;
                    g_ap[j] = {true, -1.0, gw_origin(), std::lround(std::ceil(std::max(0.0, r.results[1])))};
                    say("demod", panel_text("demodulator", j, ap_waiting_text(r.results[1])));
                } else if (act == "autophase")
                    jset_num(G->store.doc, d, "phase_deg", r.results[0] * (180.0 / kPi));  // math.degrees
            }
            if (!waiting) say("demod", panel_text("demodulator", j, gw_said(r)));"""),
])

CHECK = r'''
// ---- Auto phase waiting in the engine: the gateway follows it (command 52, iargs[0] 1) --------------------------------

// The engine's answers to command 52 in turn: the request waits (12.3 s left), the first question too (11.2 s), the
// second finds it applied at 0.6 rad. Any other command as stand_in.
static int g_ap_answers = 0;
static void ap_stand_in(uint32_t code, uint32_t target, const std::vector<double>& args,
                        const std::vector<int64_t>& iargs, const char* text, CmdResult* out) {
    if (code != CMD_LOCKIN_AUTOPHASE) {
        stand_in(code, target, args, iargs, text, out);
        return;
    }
    {
        std::lock_guard<std::mutex> g(g_sent_mu);
        g_sent.push_back(Sent{code, target, args, iargs});
    }
    std::memset(out, 0, sizeof(*out));
    out->status = CS_DONE;
    const int n = g_ap_answers++;
    const double left = n == 0 ? 12.3 : n == 1 ? 11.2 : 0.0;
    out->results[0] = n >= 2 ? 0.6 : 0.0;
    out->results[1] = left;
    out->results[2] = n >= 2 ? 1.0 : 2.0;  // LOCKIN_AP_APPLIED, LOCKIN_AP_WAITING (engine/src/lockin.h)
    std::snprintf(out->reply, sizeof(out->reply), "%s", n >= 2 ? "phase offset set" : "averaging 10 tau");
}

static void check_autophase_wait() {
    std::printf("Auto phase waiting in the engine: the time left said, the offset stored when it applies\n");
    G->engine = std::shared_ptr<EngineLink>(new EngineLink(), [](EngineLink*) {});
    gw_set_command_hook(ap_stand_in);
    g_refuse = nullptr;
    g_ap_answers = 0;
    auto handle = [](const std::string& text) {
        Msg m;
        if (!msg_parse(text.data(), text.size(), &m)) return;
        m.page = 0;
        gw_lock();
        gw_handle("lockin", &m);
        gw_unlock();
        msg_free(&m);
    };
    // a tick of the main loop, then time for the question's thread, which runs holding the lock: taking the lock after
    // it has started waits for its end
    auto tick = [](double t) {
        gw_lock();
        lockin_tick(t);
        gw_unlock();
        for (int i = 0; i < 3; ++i) {
            std::this_thread::sleep_for(std::chrono::milliseconds(30));
            gw_lock();
            gw_unlock();
        }
    };
    std::string said;
    handle(R"({"type":"lockin","action":"set","index":0,"settings":{"ref":"oscillator","freq_hz":1000,"phase_deg":0}})");
    {
        std::lock_guard<std::mutex> g(g_sent_mu);
        g_sent.clear();
    }
    handle(R"({"type":"lockin","action":"autophase","index":0})");
    double deg = state_field("demods", 0, "phase_deg", "demod", &said);
    const std::string want_wait = "demodulator 1: Auto phase averaging the newest 10 time constants, 13 s left";
    report(said == want_wait, "asked with too few settled outputs: the reply line", said, want_wait,
           said == want_wait ? 0 : 1, 0);
    check_num("  the stored offset stays (deg)", deg, 0.0, 0.0);
    tick(1000.0);  // the first tick sets the time of the first question
    check_int("  the first tick asks nothing yet: commands 52 sent", g_ap_answers, 1);
    tick(1000.6);
    state_field("demods", 0, "phase_deg", "demod", &said);
    const std::string want_left = "demodulator 1: Auto phase averaging the newest 10 time constants, 12 s left";
    report(said == want_left, "half a second on: asked, the time left said again", said, want_left,
           said == want_left ? 0 : 1, 0);
    {
        std::lock_guard<std::mutex> g(g_sent_mu);
        const bool asked = !g_sent.empty() && g_sent.back().code == CMD_LOCKIN_AUTOPHASE &&
                           !g_sent.back().iargs.empty() && g_sent.back().iargs[0] == 1;
        check_int("  the question: command 52 with iargs[0] 1 (1 = yes)", asked ? 1 : 0, 1);
    }
    tick(1001.2);
    deg = state_field("demods", 0, "phase_deg", "demod", &said);
    report(said == "demodulator 1: phase offset set", "applied: the reply line", said, "demodulator 1: phase offset set",
           said == "demodulator 1: phase offset set" ? 0 : 1, 0);
    check_num("  the stored offset: 0.6 rad (deg)", deg, 0.6 * 180.0 / 3.14159265358979323846, 1e-9);
    tick(1001.8);
    check_int("  no question after it applied: commands 52 sent", g_ap_answers, 3);
    // a Restart while it waits drops it: no question follows
    g_ap_answers = 0;
    handle(R"({"type":"lockin","action":"autophase","index":0})");
    handle(R"({"type":"lockin","action":"reset","index":0})");
    tick(1002.0);
    tick(1002.6);
    check_int("Restart while it waits: no question follows (commands 52 sent)", g_ap_answers, 1);
    gw_set_command_hook(nullptr);
    G->engine.reset();
}
'''

edit("gateway/checks/lockin_check.cpp", [
    ("""// ---- the pass of the main loop: the snapshot and the lock-in stream (gateway.py, _send_lockin) ----------------------------""",
     CHECK.lstrip("\n") + """
// ---- the pass of the main loop: the snapshot and the lock-in stream (gateway.py, _send_lockin) ----------------------------"""),
    ("    check_retune();\n", "    check_retune();\n    check_autophase_wait();\n"),
])
print("ok")
