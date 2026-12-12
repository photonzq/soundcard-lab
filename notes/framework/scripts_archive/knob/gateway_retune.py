"""The compiled gateway's side of the live retune (command 76; interfaces.md, Section 16.8): the page message
{type: "lockin", action: "retune" or "fast_retune", index, freq_hz} sends command 76 (iargs[0] 0 the bank's
demodulator, 1 a fast one) and, when the engine accepts it, stores the new frequency in the demodulator's settings, so
that the state reports it and the page's field follows; the panel's line says "retuned to F Hz", or the refusal with
"the settings in force stay". lockin_check.cpp gains check_retune, which sends these messages through the stand-in for
the engine.

Argument: the repository root.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def patch(rel, pairs):
    p = ROOT / rel
    s = p.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in pairs:
        old, new = old.replace("\n", nl), new.replace("\n", nl)
        if s.count(old) != 1:
            sys.exit(f"{rel}: not found once: {old[:80]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print("patched", rel)


patch("gateway/src/lockin.cpp", [
    ("""// ctl_off for the controller (commands 56 to 59), stats with `window` (s) and `reset` for every demodulator's
// statistics (command 65).""",
     """// ctl_off for the controller (commands 56 to 59), stats with `window` (s) and `reset` for every demodulator's
// statistics (command 65), retune or fast_retune with `freq_hz` for a demodulator's or a fast demodulator's fixed
// oscillator, retuned live (command 76; interfaces.md, Section 16.8)."""),
    ("""    } else if (act == "ctl_set" || act == "ctl_off") {""",
     """    } else if ((act == "retune" && j >= 0 && j < kLockinDemods) || (act == "fast_retune" && j >= 0 && j < kLockinFast)) {
        // a fixed oscillator retuned live: the phase goes on and the filter keeps its state; the settings stored are
        // the frequency asked for, so that the state reports it and the page's field follows
        const bool fast = act == "fast_retune";
        const char* panel = fast ? "fast" : "demod";
        const char* what = fast ? "fast demodulator" : "demodulator";
        const double f = mnum(m, "freq_hz", NAN);
        if (!std::isfinite(f)) {
            say(panel, panel_text(what, j, "refused: no frequency given; the settings in force stay"));
        } else {
            LockinArgs a = {};
            a.args[0] = f;
            a.nargs = 1;
            a.iargs[0] = fast ? 1 : 0;
            a.niargs = 1;
            CmdResult r = send(CMD_LOCKIN_RETUNE, j, &a);
            if (cmd_ok(&r)) {
                yyjson_mut_val* d = cfg_rec(fast ? "fast" : "demods", j);
                if (d != nullptr) jset_num(G->store.doc, d, "freq_hz", f);
                char buf[160];
                std::snprintf(buf, sizeof(buf), "retuned to %.3f Hz%s", f,
                              r.results[1] > 0.5 ? ", the synchronous mean started again" : "");
                say(panel, panel_text(what, j, buf));
            } else {
                say(panel, panel_text(what, j, refused(r, true)));
            }
        }
    } else if (act == "ctl_set" || act == "ctl_off") {"""),
])

patch("gateway/checks/lockin_check.cpp", [
    ("""// ---- the pass of the main loop: the snapshot and the lock-in stream (gateway.py, _send_lockin) ----------------------------""",
     """// ---- the live retune (command 76; interfaces.md, Section 16.8) ------------------------------------------------------

static std::string lockin_state_text() {
    gw_lock();
    std::string text = gw_state_message();
    gw_unlock();
    return text;
}

// A field of state.lockin: list[j].key as a number, or messages.panel as text (in *text).
static double state_field(const char* list, int j, const char* key, const char* panel, std::string* text) {
    const std::string s = lockin_state_text();
    yyjson_doc* d = yyjson_read(s.data(), s.size(), 0);
    yyjson_val* lk = get(yyjson_doc_get_root(d), "lockin");
    double v = NAN;
    if (list != nullptr) v = num(get(yyjson_arr_get(get(lk, list), static_cast<size_t>(j)), key));
    if (panel != nullptr && text != nullptr) {
        yyjson_val* t = get(get(lk, "messages"), panel);
        *text = t != nullptr && yyjson_is_str(t) ? yyjson_get_str(t) : "";
    }
    yyjson_doc_free(d);
    return v;
}

static void check_retune() {
    std::printf("the live retune: page messages retune and fast_retune (command 76)\\n");
    G->engine = std::shared_ptr<EngineLink>(new EngineLink(), [](EngineLink*) {});
    gw_set_command_hook(stand_in);
    g_refuse = nullptr;
    auto handle = [](const std::string& text) {
        {
            std::lock_guard<std::mutex> g(g_sent_mu);
            g_sent.clear();
        }
        Msg m;
        if (!msg_parse(text.data(), text.size(), &m)) {
            report(false, "parsed: " + text, "no", "yes", 1, 0);
            return;
        }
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
    std::string said;
    handle(R"({"type":"lockin","action":"set","index":0,"settings":{"ref":"oscillator","freq_hz":1000}})");
    handle(R"({"type":"lockin","action":"retune","index":0,"freq_hz":1500.125})");
    std::vector<Sent> s = sent();
    check_int("retune: commands sent", static_cast<int64_t>(s.size()), 1);
    if (s.size() == 1) {
        check_int("retune: code", s[0].code, CMD_LOCKIN_RETUNE);
        check_int("retune: target (demodulator 1)", s[0].target, 0);
        check_int("retune: iargs[0] (0, the bank)", s[0].iargs.empty() ? -1 : s[0].iargs[0], 0);
        check_num("retune: args[0] (Hz)", s[0].args.empty() ? NAN : s[0].args[0], 1500.125, 0.0);
    }
    check_num("retune: state.lockin.demods[0].freq_hz", state_field("demods", 0, "freq_hz", "demod", &said), 1500.125, 0.0);
    report(said == "demodulator 1: retuned to 1500.125 Hz", "retune: the panel's line", said,
           "demodulator 1: retuned to 1500.125 Hz", said == "demodulator 1: retuned to 1500.125 Hz" ? 0 : 1, 0);

    const char* refusal = R"({"76":[3,"demodulator is off"]})";
    yyjson_doc* rf = yyjson_read(refusal, std::strlen(refusal), 0);
    g_refuse = yyjson_doc_get_root(rf);
    handle(R"({"type":"lockin","action":"retune","index":0,"freq_hz":2000})");
    g_refuse = nullptr;
    check_num("refused retune: the stored frequency stays (Hz)", state_field("demods", 0, "freq_hz", "demod", &said),
              1500.125, 0.0);
    const std::string want_refused = "demodulator 1: refused: demodulator is off; the settings in force stay";
    report(said == want_refused, "refused retune: the panel's line", said, want_refused, said == want_refused ? 0 : 1, 0);
    yyjson_doc_free(rf);

    handle(R"({"type":"lockin","action":"retune","index":0})");
    check_int("retune without freq_hz: commands sent", static_cast<int64_t>(sent().size()), 0);
    state_field(nullptr, 0, nullptr, "demod", &said);
    const std::string want_none = "demodulator 1: refused: no frequency given; the settings in force stay";
    report(said == want_none, "retune without freq_hz: the panel's line", said, want_none, said == want_none ? 0 : 1, 0);

    handle(R"({"type":"lockin","action":"fast_set","index":1,"settings":{"ref":"oscillator","freq_hz":1000}})");
    handle(R"({"type":"lockin","action":"fast_retune","index":1,"freq_hz":777})");
    s = sent();
    check_int("fast_retune: commands sent", static_cast<int64_t>(s.size()), 1);
    if (s.size() == 1) {
        check_int("fast_retune: code", s[0].code, CMD_LOCKIN_RETUNE);
        check_int("fast_retune: target (fast demodulator 2)", s[0].target, 1);
        check_int("fast_retune: iargs[0] (1, a fast one)", s[0].iargs.empty() ? -1 : s[0].iargs[0], 1);
        check_num("fast_retune: args[0] (Hz)", s[0].args.empty() ? NAN : s[0].args[0], 777.0, 0.0);
    }
    check_num("fast_retune: state.lockin.fast[1].freq_hz", state_field("fast", 1, "freq_hz", "fast", &said), 777.0, 0.0);
    report(said == "fast demodulator 2: retuned to 777.000 Hz", "fast_retune: the panel's line", said,
           "fast demodulator 2: retuned to 777.000 Hz", said == "fast demodulator 2: retuned to 777.000 Hz" ? 0 : 1, 0);
    handle(R"({"type":"lockin","action":"retune","index":8,"freq_hz":1000})");
    check_int("retune of demodulator 9, beyond the bank: commands sent", static_cast<int64_t>(sent().size()), 0);
    gw_set_command_hook(nullptr);
    G->engine.reset();
}

// ---- the pass of the main loop: the snapshot and the lock-in stream (gateway.py, _send_lockin) ----------------------------"""),
    ("""    if (dm != nullptr && dd != nullptr) check_messages(yyjson_doc_get_root(dm), get(yyjson_doc_get_root(dd), "meas"));""",
     """    if (dm != nullptr && dd != nullptr) check_messages(yyjson_doc_get_root(dm), get(yyjson_doc_get_root(dd), "meas"));
    check_retune();"""),
])
