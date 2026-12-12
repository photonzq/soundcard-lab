"""The engine's live retune of a fixed oscillator (the user's choice for the frequency knob: each step retunes the running
oscillator, phase-continuous, keeping the filter's state, as a bench lock-in does): command 76, LOCKIN_RETUNE.

- lockin.h/.cpp: a phase base osc_base for the fixed oscillator, P(n) = osc_base + osc_step n, and lockin_retune, which
  changes the step at the next frame and moves the base so that the phase goes on without a jump. The sections keep
  their state; the settled flag waits a settling time again; the statistics go on. A synchronous mean, whose length is
  a whole number of periods, starts again at its new length (and the bank's rate is chosen again).
- feedback.h/.cpp: fast_retune hands a new frequency over to the capture thread as a retune, not a Set: the oscillator's
  phase accumulator, the section and the one-period mean (whose length follows the step already) go on; the output is
  not valid until the section has settled again.
- command_ring.h, engine_main.cpp: command 76, target the demodulator, iargs[0] 0 the bank's demodulator, 1 a fast
  demodulator, args[0] the frequency (Hz); results[0] the frequency the oscillator plays (its 64-bit step), results[1]
  1 when the filter started again (a synchronous mean).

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


patch("engine/src/lockin.h", [
    ("""    uint64_t osc_step;
    uint64_t offset_phase;""",
     """    uint64_t osc_step;
    uint64_t osc_base;        // the fixed oscillator's phase at index 0: P(n) = osc_base + osc_step n (0 after a Set;
                              // a retune moves it so that the phase goes on without a jump)
    uint64_t offset_phase;"""),
    ("""// Why lockin_set_demod and lockin_set_pll would refuse a setting,""",
     """// Retune demodulator j's fixed oscillator to freq (Hz) from capture index `index` on (command 76, LOCKIN_RETUNE;
// interfaces.md, Section 16.8): the phase goes on without a jump, the first-order sections keep their state (the output
// moves to the new frequency's component as the filter follows), the settled flag waits a settling time again, and the
// statistics go on. A synchronous mean, a whole number of periods long, starts again at its new length (*restarted
// true), and the bank's output rate is chosen again. Returns null, or why it refused, changing nothing: j not a
// demodulator that is on, its reference not a fixed oscillator, or freq not above 0 and h freq not below fs / 2.
const char* lockin_retune(LockinBank* k, uint32_t j, double freq, uint64_t index, bool* restarted);
// Why lockin_set_demod and lockin_set_pll would refuse a setting,"""),
])

patch("engine/src/lockin.cpp", [
    ("""    case REF_OSCILLATOR: *P = d->osc_step * n; return true;""",
     """    case REF_OSCILLATOR: *P = d->osc_base + d->osc_step * n; return true;"""),
    ("""void lockin_demod_off(LockinBank* k, uint32_t j) {""",
     """const char* lockin_retune(LockinBank* k, uint32_t j, double freq, uint64_t index, bool* restarted) {
    if (restarted) *restarted = false;
    if (j >= kMaxDemods) return "no such demodulator";
    Demodulator* d = &k->d[j];
    if (!d->enabled) return "demodulator is off";
    if (d->cfg.ref != REF_OSCILLATOR) return "reference is not an oscillator";
    if (!(freq > 0.0)) return "oscillator Hz must be above 0";
    if (!(freq * d->cfg.harmonic < 0.5 * k->fs)) return "h times Hz must be below fs/2";
    const uint64_t step = nco_step(freq, k->fs);
    // the phase at `index` is kept: base' + step' index = base + step index (64-bit, wrapping)
    d->osc_base += (d->osc_step - step) * index;
    d->osc_step = step;
    d->cfg.freq = freq;
    d->ref_hz = ref_hz(k, d);
    if (d->cfg.poles == 0) {  // the mean's length is a whole number of the new periods: it starts again at it
        const uint64_t L = static_cast<uint64_t>(std::llround(d->cfg.sync_periods * k->fs / d->ref_hz));
        double* b = static_cast<double*>(std::calloc(2 * static_cast<size_t>(L < 2 ? 2 : L), sizeof(double)));
        if (!b) return "no memory for the mean";
        std::free(d->sbuf);
        d->sbuf = b;
        d->L = L < 2 ? 2 : L;
        choose_D(k);
        reset_demod(d, index);
        if (restarted) *restarted = true;
    } else {
        d->reset_index = index;  // the settled flag waits a settling time from here; nothing else starts again
    }
    return nullptr;
}

void lockin_demod_off(LockinBank* k, uint32_t j) {"""),
])

patch("engine/src/feedback.h", [
    ("""struct FastPending {  // the settings handed over in one piece
    FastConfig cfg[kFastDemods];
    double delta;
};""",
     """struct FastPending {  // the settings handed over in one piece
    FastConfig cfg[kFastDemods];
    double delta;
    bool retune[kFastDemods];  // the last change of cfg[j] was a retune (fast_retune), not a Set
};"""),
    ("""void fast_off(FastLockin* f, uint32_t j);""",
     """void fast_off(FastLockin* f, uint32_t j);
// Command thread: retune fast demodulator j's fixed oscillator to freq (Hz) (command 76; interfaces.md, Section 16.8).
// The capture thread takes it at its next packet as a retune: the oscillator's phase goes on, the section and the
// one-period mean keep their state (the mean's length follows the new frequency), and the output is not valid until
// the section has settled again. Returns null, or why it refused: j not on, not on a fixed oscillator, or the
// frequency out of range (fast_problem's reasons).
const char* fast_retune(FastLockin* f, uint32_t j, double freq);"""),
])

patch("engine/src/feedback.cpp", [
    ("""    seq_write(&f->cfg_seq, [&] {
        f->pending.cfg[j] = *c;
        f->pending.cfg[j].on = true;
    });
    return true;
}""",
     """    seq_write(&f->cfg_seq, [&] {
        f->pending.cfg[j] = *c;
        f->pending.cfg[j].on = true;
        f->pending.retune[j] = false;
    });
    return true;
}

const char* fast_retune(FastLockin* f, uint32_t j, double freq) {
    if (j >= kFastDemods) return "no such fast demodulator";
    FastConfig c = f->pending.cfg[j];  // the command thread is the only writer of the pending settings
    if (!c.on) return "fast demodulator is off";
    if (c.ref != FAST_OSCILLATOR) return "reference is not an oscillator";
    c.freq = freq;
    if (const char* problem = fast_problem(f, j, &c)) return problem;
    seq_write(&f->cfg_seq, [&] {
        f->pending.cfg[j].freq = freq;
        f->pending.retune[j] = true;
    });
    return nullptr;
}"""),
    ("""        if (!changed) continue;
        f->cfg[j] = n;
        f->osc_phase[j] = 0;""",
     """        if (!changed) continue;
        const bool only_freq = n.on && o.on && n.input == o.input && n.ref == o.ref && n.tone == o.tone &&
                               n.harmonic == o.harmonic && n.phase_offset == o.phase_offset && n.poles == o.poles &&
                               n.tau == o.tau;
        if (got.retune[j] && only_freq) {
            // a retune: the phase accumulator, the section and the mean go on; the step changes from this frame on
            f->cfg[j].freq = n.freq;
            f->osc_step[j] = nco_step(n.freq, f->fs);
            f->frames_since_set[j] = 0;  // not valid until the section has settled at the new frequency
            continue;
        }
        f->cfg[j] = n;
        f->osc_phase[j] = 0;"""),
])

patch("engine/src/command_ring.h", [
    ("""    CMD_PLL_SET = 54,
    CMD_PLL_OFF = 55,""",
     """    CMD_PLL_SET = 54,
    CMD_PLL_OFF = 55,
    // A fixed oscillator retuned live (Section 16.8): target the demodulator, iargs[0] 0 the bank's, 1 a fast one;
    // args[0] the frequency (Hz). The phase goes on and the filter keeps its state (a synchronous mean starts again).
    CMD_LOCKIN_RETUNE = 76,"""),
])

patch("engine/apps/engine_main.cpp", [
    ("""    case CMD_LOCKIN_RESET: return "LOCKIN_RESET";""",
     """    case CMD_LOCKIN_RESET: return "LOCKIN_RESET";
    case CMD_LOCKIN_RETUNE: return "LOCKIN_RETUNE";"""),
    ("""            case CMD_FAST_SET:
            case CMD_FAST_OFF: {""",
     """            case CMD_LOCKIN_RETUNE: {  // a fixed oscillator retuned live (interfaces.md, Section 16.8)
                const uint32_t j = r->target;
                const double freq = r->args[0];
                if (r->iargs[0] == 1) {
                    const char* problem = fast_retune(g_fast, j, freq);
                    if (problem) {
                        DETAIL("requested: fast demodulator %u retuned to %g Hz; half the sample rate is %g Hz", j, freq,
                               0.5 * g_fast->fs);
                        fail(r, &status, 3, problem);
                        break;
                    }
                    r->results[0] = static_cast<double>(nco_step(freq, g_fast->fs)) / kTwoTo64 * g_fast->fs;
                    r->results[1] = 0.0;
                    if (live_ready && live.lockin_on) live_lockin_snapshot(&live);
                    reply(r, 0, "retuned");
                    break;
                }
                if (r->iargs[0] != 0) {
                    fail(r, &status, 2, "kind must be 0 bank or 1 fast");
                    break;
                }
                if (!live_ready || !live.lockin_on) {
                    fail(r, &status, 1, "no lock-in");
                    break;
                }
                LockinBank* k = live_lockin(&live);
                bool restarted = false;
                const char* problem = lockin_retune(k, j, freq, k->next_index, &restarted);
                if (problem) {
                    DETAIL("requested: demodulator %u retuned to %g Hz; half the sample rate is %g Hz", j, freq,
                           0.5 * k->fs);
                    fail(r, &status, 3, problem);
                    break;
                }
                lockin_keep[j].c.freq = freq;  // a stream that starts again sets the demodulator at its new frequency
                if (restarted) lockin_stream_follow(&host, &live, &lockin_stream_rate);
                live_lockin_snapshot(&live);
                r->results[0] = static_cast<double>(k->d[j].osc_step) / kTwoTo64 * k->fs;
                r->results[1] = restarted ? 1.0 : 0.0;
                reply(r, 0, restarted ? "retuned, mean started again" : "retuned");
                break;
            }
            case CMD_FAST_SET:
            case CMD_FAST_OFF: {"""),
])
