"""Code 84 names the setting it switches off (recording.md, Section 7): iargs[0] the generation code 83 returned, 0 for
any; the engine keeps a newer setting, so that the gateway's off for an armed recorder that ended cannot switch off the
trigger of one armed just after it, whichever command reaches the engine first (both are sent with the gateway's lock
released). The engine (engine_main.cpp, command_ring.h), the gateway (record.cpp) and the check's stand-in
(rec_trigger_check.cpp). Argument: the repository root."""
import sys
from pathlib import Path
root = Path(sys.argv[1])
def edit(rel, pairs):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, a[:80])
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8", newline="\n")
edit("engine/src/command_ring.h", [
("""    // setting's generation, [1] min_gap in frames. Code 84 switches it off; the records stay readable.""",
"""    // setting's generation, [1] min_gap in frames. Code 84 switches it off, iargs[0] the generation of the setting to
    // switch off (0: whichever is set), so that an off overtaken by a newer setting keeps that one; the records stay
    // readable."""),
])
edit("engine/apps/engine_main.cpp", [
("""            case CMD_REC_TRIGGER_OFF:
                rectrig.k.set = false;
                if (live_ready) live_rec_trigger_off(&live);
                reply(r, 0, "recording trigger off");
                break;""",
"""            case CMD_REC_TRIGGER_OFF: {
                // iargs[0]: the setting to switch off (its generation), 0 for whichever is set; a newer one stays
                const uint64_t g = static_cast<uint64_t>(r->iargs[0]);
                r->results[0] = static_cast<double>(rectrig.generation);
                if (g != 0 && g != rectrig.generation) {
                    reply(r, 0, "a newer trigger kept");
                    break;
                }
                rectrig.k.set = false;
                if (live_ready) live_rec_trigger_off(&live);
                reply(r, 0, "recording trigger off");
                break;
            }"""),
])
edit("gateway/src/record.cpp", [
("""bool g_trigger_set = false;  // the gateway set the engine's recording trigger and has not switched it off""",
"""bool g_trigger_set = false;  // the gateway set the engine's recording trigger and has not switched it off
uint64_t g_trigger_generation = 0;  // the setting's generation (results[0] of code 83), which code 84 names"""),
("""            g_trigger_set = true;
        }""",
"""            g_trigger_set = true;
            g_trigger_generation = static_cast<uint64_t>(r.results[0]);
        }"""),
("""        if (g_armed.empty() && g_trigger_set && g_starting.empty()) {
            g_trigger_set = false;
            gw_cmd(CMD_REC_TRIGGER_OFF);  // the lock released while it waits
        }""",
"""        if (g_armed.empty() && g_trigger_set && g_starting.empty()) {
            // the setting this gateway made: an arming that overtakes this off keeps its own (command_ring.h, 84)
            g_trigger_set = false;
            gw_cmd(CMD_REC_TRIGGER_OFF, 0, {}, {static_cast<int64_t>(g_trigger_generation)});
        }"""),
])
edit("gateway/checks/rec_trigger_check.cpp", [
("""        g_engine->channel = iargs.size() > 1 ? iargs[1] : -1;
        std::snprintf(out->reply, sizeof(out->reply), "recording trigger set");
    } else if (code == CMD_REC_TRIGGER_OFF) {
        g_engine->on = false;
        ++g_engine->offs;
        std::snprintf(out->reply, sizeof(out->reply), "recording trigger off");""",
"""        g_engine->channel = iargs.size() > 1 ? iargs[1] : -1;
        out->results[0] = static_cast<double>(g_engine->generation);
        std::snprintf(out->reply, sizeof(out->reply), "recording trigger set");
    } else if (code == CMD_REC_TRIGGER_OFF) {  // as the engine: an off for an older setting keeps the newer one
        ++g_engine->offs;
        const uint64_t g = iargs.empty() ? 0 : static_cast<uint64_t>(iargs[0]);
        if (g == 0 || g == g_engine->generation) g_engine->on = false;
        std::snprintf(out->reply, sizeof(out->reply), g == 0 || g == g_engine->generation ? "recording trigger off"
                                                                                          : "a newer trigger kept");"""),
])
print("ok")
