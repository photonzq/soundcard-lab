"""The lock-in's phase offsets on the knob dialog (the user's request: the same entry panel as the frequencies and the
levels), each step turning a running demodulator's phase at once: knob.js (a quantity that wraps, the degree sign),
lockin.html and lockin.js (the buttons and the two targets), the gateway's page messages phase and fast_phase
(gateway/src/lockin.cpp), and the engine's command 78, LOCKIN_PHASE (command_ring.h, engine_main.cpp, lockin.h and .cpp
for the bank, feedback.h and .cpp for the fast demodulators). Run from the repository's root; each passage must be
found exactly once."""
from pathlib import Path


def edit(path, pairs):
    p = Path(path)
    t = p.read_text(encoding="utf-8")
    for old, new in pairs:
        assert t.count(old) == 1, (path, old[:90])
        t = t.replace(old, new)
    p.write_text(t, encoding="utf-8")


# ---- knob.js: a quantity that wraps (a phase) ---------------------------------------------------------------------
edit("frontend/web/knob.js", [
    ("""// A frequency or a level stepped digit by digit, as with a knob (notes/framework/interfaces.md, Section 8.8): a small
// button beside the field opens this dialog, which shows the field's value digit by digit in the field's unit (down to
// 1 mHz for a frequency, 0.01 dB for a level in dB, 1 uV for a level in volts). A digit is""",
     """// A frequency, a level or a phase stepped digit by digit, as with a knob (notes/framework/interfaces.md, Section 8.8):
// a small button beside the field opens this dialog, which shows the field's value digit by digit in the field's unit
// (down to 1 mHz for a frequency, 0.01 dB for a level in dB, 1 uV for a level in volts, 0.001 degree for a phase, which
// goes round at its bounds instead of stopping there). A digit is"""),
    ("""    const lo = () => Math.ceil(inForm(cfg.min()) * scale() - 1e-6);
    const hi = () => Math.floor(inForm(cfg.max()) * scale() + 1e-6);
    function count() {
        const v = inForm(parseFloat(cfg.input.value));
        const n = Number.isFinite(v) ? Math.round(v * scale()) : lo();
        return Math.min(Math.max(n, lo()), hi());
    }""",
     """    const lo = () => Math.ceil(inForm(cfg.min()) * scale() - 1e-6);
    const hi = () => Math.floor(inForm(cfg.max()) * scale() + 1e-6);
    // A quantity that goes round (cfg.wrap, a phase from -180 to 180 degrees): a whole number taken into (lo, hi] by
    // whole turns of hi - lo, so that 180.001 degrees reads -179.999 and -180 reads 180.
    const wrapped = n => { const turn = hi() - lo(); return hi() - (((hi() - n) % turn) + turn) % turn; };
    function count() {
        const v = inForm(parseFloat(cfg.input.value));
        const n = Number.isFinite(v) ? Math.round(v * scale()) : lo();
        return cfg.wrap ? wrapped(n) : Math.min(Math.max(n, lo()), hi());
    }"""),
    ("""        return `${p >= 0 ? 10 ** p : (10 ** p).toFixed(-p)} ${u}`;""",
     """        return `${p >= 0 ? 10 ** p : (10 ** p).toFixed(-p)}${u === "°" ? "" : " "}${u}`;  // 0.001°, as written"""),
    ("""        let n = n0 + sign * 10 ** (place + decimals());
        limitNote = "";
        if (n > hi()) {""",
     """        let n = n0 + sign * 10 ** (place + decimals());
        limitNote = "";
        if (cfg.wrap) {
            n = wrapped(n);  // a phase goes round: no bound to stop at
        } else if (n > hi()) {"""),
    ("""    // decimals (the finest digit: 3 for 1 mHz, 2 for 0.01 dB, 6 for 1 uV), unit (text, or a function giving it), apply
    // (value) (the page's: send, retune or leave pending), status () (the line under the digits: what a step does now)}.""",
     """    // decimals (the finest digit: 3 for 1 mHz, 2 for 0.01 dB, 6 for 1 uV), unit (text, or a function giving it), apply
    // (value) (the page's: send, retune or leave pending), status () (the line under the digits: what a step does now),
    // wrap (true: a step past one bound goes on from the other, as a phase does)}."""),
])

# ---- the Lock-in page --------------------------------------------------------------------------------------------
edit("frontend/web/lockin.html", [
    ('<input id="li-phase" type="number" step="any" value="0">',
     '<span class="knob-field"><input id="li-phase" type="number" step="any" value="0"><button type="button" '
     'class="knob-open" id="li-phase-knob" aria-label="Step the phase digit by digit" title="Step the phase digit by '
     'digit">±</button></span>'),
    ('<input id="li-f-phase" type="number" step="any" value="0">',
     '<span class="knob-field"><input id="li-f-phase" type="number" step="any" value="0"><button type="button" '
     'class="knob-open" id="li-f-phase-knob" aria-label="Step the phase digit by digit" title="Step the phase digit by '
     'digit">±</button></span>'),
])
edit("frontend/web/lockin.js", [
    ("""const retuneFast = Knob.throttle(m => send(m, "li-f-msg"), 50);
""",
     """const retuneFast = Knob.throttle(m => send(m, "li-f-msg"), 50);
const rephaseDemod = Knob.throttle(m => send(m, "li-msg"), 50);
const rephaseFast = Knob.throttle(m => send(m, "li-f-msg"), 50);
"""),
    ("""    pll: {
        title: () => `PLL ${pllIndex() + 1}: start frequency`, input: $("li-pf"), unit: "Hz", decimals: 3,""",
     """    // The phase offsets, to 0.001 degree, going round at -180 and 180 degrees: a step turns a demodulator that runs,
    // set by this gateway, with nothing else of its form waiting, at once (interfaces.md, Section 16.9), and otherwise
    // waits for the panel's Set, as typing does.
    phase: {
        title: () => `Demodulator ${demodIndex() + 1}: phase offset`, input: $("li-phase"), unit: "°", decimals: 3,
        min: () => -180, max: () => 180, wrap: true,
        live() {
            const j = demodIndex(), d = cfg && cfg.demods && cfg.demods[j];
            return !!(d && d.on && !engineOnly(j) && !formEdited("demod"));
        },
        apply(v) {
            if (this.live()) {
                rephaseDemod({type: "lockin", action: "phase", index: demodIndex(), phase_deg: v});
            } else {
                $("li-phase").dataset.edited = "1";
                showPending("demod");
            }
        },
        status() {
            return this.live() ? "Each step turns the demodulator's phase at once." : "Not applied: press Set demodulator.";
        },
    },
    fastPhase: {
        title: () => `Fast demodulator ${fbIndex() + 1}: phase offset`, input: $("li-f-phase"), unit: "°", decimals: 3,
        min: () => -180, max: () => 180, wrap: true,
        live() {
            const f = cfg && cfg.fast && cfg.fast[fbIndex()];
            return !!(f && f.on && !formEdited("fast"));
        },
        apply(v) {
            if (this.live()) {
                rephaseFast({type: "lockin", action: "fast_phase", index: fbIndex(), phase_deg: v});
            } else {
                $("li-f-phase").dataset.edited = "1";
                showPending("fast");
            }
        },
        status() {
            return this.live() ? "Each step turns the fast demodulator's phase at once."
                               : "Not applied: press Set fast demodulator.";
        },
    },
    pll: {
        title: () => `PLL ${pllIndex() + 1}: start frequency`, input: $("li-pf"), unit: "Hz", decimals: 3,"""),
    ("""$("li-pf-knob").addEventListener("click", () => Knob.open(KNOB_LI.pll, $("li-pf-knob")));
""",
     """$("li-pf-knob").addEventListener("click", () => Knob.open(KNOB_LI.pll, $("li-pf-knob")));
$("li-phase-knob").addEventListener("click", () => Knob.open(KNOB_LI.phase, $("li-phase-knob")));
$("li-f-phase-knob").addEventListener("click", () => Knob.open(KNOB_LI.fastPhase, $("li-f-phase-knob")));
"""),
])

# ---- the gateway: the page messages phase and fast_phase ------------------------------------------------------------
edit("gateway/src/lockin.cpp", [
    ("""    } else if (act == "ctl_set" || act == "ctl_off") {""",
     """    } else if ((act == "phase" && j >= 0 && j < kLockinDemods) || (act == "fast_phase" && j >= 0 && j < kLockinFast)) {
        // a phase offset set live (the phase knob; interfaces.md, Section 16.9): the filter's states turn with it and
        // nothing settles again; the settings stored are the phase asked for, taken to -180 to 180 degrees, so that the
        // state reports it and the page's field follows
        const bool fast = act == "fast_phase";
        const char* panel = fast ? "fast" : "demod";
        const char* what = fast ? "fast demodulator" : "demodulator";
        const double deg = mnum(m, "phase_deg", NAN);
        if (!std::isfinite(deg)) {
            say(panel, panel_text(what, j, "refused: no phase given; the settings in force stay"));
        } else {
            LockinArgs a = {};
            a.args[0] = deg * (kPi / 180.0);
            a.nargs = 1;
            a.iargs[0] = fast ? 1 : 0;
            a.niargs = 1;
            CmdResult r = send(CMD_LOCKIN_PHASE, j, &a);
            if (cmd_ok(&r)) {
                const double kept = std::remainder(deg, 360.0);
                yyjson_mut_val* d = cfg_rec(fast ? "fast" : "demods", j);
                if (d != nullptr) jset_num(G->store.doc, d, "phase_deg", kept);
                if (!fast) g_ap[j].on = false;  // a waiting Auto phase is cancelled: the offset is the user's now
                char buf[96];
                std::snprintf(buf, sizeof(buf), "phase offset set to %.3f°", kept);
                say(panel, panel_text(what, j, buf));
            } else {
                say(panel, panel_text(what, j, refused(r, true)));
            }
        }
    } else if (act == "ctl_set" || act == "ctl_off") {"""),
    ("""// statistics (command 65), retune or fast_retune with `freq_hz` for a demodulator's or a fast demodulator's fixed
// oscillator, retuned live (command 76; interfaces.md, Section 16.8).""",
     """// statistics (command 65), retune or fast_retune with `freq_hz` for a demodulator's or a fast demodulator's fixed
// oscillator, retuned live (command 76; interfaces.md, Section 16.8), phase or fast_phase with `phase_deg` for its
// phase offset, set live (command 78; Section 16.9)."""),
])

# ---- the engine: command 78 ----------------------------------------------------------------------------------------
edit("engine/src/command_ring.h", [
    ("""    CMD_GEN_REFERENCE = 77,
""",
     """    CMD_GEN_REFERENCE = 77,
    // A phase offset set live (Section 16.9): target the demodulator, iargs[0] 0 the bank's, 1 a fast one; args[0] the
    // phase offset (rad). The filter's states turn with it, so that the output does not settle again.
    CMD_LOCKIN_PHASE = 78,
"""),
])
edit("engine/apps/engine_main.cpp", [
    ("""    case CMD_LOCKIN_RETUNE: return "LOCKIN_RETUNE";
""",
     """    case CMD_LOCKIN_RETUNE: return "LOCKIN_RETUNE";
    case CMD_LOCKIN_PHASE: return "LOCKIN_PHASE";
"""),
    ("""            case CMD_FAST_SET:
            case CMD_FAST_OFF: {""",
     """            case CMD_LOCKIN_PHASE: {  // a phase offset set live (interfaces.md, Section 16.9)
                const uint32_t j = r->target;
                const double phase = r->args[0];
                if (r->iargs[0] == 1) {
                    const char* problem = fast_rephase(g_fast, j, phase);
                    if (problem) {
                        fail(r, &status, 3, problem);
                        break;
                    }
                    r->results[0] = g_fast->pending.cfg[j].phase_offset;
                    if (live_ready && live.lockin_on) live_lockin_snapshot(&live);
                    reply(r, 0, "phase set");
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
                const char* problem = lockin_set_phase(k, j, phase);
                if (problem) {
                    fail(r, &status, 3, problem);
                    break;
                }
                // a stream that starts again sets the demodulator with this offset
                lockin_keep[j].c.phase_offset = k->d[j].cfg.phase_offset;
                live_lockin_snapshot(&live);
                r->results[0] = k->d[j].cfg.phase_offset;
                reply(r, 0, "phase set");
                break;
            }
            case CMD_FAST_SET:
            case CMD_FAST_OFF: {"""),
])
edit("engine/src/lockin.h", [
    ("""// Auto phase's state for demodulator j:""",
     """// A phase offset set live (command 78; interfaces.md, Section 16.9): demodulator j's offset becomes `phase` (rad,
// taken to -pi to pi) at once, and the filter's states, the means, the latest output, the statistics' history and Auto
// phase's sums turn with it, so that the output goes on in the new phase without settling again. A waiting Auto phase
// is cancelled: the offset is the user's now. Returns null, or why it refused ("no such demodulator", "demodulator is
// off", "phase offset is not a number"), changing nothing.
const char* lockin_set_phase(LockinBank* k, uint32_t j, double phase);
// Auto phase's state for demodulator j:"""),
])
edit("engine/src/lockin.cpp", [
    ("""LockinAutophase lockin_autophase_state(const LockinBank* k, uint32_t j, double* offset, double* left_s) {""",
     """const char* lockin_set_phase(LockinBank* k, uint32_t j, double phase) {
    if (j >= kMaxDemods) return "no such demodulator";
    Demodulator* d = &k->d[j];
    if (!d->enabled) return "demodulator is off";
    if (!std::isfinite(phase)) return "phase offset is not a number";
    turn_demod(d, std::remainder(phase - d->cfg.phase_offset, 2.0 * kPi));
    d->cfg.phase_offset = std::remainder(phase, 2.0 * kPi);  // the value asked for, not the old one plus the turn
    d->offset_phase = (d->cfg.ref == REF_PLL ? 0 : kQuarter) - phase_of_rad(d->cfg.phase_offset);
    d->ap_state = LOCKIN_AP_NONE;
    return nullptr;
}

LockinAutophase lockin_autophase_state(const LockinBank* k, uint32_t j, double* offset, double* left_s) {"""),
])
edit("engine/src/feedback.h", [
    ("""    bool retune[kFastDemods];  // the last change of cfg[j] was a retune (fast_retune), not a Set
};""",
     """    bool retune[kFastDemods];  // the last change of cfg[j] was a retune (fast_retune), not a Set
    bool rephase[kFastDemods];  // its phase offset was set live (fast_rephase) since the last Set
};"""),
    ("""void fast_set_delta(FastLockin* f, double delta);""",
     """// Command thread: set fast demodulator j's phase offset live to `phase` (rad, taken to -pi to pi; command 78;
// interfaces.md, Section 16.9). The capture thread takes it at its next packet: the section's states and the one-period
// mean's history turn with it, so that the output goes on in the new phase and stays valid. A retune and a new phase
// before the same packet are both taken live. Returns null, or why it refused: j not on, or the phase not a number.
const char* fast_rephase(FastLockin* f, uint32_t j, double phase);
void fast_set_delta(FastLockin* f, double delta);"""),
])
edit("engine/src/feedback.cpp", [
    ("""        f->pending.cfg[j].on = true;
        f->pending.retune[j] = false;
    });""",
     """        f->pending.cfg[j].on = true;
        f->pending.retune[j] = false;
        f->pending.rephase[j] = false;
    });"""),
    ("""void fast_off(FastLockin* f, uint32_t j) {""",
     """const char* fast_rephase(FastLockin* f, uint32_t j, double phase) {
    if (j >= kFastDemods) return "no such fast demodulator";
    if (!f->pending.cfg[j].on) return "fast demodulator is off";  // the command thread is the pending's only writer
    if (!std::isfinite(phase)) return "phase offset is not a number";
    const double p = std::remainder(phase, 2.0 * kPi);
    seq_write(&f->cfg_seq, [&] {
        f->pending.cfg[j].phase_offset = p;
        f->pending.rephase[j] = true;
    });
    return nullptr;
}

void fast_off(FastLockin* f, uint32_t j) {"""),
    ("""static void fast_take_settings(FastLockin* f) {""",
     """// A new phase offset taken live (fast_rephase): the section's states and the one-period mean's history and running sum
// turned by the change, as the lock-in bank turns its own (lockin_set_phase), so that the output goes on in the new
// phase without settling again.
static void fast_turn(FastLockin* f, uint32_t j, double phase) {
    const double extra = phase - f->cfg[j].phase_offset;
    const double c = std::cos(extra), s = std::sin(extra);
    auto rotate = [&](double* re, double* im) {
        const double r = *re, i = *im;
        *re = r * c + i * s;
        *im = i * c - r * s;
    };
    for (uint32_t p = 0; p < 2; ++p) rotate(&f->sr[j][p], &f->si[j][p]);
    if (f->mbuf != nullptr) {
        double* b = f->mbuf + 2 * static_cast<size_t>(j) * f->mcap;
        for (uint64_t q = 0; q < f->mcap; ++q) rotate(&b[2 * q], &b[2 * q + 1]);
    }
    rotate(&f->msum_r[j], &f->msum_i[j]);
    f->cfg[j].phase_offset = phase;
    f->offset_phase[j] = kQuarter - phase_of_rad(phase);
    nco_rotator_reset(&f->nco[j]);
}

static void fast_take_settings(FastLockin* f) {"""),
    ("""        const bool only_freq = n.on && o.on && n.input == o.input && n.ref == o.ref && n.tone == o.tone &&
                               n.harmonic == o.harmonic && n.phase_offset == o.phase_offset && n.poles == o.poles &&
                               n.tau == o.tau;
        if (got.retune[j] && only_freq) {
            // a retune: the phase accumulator, the section and the mean go on; the step changes from this frame on
            f->cfg[j].freq = n.freq;
            f->osc_step[j] = nco_step(n.freq, f->fs);
            f->frames_since_set[j] = 0;  // not valid until the section has settled at the new frequency
            continue;
        }""",
     """        // a retune and a new phase are taken live, alone or together, the other settings as they were
        const bool rest_same = n.on && o.on && n.input == o.input && n.ref == o.ref && n.tone == o.tone &&
                               n.harmonic == o.harmonic && n.poles == o.poles && n.tau == o.tau;
        const bool freq_live = n.freq == o.freq || got.retune[j];
        const bool phase_live = n.phase_offset == o.phase_offset || got.rephase[j];
        if (rest_same && freq_live && phase_live) {
            if (n.freq != o.freq) {
                // a retune: the phase accumulator, the section and the mean go on; the step changes from this frame on
                f->cfg[j].freq = n.freq;
                f->osc_step[j] = nco_step(n.freq, f->fs);
                f->frames_since_set[j] = 0;  // not valid until the section has settled at the new frequency
            }
            if (n.phase_offset != o.phase_offset) fast_turn(f, j, n.phase_offset);
            continue;
        }"""),
])
print("ok")
