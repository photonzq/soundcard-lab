"""gateway/checks/fra_check.cpp: the delay kept and an alignment's status go to the sweep view as well (the send hook's
target 3; framework_plan.md, Section 89.7). The first poll now sends six messages, the alignment twice; the align
section counts the FRA view's copies (target 1) and checks the sweep view's. Run from the repository's root."""
import pathlib

p = pathlib.Path("gateway/checks/fra_check.cpp")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")


def rep(old, new):
    global s
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"expected one {old[:70]!r}, found {n}")
    s = s.replace(old, new)


rep('''    check_num("poll: sent 5 messages (result, impulse, room, status, alignment)", static_cast<double>(g_sent.size()),
              5.0, 0.0);''', '''    check_num("poll: sent 6 messages (result, impulse, room, status, the alignment to the FRA and the sweep view)",
              static_cast<double>(g_sent.size()), 6.0, 0.0);
    check_bool("poll: the alignment to the sweep view as well (target 3; plan Section 89.7)",
               g_sent.size() >= 2 && g_sent.back().first == 3 && g_sent[g_sent.size() - 2].first == 1 &&
                   g_sent.back().second == g_sent[g_sent.size() - 2].second, true);''')
rep('''               g_sent.size() >= 2 && g_sent[g_sent.size() - 2].second.find("\\"kind\\"") == std::string::npos, true);''',
    '''               g_sent.size() >= 3 && g_sent[g_sent.size() - 3].second.find("\\"type\\":\\"fra_status\\"") != std::string::npos &&
                   g_sent[g_sent.size() - 3].second.find("\\"kind\\"") == std::string::npos, true);''')
rep('''        // the messages of a type sent, and a field of the last one
        const auto sent_of = [](const char* type) {
            const std::string tag = std::string("\\"type\\":\\"") + type + "\\"";
            std::vector<std::string> out;
            for (const auto& s : g_sent)
                if (s.second.find(tag) != std::string::npos) out.push_back(s.second);
            return out;
        };''', '''        // the messages of a type sent to the FRA view or a page (the sweep view's copies, target 3, aside), and a field
        // of the last one
        const auto sent_of = [](const char* type) {
            const std::string tag = std::string("\\"type\\":\\"") + type + "\\"";
            std::vector<std::string> out;
            for (const auto& s : g_sent)
                if (s.first != 3 && s.second.find(tag) != std::string::npos) out.push_back(s.second);
            return out;
        };
        // those of a type sent to the sweep view (the Sweeps page shares the delay; plan Section 89.7)
        const auto sweep_view_of = [](const char* type) {
            const std::string tag = std::string("\\"type\\":\\"") + type + "\\"";
            std::vector<std::string> out;
            for (const auto& s : g_sent)
                if (s.first == 3 && s.second.find(tag) != std::string::npos) out.push_back(s.second);
            return out;
        };''')
rep('''        check_str("align: its status's kind", st.empty() ? "" : field(st.back(), "kind"), "align");''',
    '''        check_str("align: its status's kind", st.empty() ? "" : field(st.back(), "kind"), "align");
        check_bool("align: its status to the sweep view as well", !st.empty() && !sweep_view_of("fra_status").empty() &&
                   sweep_view_of("fra_status").back() == st.back(), true);''')
rep('''        check_num("complete: one fra_align sent", static_cast<double>(al.size()), 1.0, 0.0);''',
    '''        check_num("complete: one fra_align sent", static_cast<double>(al.size()), 1.0, 0.0);
        check_bool("  and the same to the sweep view", !al.empty() && sweep_view_of("fra_align").size() == 1 &&
                   sweep_view_of("fra_align").back() == al.back(), true);''')
rep('''        const std::vector<std::string> st2 = sent_of("fra_status");
        check_str("a stepped run's status: no kind", st2.empty() ? "" : field(st2.back(), "kind"), "(none)");''',
    '''        const std::vector<std::string> st2 = sent_of("fra_status");
        check_str("a stepped run's status: no kind", st2.empty() ? "" : field(st2.back(), "kind"), "(none)");
        check_num("  and not to the sweep view", static_cast<double>(sweep_view_of("fra_status").size()), 0.0, 0.0);''')

p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print(p, "edited")
