import sys
p = sys.argv[1] + "/checks/fra_check.cpp"
s = open(p, encoding='utf-8', newline='').read()
crlf = "\r\n" in s
def rep(old, new):
    global s
    if crlf: old, new = old.replace("\n", "\r\n"), new.replace("\n", "\r\n")
    assert s.count(old) == 1, old[:60]
    s = s.replace(old, new)
rep("""    check_num("swept start: args[6] excitation", g_cmds[0].args[6], 4.0, 0.0);
""",
"""    check_num("swept start: args[6] excitation", g_cmds[0].args[6], 4.0, 0.0);

    // The level as the rms: bit 16 of iargs[0] beside the periods averaged; "peak" leaves it clear; any other value of
    // `level`, or more periods than 16 bits hold, is refused without a command.
    for (const auto& lv : {std::pair<const char*, double>{"\\"rms\\"", 65536.0 + 12.0}, {"\\"peak\\"", 12.0}}) {
        g_cmds.clear();
        g_sent.clear();
        handle_json(std::string(R"({"type":"fra","action":"start","method":"impulse","low_hz":20,"high_hz":20000,"dbfs":-18,"sweep_s":2.0,"tail_s":1.0,"trigger_level":0.1,"excitation":2,"order":15,"repeats":12,"level":)") +
                    lv.first + R"(,"output":0,"outputs":1,"response":0,"reference":-1})");
        check_num(std::string("swept start, level ") + lv.first + ": iargs[0] periods + 65536 x rms",
                  g_cmds.empty() ? -1.0 : static_cast<double>(g_cmds[0].iargs[0]), lv.second, 0.0);
    }
    for (const char* bad : {R"("level":"loud","repeats":12)", R"("level":"rms","repeats":65536)"}) {
        g_cmds.clear();
        g_sent.clear();
        handle_json(std::string(R"({"type":"fra","action":"start","method":"impulse","low_hz":20,"high_hz":20000,"dbfs":-18,"sweep_s":2.0,"tail_s":1.0,"trigger_level":0.1,"excitation":2,"order":15,"output":0,"outputs":1,"response":0,"reference":-1,)") +
                    bad + "}");
        check_num(std::string("swept start refused, no command: ") + bad, static_cast<double>(g_cmds.size()), 0.0, 0.0);
    }
""")
rep("""    ImpulseResultInfo iinfo = {7, -12.0, 20.0, 20000.0, 2.0, 0.5, imp.first_frame, imp.peak_frame, 0, 0, -1, 0};""",
"""    ImpulseResultInfo iinfo = {7, -12.0, 20.0, 20000.0, 2.0, 0.5, imp.first_frame, imp.peak_frame, 0, 0, -1, 3,
                               -0.5, 6, 1};""")
rep("""    check_bool("poll: fra_impulse populated", fra_impulse() != nullptr && fra_impulse()->run == 7, true);
""",
"""    check_bool("poll: fra_impulse populated", fra_impulse() != nullptr && fra_impulse()->run == 7, true);
    if (fra_impulse() != nullptr) {
        check_num("poll: fra_impulse rms_dbfs", fra_impulse()->rms_dbfs, -0.5, 0.0);
        check_num("poll: fra_impulse periods", static_cast<double>(fra_impulse()->periods), 6.0, 0.0);
        check_bool("poll: fra_impulse level asked as the rms", fra_impulse()->level_rms, true);
        const std::string j = [] {
            yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
            std::string t = json_text(d, fra_impulse_json(d, *fra_impulse()));
            yyjson_mut_doc_free(d);
            return t;
        }();
        check_bool("poll: fra_impulse JSON has rms_dbfs, periods and level",
                   j.find("\\"rms_dbfs\\":-0.5") != std::string::npos && j.find("\\"periods\\":6") != std::string::npos &&
                       j.find("\\"level\\":\\"rms\\"") != std::string::npos, true);
    }
""")
open(p, 'w', encoding='utf-8', newline='').write(s)
print("ok")
