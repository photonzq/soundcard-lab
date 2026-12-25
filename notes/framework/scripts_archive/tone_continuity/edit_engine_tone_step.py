"""One-off edit of the engine for plan Section 154, case B2, as the user chose it: a knob's step of a playing tone's
frequency keeps the phase running instead of cross-fading into the tone's phase from output frame 0.

- `TONE_SET` (code 20) takes `iargs[1]` bit 0 as the mark of such a step (engine/apps/engine_main.cpp); 0 from every
  client that does not set it, since both clients zero the arguments they do not send.
- `tone_set` (engine/src/gen_commands.cpp) retunes a marked step with `gen_retune_now` at the block's first frame and
  leaves the phase last set as it was; a level or channel change in the same command cross-fades at the running
  phase; several commands for one tone in one batch keep the mark when the later ones keep the frequency and phase.
- `gen_retune_now` (engine/src/generator.h, generator.cpp): the retune at once, a change already reached made the
  tone's own first, one still waiting beyond the frame replaced.
- `GEN_REFERENCE` (code 77) kind 4: a tone's reference with its phase counted from output frame 0, p(n0) - n0 * step
  (Section 154, Eq. 542), in the layout of kind 3.
- The opening comment of engine/src/gen_commands.h says what a tone's change does now (Section 154.2 found it stale).

Argument: the repository root (the Drive checkout or a copy of it).
"""
import sys
from pathlib import Path

EDITS = {
    "engine/src/gen_commands.h": [
        ("""// Tones (codes 20 and 21) work through the generator's own interface: a new tone starts with a ramp; a frequency change
// is the phase-continuous retune; an amplitude or channel change cross-fades the old tone's ramp-out into a new tone's
// ramp-in at the same frequency and phase, so that the output never steps; a tone that is switched off ramps out.
""", """// Tones (codes 20 and 21) work through the generator's own interface: a new tone starts with a ramp; a change of its
// frequency or phase cross-fades into the tone at its phase counted from output frame 0 (interfaces.md, Section 8.6),
// except a change of frequency marked continuous, a knob's step, which is the phase-continuous retune
// (framework_plan.md, Section 154); an amplitude or channel change cross-fades the old tone's ramp-out into a new
// tone's ramp-in at the same frequency and phase, so that the output never steps; a tone switched off ramps out.
"""),
        ("""    uint32_t reserved;
""", """    uint32_t continuous;    // tones: 1 = a change of frequency keeps the phase running (framework_plan.md, Section 154)
"""),
    ],
    "engine/src/generator.h": [
        ("""bool gen_retune(Generator* g, int source, double freq_hz, double phase_jump_rad, uint64_t at_index);
""", """bool gen_retune(Generator* g, int source, double freq_hz, double phase_jump_rad, uint64_t at_index);
// The same at once, for a knob's step (framework_plan.md, Section 154): the frequency changes at at_index and the phase
// runs on; a change already reached by then is made the tone's own first, and one still waiting beyond at_index is
// replaced. Returns false for a source without a phase or an index before the tone's reference.
bool gen_retune_now(Generator* g, int source, double freq_hz, uint64_t at_index);
"""),
    ],
    "engine/src/generator.cpp": [
        ("""uint64_t gen_tone_phase(const Generator* g, int source, uint64_t n) { return tone_phase_at(&g->src[source].tone, n); }
""", """uint64_t gen_tone_phase(const Generator* g, int source, uint64_t n) { return tone_phase_at(&g->src[source].tone, n); }

bool gen_retune_now(Generator* g, int source, double freq_hz, uint64_t at_index) {
    if (source < 0 || static_cast<uint32_t>(source) >= g->n_sources) return false;
    Source* s = &g->src[source];
    if (s->kind != SRC_TONE && s->kind != SRC_WAVE && !(s->kind == SRC_TABLE && s->table_play != TABLE_NATIVE))
        return false;
    ToneState* t = &s->tone;
    if (t->pending && t->pending_index <= at_index) tone_fold(t, at_index);  // reached: the tone's own from now on
    if (at_index < t->index0) return false;
    t->pending = true;  // a change still waiting beyond at_index is replaced: this one comes first
    t->pending_index = at_index;
    t->pending_step = nco_step(freq_hz, g->sample_rate);
    t->pending_jump = 0;
    return true;
}
"""),
    ],
    "engine/src/gen_commands.cpp": [
        ("""                if (c->tone < kMaxTones) {
                    latest[c->tone].kind = c->kind;
""", """                if (c->tone < kMaxTones) {
                    // a knob's step stays continuous when a later command of the same batch keeps its frequency and
                    // phase, a change of level for instance (framework_plan.md, Section 154)
                    const bool keep = have[c->tone] && latest[c->tone].continuous != 0 &&
                                      c->freq_hz == latest[c->tone].freq_hz &&
                                      c->phase_rad == latest[c->tone].phase_rad;
                    latest[c->tone].continuous = c->kind == GC_TONE_SET && (c->continuous != 0 || keep) ? 1u : 0u;
                    latest[c->tone].kind = c->kind;
"""),
        ("""    } else if (c->freq_hz != q->freq[t] || c->phase_rad != q->phase[t]) {
""", """    } else if (c->continuous) {
        // A knob's step (framework_plan.md, Section 154, case B2): the phase runs on through the change of frequency,
        // with no cross-fade, and the tone stays a tone counted from frame 0, at the phase p(index) - index * step'
        // there (Eq. 542), which code 77 gives (kind 4). The phase in the command is not used, and the phase last set
        // stays the one later commands are compared with, so that a change of level that sends it again keeps the
        // phase as it runs. A change of level or outputs in the same command cross-fades at the running phase.
        if (c->freq_hz != q->freq[t]) {
            if (!gen_retune_now(g, s, c->freq_hz, index)) return;
            q->freq[t] = c->freq_hz;
        }
        if (c->amplitude != q->amplitude[t] || c->channel_mask != q->mask[t]) {
            const uint64_t phase = gen_tone_phase(g, s, index);
            const double rad = static_cast<double>(phase) * (2.0 * kPiD / kTwoTo64);
            const int n = gen_add_tone(g, c->channel_mask, c->freq_hz, c->amplitude, rad, index, UINT64_MAX,
                                       q->ramp_frames);
            if (n < 0) return;  // no free source: the level stays as it was
            tone_filter(q, g, n, t);
            g->src[s].stop_index = index;
            q->source[t] = n;
            q->amplitude[t] = c->amplitude;
            q->mask[t] = c->channel_mask;
        }
        return;
    } else if (c->freq_hz != q->freq[t] || c->phase_rad != q->phase[t]) {
"""),
    ],
    "engine/apps/engine_main.cpp": [
        ("""                    c.phase_rad = std::isfinite(r->args[2]) ? r->args[2] : 0.0;  // at output frame 0 (Section 8.6)
""", """                    c.phase_rad = std::isfinite(r->args[2]) ? r->args[2] : 0.0;  // at output frame 0 (Section 8.6)
                    // iargs[1] bit 0: a change of frequency with the phase running on, a knob's step; the phase in
                    // args[2] is then not used (framework_plan.md, Section 154)
                    c.continuous = (r->iargs[1] & 1) != 0 ? 1u : 0u;
"""),
        ("""                if (!((kind == 0 && which >= 0 && which < kMaxTones) ||
""", """                if (kind == 4) {  // a tone's phase at output frame 0 (framework_plan.md, Section 154, Eq. 542)
                    if (which < 0 || which >= static_cast<int64_t>(kMaxTones)) {
                        fail(r, &status, 2, "no such tone");
                        break;
                    }
                    uint64_t i0 = 0, p0 = 0, st = 0;
                    if (!gen_commands_tone_reference(queue, static_cast<uint32_t>(which), &i0, &p0, &st) || st == 0) {
                        fail(r, &status, 3, "no phase: not playing");
                        break;
                    }
                    const uint64_t origin = p0 - i0 * st;  // wrapping: the phase the tone has at frame 0
                    r->results[0] = static_cast<double>(i0);
                    r->results[1] = static_cast<double>(origin >> 32);
                    r->results[2] = static_cast<double>(origin & 0xffffffffull);
                    r->results[3] = static_cast<double>(st);
                    reply(r, 0, "phase at frame 0");
                    break;
                }
                if (!((kind == 0 && which >= 0 && which < kMaxTones) ||
"""),
    ],
}


def main():
    root = Path(sys.argv[1])
    for rel, edits in EDITS.items():
        path = root / rel
        raw = path.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        text = raw.replace("\r\n", "\n")
        for old, new in edits:
            if text.count(old) != 1:
                sys.exit(f"{rel}: the text to replace is there {text.count(old)} times: {old[:80]!r}")
            text = text.replace(old, new)
        long_lines = [i + 1 for i, line in enumerate(text.split("\n")) if len(line) > 120]
        if crlf:
            text = text.replace("\n", "\r\n")
        path.write_bytes(text.encode("utf-8"))
        print(rel, "edited; lines over 120 characters:", long_lines)


if __name__ == "__main__":
    main()
