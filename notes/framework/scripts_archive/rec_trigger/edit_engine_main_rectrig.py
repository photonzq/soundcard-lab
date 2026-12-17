"""The engine's codes 83 and 84 (recording.md, Section 7): trigger_from_command shared with code 30, RecTrigKeep, the handlers, the slot set up again at each attach of the live processing, and the generator trigger following its tone and the offset Delta. Argument: the repository root."""
import sys
from pathlib import Path
root = Path(sys.argv[1])
p = root / "engine/apps/engine_main.cpp"
s = p.read_text(encoding="utf-8")
def rep(a, b):
    global s
    assert s.count(a) == 1, a[:80]
    s = s.replace(a, b)

rep("""    case CMD_METERS_HARMONICS: return "METERS_HARMONICS";
""", """    case CMD_METERS_HARMONICS: return "METERS_HARMONICS";
    case CMD_REC_TRIGGER_SET: return "REC_TRIGGER_SET";
    case CMD_REC_TRIGGER_OFF: return "REC_TRIGGER_OFF";
""")

rep("""// A demodulator's settings as the last LOCKIN_SET gave them, kept so that a generator reference follows its tone.""",
"""// The trigger of codes 30 and 83, as both pack it (command_ring.h): iargs[0] the kind (type, slope, condition,
// negative), iargs[1] the channel, args[2] the level, args[3] the hysteresis (clipped at 0), args[6] and args[7] the
// window's low and high (FS) or the pulse's shortest and longest width (s, here in frames). The caller checks the kind
// and the channel, and fills the generator trigger's reference.
static void trigger_from_command(const CommandRecord* r, double fs, TriggerConfig* tc) {
    const uint64_t code = static_cast<uint64_t>(r->iargs[0]);
    const uint32_t sub = (code >> 24) & 0xFF;
    tc->type = static_cast<TriggerType>(code & 0xFF);
    tc->channel = static_cast<uint32_t>(r->iargs[1]);
    tc->slope = static_cast<TriggerSlope>((code >> 8) & 0xFF);
    tc->level = r->args[2];
    tc->hysteresis = r->args[3] > 0.0 ? r->args[3] : 0.0;
    tc->low = r->args[6];
    tc->high = r->args[7];
    tc->window_when = static_cast<WindowWhen>(sub & 1);
    tc->pulse = static_cast<PulseCondition>(sub);
    tc->negative = (code >> 32) & 1;
    tc->width_min = r->args[6] * fs;
    tc->width_max = r->args[7] * fs;
}

// The recording trigger's settings as the last REC_TRIGGER_SET gave them (recording.md, Section 7), kept as the scope's
// are: its generator trigger follows the tone and the offset Delta, and a reopened input gets it again.
struct RecTrigKeep {
    ScopeKeep k;          // k.set, k.s.scope.trigger (the trigger), k.tone and the tone's reference, as for the scope
    uint64_t min_gap;     // frames
    uint64_t generation;  // settings given so far; each setting, and each reopen of the input, counts one
};

// A demodulator's settings as the last LOCKIN_SET gave them, kept so that a generator reference follows its tone.""")

rep("""                TriggerConfig* tc = &s.scope.trigger;
                tc->type = static_cast<TriggerType>(type);
                tc->channel = static_cast<uint32_t>(r->iargs[1]);
                tc->slope = static_cast<TriggerSlope>(slope);
                tc->level = r->args[2];
                tc->hysteresis = r->args[3] > 0.0 ? r->args[3] : 0.0;
                if (r->args[3] < 0.0) DETAIL("clipped: hysteresis %g -> 0 FS (0 or more)", r->args[3]);
                tc->low = r->args[6];
                tc->high = r->args[7];
                tc->window_when = static_cast<WindowWhen>(sub & 1);
                tc->pulse = static_cast<PulseCondition>(sub);
                tc->negative = negative;
                tc->width_min = r->args[6] * fs_in;
                tc->width_max = r->args[7] * fs_in;
                s.max_points""",
"""                TriggerConfig* tc = &s.scope.trigger;
                trigger_from_command(r, fs_in, tc);
                if (r->args[3] < 0.0) DETAIL("clipped: hysteresis %g -> 0 FS (0 or more)", r->args[3]);
                s.max_points""")

# the scope's handler still names `negative`, now unused: drop it from the unpacking
rep("""                const uint32_t sub = (code >> 24) & 0xFF, negative = (code >> 32) & 1;
                if (span < 2 || span > max_trace) {""",
"""                const uint32_t sub = (code >> 24) & 0xFF;
                if (span < 2 || span > max_trace) {""")

# the new commands, after the scope's
rep("""                scope.set = true;
                scope.s = s;
                r->results[0] = static_cast<double>(span);
                reply(r, 0, text);
                break;
            }
""", """                scope.set = true;
                scope.s = s;
                r->results[0] = static_cast<double>(span);
                reply(r, 0, text);
                break;
            }
            case CMD_REC_TRIGGER_SET: {  // the recording trigger (recording.md, Section 7; interfaces.md, 15.6)
                if (!live_ready || !live.rectrig_ready) {
                    fail(r, &status, 1, "no input stream");
                    break;
                }
                const uint64_t code = static_cast<uint64_t>(r->iargs[0]);
                const uint32_t type = code & 0xFF, slope = (code >> 8) & 0xFF, sub = (code >> 24) & 0xFF;
                if (type > TRIG_GENERATOR || slope > SLOPE_EITHER || sub > PULSE_OUTSIDE) {
                    DETAIL("requested: trigger type %u (0 to %u), slope %u (0 to %u), condition %u (0 to %u)", type,
                           static_cast<unsigned>(TRIG_GENERATOR), slope, static_cast<unsigned>(SLOPE_EITHER), sub,
                           static_cast<unsigned>(PULSE_OUTSIDE));
                    fail(r, &status, 3, "trigger kind out of range");
                    break;
                }
                if (static_cast<uint64_t>(r->iargs[1]) >= live.channels) {
                    DETAIL("requested: trigger channel %lld (from 0); the input stream has %u channels",
                           static_cast<long long>(r->iargs[1]), live.channels);
                    fail(r, &status, 3, "trigger channel not in input");
                    break;
                }
                const double gap_s = r->args[0] > 0.0 ? r->args[0] : kRecTrigMinGapS;
                if (!std::isfinite(gap_s) || gap_s > 1.0) {
                    DETAIL("requested: minimum gap %g s; allowed: up to 1 s (0 or less: %g s)", r->args[0],
                           kRecTrigMinGapS);
                    fail(r, &status, 3, "minimum gap out of range");
                    break;
                }
                TriggerConfig tc = {};
                trigger_from_command(r, fs_in, &tc);
                if (r->args[3] < 0.0) DETAIL("clipped: hysteresis %g -> 0 FS (0 or more)", r->args[3]);
                const char* text = "recording trigger set";
                rectrig.k.tone = static_cast<uint32_t>(r->iargs[3] & 0xFF);
                if (type == TRIG_GENERATOR) {  // the phase in 1/65536 of a cycle, as for the scope
                    tc.ref_phase = static_cast<uint64_t>((r->iargs[3] >> 8) & 0xFFFF) << 48;
                    if (!fill_generator_reference(queue, rectrig.k.tone, delta, &tc, &rectrig.k))
                        text = "set; trigger tone silent";
                }
                const uint64_t gap = std::max<uint64_t>(1, frames_of(gap_s, fs_in));
                if (!live_set_rec_trigger(&live, &tc, gap, rectrig.generation + 1)) {
                    fail(r, &status, 3, "recording trigger not set");
                    break;
                }
                ++rectrig.generation;
                rectrig.k.set = true;
                rectrig.k.s.scope.trigger = tc;
                rectrig.min_gap = gap;
                r->results[0] = static_cast<double>(rectrig.generation);
                r->results[1] = static_cast<double>(gap);
                reply(r, 0, text);
                break;
            }
            case CMD_REC_TRIGGER_OFF:
                rectrig.k.set = false;
                if (live_ready) live_rec_trigger_off(&live);
                reply(r, 0, "recording trigger off");
                break;
""")

# keep: declared beside the scope's
rep("""    ScopeKeep scope = {};
""", """    ScopeKeep scope = {};
    RecTrigKeep rectrig = {};  // the recording trigger (recording.md, Section 7)
""")

# live_attach: the slot, and the trigger as it was set
rep("""        filter_reattach();
        return true;
    };""",
"""        if (!live_rec_trigger_init(&live, kRecTriggerSlot))  // the recording trigger (recording.md, Section 7)
            std::printf("recording trigger could not be set up\\n");
        else if (rectrig.k.set && rectrig.k.s.scope.trigger.channel < live.channels) {
            if (rectrig.k.s.scope.trigger.type == TRIG_GENERATOR)
                fill_generator_reference(queue, rectrig.k.tone, delta, &rectrig.k.s.scope.trigger, &rectrig.k);
            live_set_rec_trigger(&live, &rectrig.k.s.scope.trigger, rectrig.min_gap, ++rectrig.generation);
        }
        filter_reattach();
        return true;
    };""")

# reopen of the pair: the generator trigger's reference is read again
rep("""        if (scope.set && scope.s.scope.trigger.type == TRIG_GENERATOR) scope.tone_step = ~0ull;
        render_close();""",
"""        if (scope.set && scope.s.scope.trigger.type == TRIG_GENERATOR) scope.tone_step = ~0ull;
        if (rectrig.k.set && rectrig.k.s.scope.trigger.type == TRIG_GENERATOR) rectrig.k.tone_step = ~0ull;
        render_close();""")

# a new offset Delta
rep("""                if (live_ready && scope.set && scope.s.scope.trigger.type == TRIG_GENERATOR) {
                    fill_generator_reference(queue, scope.tone, delta, &scope.s.scope.trigger, &scope);
                    live_set_scope(&live, &scope.s);
                }
                reply(r, 0, "offset set");""",
"""                if (live_ready && scope.set && scope.s.scope.trigger.type == TRIG_GENERATOR) {
                    fill_generator_reference(queue, scope.tone, delta, &scope.s.scope.trigger, &scope);
                    live_set_scope(&live, &scope.s);
                }
                if (live_ready && rectrig.k.set && rectrig.k.s.scope.trigger.type == TRIG_GENERATOR) {
                    fill_generator_reference(queue, rectrig.k.tone, delta, &rectrig.k.s.scope.trigger, &rectrig.k);
                    live_rec_trigger_reconfigure(&live, &rectrig.k.s.scope.trigger);
                }
                reply(r, 0, "offset set");""")

# the main loop: the generator trigger follows its tone
rep("""            if (scope.set && scope.s.scope.trigger.type == TRIG_GENERATOR) {
                uint64_t i0 = 0, p0 = 0, st = 0;
                if (queue == nullptr || !gen_commands_tone_reference(queue, scope.tone, &i0, &p0, &st)) st = 0;
                if (st != scope.tone_step || (st != 0 && (i0 != scope.tone_index0 || p0 != scope.tone_phase0))) {
                    fill_generator_reference(queue, scope.tone, delta, &scope.s.scope.trigger, &scope);
                    live_set_scope(&live, &scope.s);
                }
            }""",
"""            if (scope.set && scope.s.scope.trigger.type == TRIG_GENERATOR) {
                uint64_t i0 = 0, p0 = 0, st = 0;
                if (queue == nullptr || !gen_commands_tone_reference(queue, scope.tone, &i0, &p0, &st)) st = 0;
                if (st != scope.tone_step || (st != 0 && (i0 != scope.tone_index0 || p0 != scope.tone_phase0))) {
                    fill_generator_reference(queue, scope.tone, delta, &scope.s.scope.trigger, &scope);
                    live_set_scope(&live, &scope.s);
                }
            }
            if (rectrig.k.set && rectrig.k.s.scope.trigger.type == TRIG_GENERATOR) {  // the recording trigger's too
                ScopeKeep& k = rectrig.k;
                uint64_t i0 = 0, p0 = 0, st = 0;
                if (queue == nullptr || !gen_commands_tone_reference(queue, k.tone, &i0, &p0, &st)) st = 0;
                if (st != k.tone_step || (st != 0 && (i0 != k.tone_index0 || p0 != k.tone_phase0))) {
                    fill_generator_reference(queue, k.tone, delta, &k.s.scope.trigger, &k);
                    live_rec_trigger_reconfigure(&live, &k.s.scope.trigger);
                }
            }""")
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
