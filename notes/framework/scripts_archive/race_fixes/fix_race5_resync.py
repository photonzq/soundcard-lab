"""RACE-5 of race_audit.md, option B: a command that timed out may still run when the engine reaches it; the gateway
then follows the engine. The gateway's engine link marks a command that got no answer in time (kCmdNoAnswer); the
generator keeps the tones and sources whose last command got none "in doubt", and at the next answered status (code
43), which the engine gives only after carrying out every earlier command, sets them as the engine has them. Code 43
gains the tones (results[3]), counted as RACE-4 counts the sources, since no report of the tones existed. Edits
gen_commands.h/.cpp, engine_main.cpp, command_checks.cpp, engine_link.h/.cpp, generator.cpp, gen_check.cpp and
interfaces.md (code 43).
Usage: python fix_race5_resync.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: {n} matches for {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(rel, len(pairs), "edits")


# ---- engine: the tones in code 43 -------------------------------------------------------------------------------------
edit("engine/src/gen_commands.h", [
    ("    uint64_t posted_at[kMaxSourceSlots];\n    bool posted_on[kMaxSourceSlots];\n",
     "    uint64_t posted_at[kMaxSourceSlots];\n    bool posted_on[kMaxSourceSlots];\n"
     "    uint64_t posted_tone_at[kMaxTones];  // the same for each tone (gen_commands_tones_playing; RACE-5)\n"
     "    bool posted_tone_on[kMaxTones];\n"),
    ("uint32_t gen_commands_playing(const GenCommandQueue* q);\n",
     "uint32_t gen_commands_playing(const GenCommandQueue* q);\n"
     "// Command thread: the tones that play (bit t), from their phase references, with the tone starts and stops posted\n"
     "// but not yet applied counted as done (code 43's results[3], so that a client can follow the engine after a command\n"
     "// that got no answer in time; race_audit.md, RACE-5).\n"
     "uint32_t gen_commands_tones_playing(GenCommandQueue* q);\n"),
])

edit("engine/src/gen_commands.cpp", [
    ("        q->posted_on[c->tone] = c->kind == GC_SOURCE_SET;\n    }\n",
     "        q->posted_on[c->tone] = c->kind == GC_SOURCE_SET;\n    }\n"
     "    if ((c->kind == GC_TONE_SET || c->kind == GC_TONE_OFF) && c->tone < kMaxTones) {  // RACE-5\n"
     "        q->posted_tone_at[c->tone] = h + 1;\n"
     "        q->posted_tone_on[c->tone] = c->kind == GC_TONE_SET;\n"
     "    }\n"),
    ("void gen_commands_forget_posted(GenCommandQueue* q) {\n"
     "    for (uint32_t k = 0; k < kMaxSourceSlots; ++k) {\n"
     "        q->posted_at[k] = 0;\n"
     "        q->posted_on[k] = false;\n"
     "    }\n"
     "}\n",
     "void gen_commands_forget_posted(GenCommandQueue* q) {\n"
     "    for (uint32_t k = 0; k < kMaxSourceSlots; ++k) {\n"
     "        q->posted_at[k] = 0;\n"
     "        q->posted_on[k] = false;\n"
     "    }\n"
     "    for (uint32_t t = 0; t < kMaxTones; ++t) {\n"
     "        q->posted_tone_at[t] = 0;\n"
     "        q->posted_tone_on[t] = false;\n"
     "    }\n"
     "}\n\n"
     "uint32_t gen_commands_tones_playing(GenCommandQueue* q) {\n"
     "    const uint64_t tail = q->tail.load(std::memory_order_acquire);  // first, as in gen_commands_playing\n"
     "    uint32_t bits = 0;\n"
     "    for (uint32_t t = 0; t < kMaxTones; ++t) {\n"
     "        uint64_t i0 = 0, p0 = 0, step = 0;\n"
     "        bool on = gen_commands_tone_reference(q, t, &i0, &p0, &step);\n"
     "        if (q->posted_tone_at[t] > tail) on = q->posted_tone_on[t];\n"
     "        if (on) bits |= 1u << t;\n"
     "    }\n"
     "    return bits;\n"
     "}\n"),
])

edit("engine/apps/engine_main.cpp", [
    ("                r->results[2] = static_cast<double>(gf_bank_bits(&gfbank));  // bit f: filter slot f has a filter\n",
     "                r->results[2] = static_cast<double>(gf_bank_bits(&gfbank));  // bit f: filter slot f has a filter\n"
     "                r->results[3] = static_cast<double>(gen_commands_tones_playing(queue));  // bit t: tone t (RACE-5)\n"),
])

ENGINE_CHECK = r'''
// Code 43's tones (race_audit.md, RACE-5): from the tones' phase references, with the posted starts and stops counted.
static void check_posted_tones() {
    std::printf("RACE-5: the tones reported playing, with the tone starts and stops posted but not yet applied\n");
    const uint32_t fs = 48000;
    Generator g;
    gen_init(&g, 1, fs);
    GenCommandQueue* q = new GenCommandQueue;
    gen_commands_init(q, 480);
    uint64_t n = 0;
    std::vector<float> x;
    GenCommand t = {};
    t.kind = GC_TONE_SET;
    t.tone = 1;
    t.channel_mask = 1;
    t.freq_hz = 1000.0;
    t.amplitude = 0.25;
    check("RACE-5: tone 1 started (1 = yes)", gen_commands_post(q, &t), 1, 0);
    check("RACE-5: before the render thread's block, tone 1 is reported (bit 1)", gen_commands_tones_playing(q), 2, 0);
    render_blocks(q, &g, &n, 2, &x);
    check("RACE-5: after it, from its phase reference", gen_commands_tones_playing(q), 2, 0);
    GenCommand off = {};
    off.kind = GC_TONE_OFF;
    off.tone = 1;
    check("RACE-5: tone 1 switched off (1 = yes)", gen_commands_post(q, &off), 1, 0);
    check("RACE-5: before the block, no longer reported", gen_commands_tones_playing(q), 0, 0);
    render_blocks(q, &g, &n, 4, &x);
    check("RACE-5: after the block and the ramp, still not", gen_commands_tones_playing(q), 0, 0);
    gen_commands_reclaim(q);
    gen_commands_free(q);
    delete q;
    gen_free(&g);
}
'''

edit("engine/diagnostics/command_checks.cpp", [
    ("\n// A source's ramp (code 40's args[5]): 0 takes the queue's ramp,",
     ENGINE_CHECK + "\n// A source's ramp (code 40's args[5]): 0 takes the queue's ramp,"),
    ("    check_posted_playing();\n    check_no_ramp();\n",
     "    check_posted_playing();\n    check_posted_tones();\n    check_no_ramp();\n"),
])

# ---- gateway: a command without an answer, and the generator following the engine ------------------------------------
edit("gateway/src/engine_link.h", [
    ("inline bool cmd_ok(const CmdResult* r) { return r->status == CS_DONE && r->result_code == 0; }\n",
     "inline bool cmd_ok(const CmdResult* r) { return r->status == CS_DONE && r->result_code == 0; }\n"
     "// The record was sent but its answer did not come in time (status -1 with this result code): the engine still\n"
     "// carries the command out when it reaches it (race_audit.md, RACE-5).\n"
     "constexpr int kCmdNoAnswer = -2;\n"
     "inline bool cmd_no_answer(const CmdResult* r) { return r->status == -1 && r->result_code == kCmdNoAnswer; }\n"),
])

edit("gateway/src/engine_link.cpp", [
    ("        if (mono_seconds() - t0 > timeout_s) {\n"
     "            std::snprintf(out->reply, sizeof(out->reply), \"no answer from the engine\");\n"
     "            return;\n"
     "        }\n",
     "        if (mono_seconds() - t0 > timeout_s) {\n"
     "            out->result_code = kCmdNoAnswer;  // sent: it may still run (RACE-5)\n"
     "            std::snprintf(out->reply, sizeof(out->reply), \"no answer from the engine\");\n"
     "            return;\n"
     "        }\n"),
])

RESYNC = r'''
// The tones and sources in doubt (note_answer, above) are set as the engine has them: the engine answers a status
// (code 43) only after carrying out every earlier command, so the next answered status says what came of a command
// that got no answer in time (race_audit.md, RACE-5).
static const char* const kLateOn = "on: the engine started it after the page had stopped waiting";
static const char* const kLateOff = "off: the engine switched it off after the page had stopped waiting";

static void follow_engine(int64_t playing, uint32_t tones) {
    for (uint32_t t = 0; t < 4; ++t) {
        if (!(g_unsure_tones >> t & 1u)) continue;
        g_unsure_tones &= ~(1u << t);
        if (t == 0 && g_hooks.sweep_uses_tone0 && g_hooks.sweep_uses_tone0()) continue;  // the sweep's tone now
        GenTone& tn = t == 0 ? g_tone : g_tones[t - 1];
        const bool on = (tones >> t & 1u) != 0;
        if (tn.on == on) continue;
        tn.on = on;
        if (!on) tn.applied_dbfs = NAN;
        tn.message = on ? kLateOn : kLateOff;
        gw_log("tone %u %s: its command got no answer in time, and the engine carried it out later", t + 1,
               on ? "on" : "off");
        G->state_dirty = true;
    }
    for (int k = 0; k < kGenSourceSlots; ++k) {
        if (!(g_unsure_sources >> k & 1u)) continue;
        g_unsure_sources &= ~(1u << k);
        GenSource& s = g_sources[k];
        const bool on = (playing >> k & 1) != 0;
        if (s.on == on) continue;
        if (on && s.kind == "stream" && !g_runs[k].player) {  // a file started late, with nothing feeding it
            gw_cmd(CMD_SOURCE_OFF, static_cast<uint32_t>(k));
            g_sources[k].message = "stopped: the engine started the file after the page had stopped waiting, with "
                                   "nothing feeding it";
        } else {
            s.on = on;
            if (!on) s.applied_db = NAN;
            s.message = on ? kLateOn : kLateOff;
        }
        gw_log("source %d %s: its command got no answer in time, and the engine carried it out later", k + 1,
               on ? "on" : "off");
        G->state_dirty = true;
    }
}

// Which sources play (code 43): a source switched on that no longer plays has ended (a sweep played once); the status
// also carries the slots with a filter (Section 25.3).
static void poll_sources() {'''

edit("gateway/src/generator.cpp", [
    ("static GenTone g_tones[3];\n",
     "static GenTone g_tones[3];\n"
     "// RACE-5: the tones (bit 0: tone 1) and sources whose last command got no answer in time; the engine carries such a\n"
     "// command out when it reaches it, so they stay in doubt until the next answered status (follow_engine), or until an\n"
     "// answered command settles them\n"
     "static uint32_t g_unsure_tones = 0, g_unsure_sources = 0;\n"
     "static void note_answer(uint32_t* unsure, uint32_t bit, const CmdResult& r) {\n"
     "    if (cmd_no_answer(&r)) *unsure |= 1u << bit;\n"
     "    else if (r.status != -1) *unsure &= ~(1u << bit);\n"
     "}\n"),
    ("void gen_init() {\n    tone_from(state_default(\"tone\"), &g_tone, 1000.0);\n",
     "void gen_init() {\n    g_unsure_tones = g_unsure_sources = 0;\n    tone_from(state_default(\"tone\"), &g_tone, 1000.0);\n"),
    ("        r = gw_cmd(CMD_TONE_OFF, target);\n    } else {\n        return;\n    }\n    output_command_sent();\n",
     "        r = gw_cmd(CMD_TONE_OFF, target);\n    } else {\n        return;\n    }\n    output_command_sent();\n"
     "    note_answer(&g_unsure_tones, target, r);\n"),
    ("    CmdResult r = gw_cmd_v(CMD_SOURCE_SET, static_cast<uint32_t>(lead), a.args, a.iargs, \"\", 2.0);\n"
     "    output_command_sent();\n",
     "    CmdResult r = gw_cmd_v(CMD_SOURCE_SET, static_cast<uint32_t>(lead), a.args, a.iargs, \"\", 2.0);\n"
     "    output_command_sent();\n"
     "    note_answer(&g_unsure_sources, static_cast<uint32_t>(lead), r);\n"),
    ("        CmdResult r = gw_cmd(CMD_SOURCE_OFF, static_cast<uint32_t>(k));\n"
     "        output_command_sent();\n"
     "        if (cmd_ok(&r)) {\n"
     "            s.on = false;\n",
     "        CmdResult r = gw_cmd(CMD_SOURCE_OFF, static_cast<uint32_t>(k));\n"
     "        output_command_sent();\n"
     "        note_answer(&g_unsure_sources, static_cast<uint32_t>(k), r);\n"
     "        if (cmd_ok(&r)) {\n"
     "            s.on = false;\n"),
    ("        CmdResult r = gw_cmd_v(CMD_SOURCE_SET, static_cast<uint32_t>(k), a.args, a.iargs, a.text.c_str(), 2.0);\n"
     "        if (cmd_ok(&r)) {\n"
     "            s.on = true;\n",
     "        CmdResult r = gw_cmd_v(CMD_SOURCE_SET, static_cast<uint32_t>(k), a.args, a.iargs, a.text.c_str(), 2.0);\n"
     "        note_answer(&g_unsure_sources, static_cast<uint32_t>(k), r);\n"
     "        if (cmd_ok(&r)) {\n"
     "            s.on = true;\n"),
    ("            CmdResult r = gw_cmd_v(CMD_SOURCE_SET, static_cast<uint32_t>(slot), a.args, a.iargs, a.text.c_str(), 2.0);\n"
     "            if (cmd_ok(&r)) {\n",
     "            CmdResult r = gw_cmd_v(CMD_SOURCE_SET, static_cast<uint32_t>(slot), a.args, a.iargs, a.text.c_str(), 2.0);\n"
     "            note_answer(&g_unsure_sources, static_cast<uint32_t>(slot), r);\n"
     "            if (cmd_ok(&r)) {\n"),
    ("\n// Which sources play (code 43): a source switched on that no longer plays has ended (a sweep played once); the status\n"
     "// also carries the slots with a filter (Section 25.3).\nstatic void poll_sources() {", RESYNC),
    ("    if (playing != g_source_playing) {\n        g_source_playing = playing;\n",
     "    follow_engine(playing, static_cast<uint32_t>(trunc64(r.results[3])));  // after a command without an answer\n"
     "    if (playing != g_source_playing) {\n        g_source_playing = playing;\n"),
    ("void gen_engine_lost() {\n    outputs_off(true);\n",
     "void gen_engine_lost() {\n    outputs_off(true);\n    g_unsure_tones = g_unsure_sources = 0;  // nothing plays\n"),
    ("    if (g_tone.on) gw_cmd(CMD_TONE_OFF, 0);\n"
     "    for (int k = 0; k < 3; ++k)\n"
     "        if (g_tones[k].on) gw_cmd(CMD_TONE_OFF, static_cast<uint32_t>(k + 1));\n"
     "    for (int k = 0; k < kGenSourceSlots; ++k)\n"
     "        if (g_sources[k].on) gw_cmd(CMD_SOURCE_OFF, static_cast<uint32_t>(k));\n",
     "    // with those in doubt (RACE-5): a start that got no answer may have been carried out\n"
     "    if (g_tone.on || (g_unsure_tones & 1u)) gw_cmd(CMD_TONE_OFF, 0);\n"
     "    for (int k = 0; k < 3; ++k)\n"
     "        if (g_tones[k].on || (g_unsure_tones >> (k + 1) & 1u)) gw_cmd(CMD_TONE_OFF, static_cast<uint32_t>(k + 1));\n"
     "    for (int k = 0; k < kGenSourceSlots; ++k)\n"
     "        if (g_sources[k].on || (g_unsure_sources >> k & 1u)) gw_cmd(CMD_SOURCE_OFF, static_cast<uint32_t>(k));\n"),
])

GW_CHECK = r'''
// ---- 8. RACE-5: commands that got no answer in time ----------------------------------------------------------------------

static bool g_late = false;      // tone and source commands get no answer in time
static double g_late_tones = 0;  // code 43's results[3]: the tones the engine plays

static void late_stand_in(uint32_t code, uint32_t target, const std::vector<double>& args, const std::vector<int64_t>& iargs,
                          const char* text, CmdResult* out) {
    if (g_late && (code == CMD_TONE_SET || code == CMD_TONE_OFF || code == CMD_SOURCE_SET || code == CMD_SOURCE_OFF)) {
        out->status = -1;
        out->result_code = kCmdNoAnswer;
        std::snprintf(out->reply, sizeof(out->reply), "no answer from the engine");
        return;
    }
    stand_in(code, target, args, iargs, text, out);
    if (code == CMD_SOURCE_STATUS) out->results[3] = g_late_tones;
}

static void page_says(const char* json) {
    Msg m;
    if (msg_parse(json, std::strlen(json), &m)) {
        gw_handle(mstr(&m, "type", "").c_str(), &m);
        msg_free(&m);
    }
    settle();
}

static void late_answer_checks() {
    std::printf("8. RACE-5: a tone or source command that got no answer in time, carried out by the engine later\n");
    gw_lock();
    json_store_init(&G->store);
    gen_init();
    genfilter_init();
    gw_set_command_hook(late_stand_in);
    std::shared_ptr<EngineLink> fake(new EngineLink(), [](EngineLink* e) { delete e; });
    StreamMap* in = new StreamMap();
    in->rate = 48000;
    in->channels = 2;
    G->engine = fake;
    G->stream = in;
    set_output(1);
    g_playing = 0;
    g_bits = 0;
    g_late_tones = 0;
    auto on = [](bool b) { return std::string(b ? "on" : "off"); };
    auto poll = []() {
        gen_poll();
        settle();
    };
    const std::string late_on = "on: the engine started it after the page had stopped waiting";
    const std::string late_off = "off: the engine switched it off after the page had stopped waiting";
    g_late = true;
    page_says("{\"type\": \"tone\", \"freq_hz\": 1000, \"dbfs\": -20, \"channels\": 1, \"on\": true}");
    check_text("tone 1 switched on, no answer: the page keeps it off", on(gen_tone_data(0)->on), "off");
    page_says("{\"type\": \"source\", \"slot\": 2, \"kind\": \"white\", \"sub\": 1, \"level_db\": -15, \"seed\": 7, \"on\": true}");
    check_text("source 3 switched on, no answer: the page keeps it off", on(gen_source_data(2)->on), "off");
    g_late = false;
    g_late_tones = 1;  // the engine carried both out when it reached them
    g_playing = 4;
    poll();
    check_text("the next status: tone 1 on", on(gen_tone_data(0)->on), "on");
    check_text("  with the reason", gen_tone_data(0)->message, late_on);
    check_text("the next status: source 3 on", on(gen_source_data(2)->on), "on");
    check_text("  with the reason", gen_source_data(2)->message, late_on);
    g_late_tones = 0;  // a tone not in doubt is left as the page has it
    poll();
    check_text("a later status without tone 1: the page, sure of it, keeps it on", on(gen_tone_data(0)->on), "on");
    g_late_tones = 1;
    g_late = true;
    page_says("{\"type\": \"tone\", \"on\": false}");
    check_text("tone 1 switched off, no answer: the page keeps it on", on(gen_tone_data(0)->on), "on");
    page_says("{\"type\": \"source\", \"slot\": 2, \"on\": false}");
    check_text("source 3 switched off, no answer: the page keeps it on", on(gen_source_data(2)->on), "on");
    g_late = false;
    g_late_tones = 0;
    g_playing = 0;
    poll();
    check_text("the next status: tone 1 off", on(gen_tone_data(0)->on), "off");
    check_text("  with the reason", gen_tone_data(0)->message, late_off);
    check_text("the next status: source 3 off", on(gen_source_data(2)->on), "off");
    check_text("  with the reason", gen_source_data(2)->message, late_off);
    gw_set_command_hook(nullptr);
    G->engine.reset();
    G->stream = nullptr;
    G->have_state = false;
    gw_unlock();
    delete in;
}
'''

edit("gateway/checks/gen_check.cpp", [
    ("\nint main() {\n    std::string dir = std::string(GATEWAY_SOURCE_DIR) + \"/checks/data/\";\n",
     GW_CHECK + "\nint main() {\n    std::string dir = std::string(GATEWAY_SOURCE_DIR) + \"/checks/data/\";\n"),
    ("    zero_run_checks();\n    yyjson_doc_free(dd);\n",
     "    zero_run_checks();\n    late_answer_checks();\n    yyjson_doc_free(dd);\n"),
])

edit("notes/framework/interfaces.md", [
    ("`results[1]`: source changes dropped because the generator was full | The command path's query, so that a client sees a "
     "sweep played once end by itself |",
     "`results[1]`: source changes dropped because the generator was full, `results[3]`: bit $t$ set while tone $t$ plays, "
     "counted the same way (race_audit.md, RACE-5) | The command path's query, so that a client sees a sweep played once "
     "end by itself, and, after a command that got no answer in time, what came of it: the engine answers it only after "
     "carrying out every earlier command, and the gateway then sets the tones and sources whose last command got no "
     "answer as the engine has them |"),
])
