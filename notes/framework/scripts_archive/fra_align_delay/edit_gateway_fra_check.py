"""gateway/checks/fra_check.cpp: the stand-in engine answers code 79; the first poll now also sends the alignment
(fra_align, none kept), a deliberate change of the reference 4 -> 5 messages; new checks of Align delay, forget, the
status's "kind": "align" and the fra_align message (interfaces.md, Section 13.5; framework_plan.md, Section 89).
Run from the repository's root."""
import pathlib
p = pathlib.Path("gateway/checks/fra_check.cpp")
raw = p.read_bytes(); crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
def rep(old, new):
    global s
    n = s.count(old)
    if n != 1: raise SystemExit(f"expected one {old[:70]!r}, found {n}")
    s = s.replace(old, new)

rep('''static double g_fake_status[4] = {0, 0, 0, 0};
static std::string g_fake_reply = "ok";''', '''static double g_fake_status[4] = {0, 0, 0, 0};
static std::string g_fake_reply = "ok";
// code 79's read: the offset (NaN: none kept), the quality, the age (s) and the packed output, input and flags
static double g_fake_align[4] = {NAN, NAN, NAN, 0.0};''')
rep('''    } else if (code == CMD_FRA_STATUS) {
        for (int i = 0; i < 4; ++i) out->results[i] = g_fake_status[i];
        std::snprintf(out->reply, sizeof(out->reply), "%s", g_fake_reply.c_str());
    } else {''', '''    } else if (code == CMD_FRA_STATUS) {
        for (int i = 0; i < 4; ++i) out->results[i] = g_fake_status[i];
        std::snprintf(out->reply, sizeof(out->reply), "%s", g_fake_reply.c_str());
    } else if (code == CMD_FRA_ALIGN) {
        const int64_t action = iargs.empty() ? -1 : iargs[0];
        if (action == 0) {
            for (int i = 0; i < 4; ++i) out->results[i] = g_fake_align[i];
            std::snprintf(out->reply, sizeof(out->reply), std::isfinite(g_fake_align[0]) ? "delay kept" : "no delay kept");
        } else if (action == 1) {
            out->results[0] = 43.0;
            out->results[1] = 0.0;
            std::snprintf(out->reply, sizeof(out->reply), "Aligning output and input.");
        } else {
            std::snprintf(out->reply, sizeof(out->reply), "delay forgotten");
        }
    } else {''')
rep('''    check_num("poll: sent 4 messages (result, impulse, room, status)", static_cast<double>(g_sent.size()), 4.0, 0.0);''',
    '''    // and, the phase having changed, the delay alignment the engine keeps (none here; interfaces.md, Section 13.5)
    check_num("poll: sent 5 messages (result, impulse, room, status, alignment)", static_cast<double>(g_sent.size()),
              5.0, 0.0);
    check_bool("poll: the alignment sent says none is kept",
               !g_sent.empty() && g_sent.back().second == "{\\"type\\":\\"fra_align\\",\\"have\\":false}", true);
    check_bool("poll: a stepped run's status has no kind (it is not an alignment)",
               g_sent.size() >= 2 && g_sent[g_sent.size() - 2].second.find("\\"kind\\"") == std::string::npos, true);''')

block = r'''    // The delay alignment (interfaces.md, Section 13.5; framework_plan.md, Section 89): Align delay and forget send
    // code 79; a poll whose phase changed reads the alignment kept and sends fra_align when it changed; the status of
    // an alignment, which counts no steps, says "kind": "align".
    {
        const auto last_of = [](uint32_t code, int64_t action) -> const SentCmd* {
            for (auto it = g_cmds.rbegin(); it != g_cmds.rend(); ++it)
                if (it->code == code && !it->iargs.empty() && it->iargs[0] == action) return &*it;
            return nullptr;
        };
        const auto count_of = [](uint32_t code) {
            size_t n = 0;
            for (const SentCmd& c : g_cmds) n += c.code == code ? 1 : 0;
            return static_cast<double>(n);
        };
        // the messages of a type sent, and a field of the last one
        const auto sent_of = [](const char* type) {
            const std::string tag = std::string("\"type\":\"") + type + "\"";
            std::vector<std::string> out;
            for (const auto& s : g_sent)
                if (s.second.find(tag) != std::string::npos) out.push_back(s.second);
            return out;
        };
        const auto field = [](const std::string& text, const char* name) {
            yyjson_doc* doc = yyjson_read(text.data(), text.size(), 0);
            yyjson_val* v = doc ? yyjson_obj_get(yyjson_doc_get_root(doc), name) : nullptr;
            std::string out = !v ? "(none)" : yyjson_is_str(v) ? yyjson_get_str(v) : yyjson_is_bool(v)
                ? (yyjson_get_bool(v) ? "true" : "false") : yyjson_is_num(v) ? std::to_string(yyjson_get_num(v)) : "?";
            if (doc) yyjson_doc_free(doc);
            return out;
        };
        const auto number = [](double x) { return std::to_string(x); };

        g_cmds.clear();
        g_sent.clear();
        handle_json(R"({"type":"fra","action":"align","seconds":2.5,"dbfs":-18,"output":1,"outputs":2,"response":1,"filtered":false})");
        const SentCmd* a = last_of(CMD_FRA_ALIGN, 1);
        check_bool("align: code 79 sent to measure (iargs[0] 1)", a != nullptr, true);
        if (a != nullptr) {
            check_num("align: args[0] the level (dBFS)", a->args.size() > 0 ? a->args[0] : NAN, -18.0, 0.0);
            check_num("align: args[1] the time (s)", a->args.size() > 1 ? a->args[1] : NAN, 2.5, 0.0);
            check_num("align: iargs[1] the outputs packed (mask 2 << 32 | lowest 1)", static_cast<double>(a->iargs[1]),
                      static_cast<double>((2ull << 32) | 1ull), 0.0);
            check_num("align: iargs[2] the response input", static_cast<double>(a->iargs[2]), 1.0, 0.0);
        }
        const std::vector<std::string> replies = sent_of("fra_reply");
        check_str("align: fra_reply's action", replies.empty() ? "" : field(replies.back(), "action"), "align");
        check_str("align: fra_reply ok", replies.empty() ? "" : field(replies.back(), "ok"), "true");
        check_str("align: fra_reply's run", replies.empty() ? "" : field(replies.back(), "run"), number(43.0));
        check_str("align: fra_reply's total (no steps)", replies.empty() ? "" : field(replies.back(), "total"), number(0.0));

        // the alignment's status: total 0, aligning; the phase changed, so the alignment is read
        g_fake_status[0] = 43.0; g_fake_status[1] = 1.0; g_fake_status[2] = 0.0; g_fake_status[3] = 0.0;
        g_fake_reply = "Aligning output and input.";
        g_cmds.clear();
        g_sent.clear();
        fra_poll_once_for_check();
        const std::vector<std::string> st = sent_of("fra_status");
        check_str("align: its status's kind", st.empty() ? "" : field(st.back(), "kind"), "align");
        check_bool("align: the phase changed: the alignment read (code 79, iargs[0] 0)",
                   last_of(CMD_FRA_ALIGN, 0) != nullptr, true);
        check_num("align: none kept yet, unchanged: no fra_align sent", static_cast<double>(sent_of("fra_align").size()),
                  0.0, 0.0);

        // complete: the alignment kept is sent (output 2, response input 2, by Align delay, 2.5 s)
        g_fake_status[1] = 3.0; g_fake_status[2] = 1.0;
        g_fake_reply = "Delay aligned.";
        g_fake_align[0] = 5137.25; g_fake_align[1] = 0.75; g_fake_align[2] = 1.5;
        g_fake_align[3] = 1.0 + 256.0 * 1.0 + 262144.0 * 2500.0;
        g_cmds.clear();
        g_sent.clear();
        fra_poll_once_for_check();
        std::vector<std::string> al = sent_of("fra_align");
        check_num("complete: one fra_align sent", static_cast<double>(al.size()), 1.0, 0.0);
        const std::string j = al.empty() ? "" : al.back();
        check_str("fra_align: have", field(j, "have"), "true");
        check_str("fra_align: frames", field(j, "frames"), number(5137.25));
        check_str("fra_align: quality", field(j, "quality"), number(0.75));
        check_str("fra_align: output (from 0)", field(j, "output"), number(1.0));
        check_str("fra_align: response (from 0)", field(j, "response"), number(1.0));
        check_str("fra_align: filtered", field(j, "filtered"), "false");
        check_str("fra_align: by", field(j, "by"), "align");
        check_str("fra_align: seconds", field(j, "seconds"), number(2.5));
        const double now = std::chrono::duration<double>(std::chrono::system_clock::now().time_since_epoch()).count();
        check_num("fra_align: at, now less the age (s)", j.empty() ? NAN : std::stod(field(j, "at")), now - 1.5, 2.0);

        // the same alignment read again, older: the message is unchanged and not sent again
        g_fake_status[1] = 0.0;
        g_fake_align[2] = 9.0;
        g_cmds.clear();
        g_sent.clear();
        fra_poll_once_for_check();
        check_bool("same alignment, later: read (the phase changed)", last_of(CMD_FRA_ALIGN, 0) != nullptr, true);
        check_num("same alignment, later: no fra_align sent", static_cast<double>(sent_of("fra_align").size()), 0.0, 0.0);
        // nothing changed: the poll does not read it
        g_cmds.clear();
        fra_poll_once_for_check();
        check_num("no change: code 79 not sent", count_of(CMD_FRA_ALIGN), 0.0, 0.0);

        // a run's own pilot (bit 17), 0.35 s on the filtered input (bit 16)
        g_fake_status[0] = 44.0; g_fake_status[1] = 2.0; g_fake_status[3] = 5.0;
        g_fake_align[0] = 5140.5; g_fake_align[1] = 0.5; g_fake_align[2] = 0.1;
        g_fake_align[3] = 0.0 + 256.0 * 1.0 + 65536.0 + 131072.0 + 262144.0 * 350.0;
        g_cmds.clear();
        g_sent.clear();
        fra_poll_once_for_check();
        al = sent_of("fra_align");
        check_str("run's own pilot: by", al.empty() ? "" : field(al.back(), "by"), "run");
        check_str("run's own pilot: filtered", al.empty() ? "" : field(al.back(), "filtered"), "true");
        check_str("run's own pilot: seconds", al.empty() ? "" : field(al.back(), "seconds"), number(0.35));
        const std::vector<std::string> st2 = sent_of("fra_status");
        check_str("a stepped run's status: no kind", st2.empty() ? "" : field(st2.back(), "kind"), "(none)");

        // forget: code 79 with iargs[0] 2, then the alignment read and sent at once
        g_fake_align[0] = NAN; g_fake_align[1] = NAN; g_fake_align[2] = NAN; g_fake_align[3] = 0.0;
        g_cmds.clear();
        g_sent.clear();
        handle_json(R"({"type":"fra","action":"forget"})");
        check_bool("forget: code 79 sent to forget (iargs[0] 2)", last_of(CMD_FRA_ALIGN, 2) != nullptr, true);
        check_bool("forget: then read (iargs[0] 0)", last_of(CMD_FRA_ALIGN, 0) != nullptr, true);
        al = sent_of("fra_align");
        check_str("forget: fra_align says none", al.empty() ? "" : field(al.back(), "have"), "false");
        const std::vector<std::string> fr = sent_of("fra_reply");
        check_str("forget: fra_reply's action", fr.empty() ? "" : field(fr.back(), "action"), "forget");

        // refused while a sweep runs, as Run is
        g_fake_sweep_running = true;
        g_cmds.clear();
        g_sent.clear();
        handle_json(R"({"type":"fra","action":"align","seconds":1,"dbfs":-24,"output":0,"outputs":1,"response":0})");
        check_num("align refused while a sweep runs: no command", static_cast<double>(g_cmds.size()), 0.0, 0.0);
        check_bool("align refused while a sweep runs: ok false",
                   !g_sent.empty() && g_sent.back().second.find("\"ok\":false") != std::string::npos, true);
        g_fake_sweep_running = false;
        g_fake_status[0] = 7.0; g_fake_status[1] = 3.0; g_fake_status[2] = 3.0; g_fake_status[3] = 3.0;
        g_fake_reply = "Measurement complete.";
    }

    // Gate message via fra_handle.
'''
rep('''    // Gate message via fra_handle.
''', block)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("ok", "crlf" if crlf else "lf")
