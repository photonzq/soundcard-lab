"""Engine refusals name the setting at fault (usability review, Section 2, open item): the lock-in demodulator, the
PLL, the fast demodulators and the controller each get a problem function that the validator itself uses, so the check
and its message cannot drift apart; the scope, spectrum and cross-spectrum refusals in engine_main.cpp are split by
cause. Argument: the repository root."""
import sys

root = sys.argv[1]


def patch(rel, reps):
    path = f"{root}/{rel}"
    s = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in reps:
        old = old.replace("\n", nl)
        new = new.replace("\n", nl)
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", rel)


patch("engine/src/lockin.h", [
    ('''bool lockin_set_demod(LockinBank* k, uint32_t j, const DemodConfig* c, double* enbw, double* settle);''',
     '''bool lockin_set_demod(LockinBank* k, uint32_t j, const DemodConfig* c, double* enbw, double* settle);
// Why lockin_set_demod and lockin_set_pll would refuse a setting, naming the setting at fault; null when they accept it.
// The setters use these checks themselves.
const char* lockin_demod_problem(const LockinBank* k, uint32_t j, const DemodConfig* c);
const char* lockin_pll_problem(const LockinBank* k, uint32_t p, const PllConfig* c);'''),
])

patch("engine/src/lockin.cpp", [
    ('''bool lockin_set_demod(LockinBank* k, uint32_t j, const DemodConfig* c, double* enbw, double* settle) {
    if (j >= kMaxDemods || c->a >= k->channels || (c->input == LI_DIFFERENCE && (c->b >= k->channels || c->b == c->a)) ||
        c->harmonic == 0 || c->poles > 4 || (c->poles > 0 && !(c->tau > 0.0)) || c->ref > REF_PLL ||
        (c->ref == REF_PLL && c->pll >= kMaxPlls) || (c->ref == REF_OSCILLATOR && !(c->freq > 0.0)) ||
        (c->ratio_to >= 0 && (static_cast<uint32_t>(c->ratio_to) >= kMaxDemods || static_cast<uint32_t>(c->ratio_to) == j)))
        return false;''',
     '''const char* lockin_demod_problem(const LockinBank* k, uint32_t j, const DemodConfig* c) {
    if (j >= kMaxDemods) return "no such demodulator";
    if (c->a >= k->channels) return "channel A is not an input channel of the stream";
    if (c->input == LI_DIFFERENCE && c->b >= k->channels) return "channel B is not an input channel of the stream";
    if (c->input == LI_DIFFERENCE && c->b == c->a) return "channels A and B are the same";
    if (c->harmonic == 0) return "the harmonic must be 1 or more";
    if (c->poles > 4) return "the filter must have 0 to 4 poles";
    if (c->poles > 0 && !(c->tau > 0.0)) return "the time constant must be above 0";
    if (c->ref > REF_PLL) return "the reference kind is out of range";
    if (c->ref == REF_PLL && c->pll >= kMaxPlls) return "no such PLL for the reference";
    if (c->ref == REF_OSCILLATOR && !(c->freq > 0.0)) return "the oscillator frequency must be above 0";
    if (c->ratio_to >= 0 && static_cast<uint32_t>(c->ratio_to) == j) return "a demodulator cannot be a ratio to itself";
    if (c->ratio_to >= 0 && static_cast<uint32_t>(c->ratio_to) >= kMaxDemods) return "no such demodulator for the ratio";
    return nullptr;
}

const char* lockin_pll_problem(const LockinBank* k, uint32_t p, const PllConfig* c) {
    if (p >= kMaxPlls) return "no such PLL";
    if (c->channel >= k->channels) return "the channel is not an input channel of the stream";
    if (!(c->bandwidth > 0.0)) return "the loop bandwidth must be above 0";
    return nullptr;
}

bool lockin_set_demod(LockinBank* k, uint32_t j, const DemodConfig* c, double* enbw, double* settle) {
    if (lockin_demod_problem(k, j, c)) return false;'''),
    ('''    if (p >= kMaxPlls || c->channel >= k->channels || !(c->bandwidth > 0.0)) return false;
    pll_init(&k->pll[p], c, k->fs);''',
     '''    if (lockin_pll_problem(k, p, c)) return false;
    pll_init(&k->pll[p], c, k->fs);'''),
])

patch("engine/src/feedback.h", [
    ('''bool fast_set(FastLockin* f, uint32_t j, const FastConfig* c);''',
     '''bool fast_set(FastLockin* f, uint32_t j, const FastConfig* c);
// Why fast_set would refuse a setting, naming the setting at fault; null when it accepts it (fast_set uses this).
const char* fast_problem(const FastLockin* f, uint32_t j, const FastConfig* c);'''),
    ('''bool ctl_set(Controller* c, const CtlConfig* cfg);''',
     '''bool ctl_set(Controller* c, const CtlConfig* cfg);
// Why ctl_set would refuse a setting, naming the setting at fault; null when it accepts it (ctl_set uses this).
const char* ctl_problem(const Controller* c, const CtlConfig* cfg);'''),
])

patch("engine/src/feedback.cpp", [
    ('''bool fast_set(FastLockin* f, uint32_t j, const FastConfig* c) {
    if (j >= kFastDemods || c->poles < 1 || c->poles > 2 || !(c->tau > 0.0) || c->harmonic < 1 ||
        c->ref > FAST_GENERATOR || c->tone >= kMaxTones || !std::isfinite(c->phase_offset) ||
        (c->ref == FAST_OSCILLATOR && !(c->freq > 0.0 && c->freq * c->harmonic < 0.5 * f->fs)))
        return false;''',
     '''const char* fast_problem(const FastLockin* f, uint32_t j, const FastConfig* c) {
    if (j >= kFastDemods) return "no such fast demodulator";
    if (c->poles < 1 || c->poles > 2) return "the fast filter must have 1 or 2 poles";
    if (!(c->tau > 0.0)) return "the time constant must be above 0";
    if (c->harmonic < 1) return "the harmonic must be 1 or more";
    if (c->ref > FAST_GENERATOR) return "the reference kind is out of range";
    if (c->tone >= kMaxTones) return "no such tone (tones 1 to 4)";
    if (!std::isfinite(c->phase_offset)) return "the phase offset is not a number";
    if (c->ref == FAST_OSCILLATOR && !(c->freq > 0.0 && c->freq * c->harmonic < 0.5 * f->fs))
        return "the oscillator frequency times the harmonic must lie above 0 and below half the sample rate";
    return nullptr;
}

bool fast_set(FastLockin* f, uint32_t j, const FastConfig* c) {
    if (fast_problem(f, j, c)) return false;'''),
    ('''bool ctl_set(Controller* c, const CtlConfig* cfg) {
    if (cfg->demod >= kFastDemods || cfg->quantity > CTL_PHASE || cfg->actuator > ACT_FREQUENCY ||
        cfg->tone >= kMaxTones || !std::isfinite(cfg->setpoint) || !std::isfinite(cfg->kp) ||
        !std::isfinite(cfg->ki) || !(cfg->out_min < cfg->out_max) || !(cfg->slew >= 0.0) ||
        (cfg->actuator == ACT_AMPLITUDE && (cfg->out_min < 0.0 || cfg->out_max > 1.0)) ||
        (cfg->actuator == ACT_FREQUENCY && !(cfg->out_min > 0.0 && cfg->out_max < 0.5 * c->fs)))
        return false;''',
     '''const char* ctl_problem(const Controller* c, const CtlConfig* cfg) {
    if (cfg->demod >= kFastDemods) return "no such fast demodulator";
    if (cfg->quantity > CTL_PHASE) return "the quantity held is out of range";
    if (cfg->actuator > ACT_FREQUENCY) return "the actuator is out of range";
    if (cfg->tone >= kMaxTones) return "no such tone (tones 1 to 4)";
    if (!std::isfinite(cfg->setpoint)) return "the setpoint is not a number";
    if (!std::isfinite(cfg->kp) || !std::isfinite(cfg->ki)) return "a gain is not a number";
    if (!(cfg->out_min < cfg->out_max)) return "the minimum must lie below the maximum";
    if (!(cfg->slew >= 0.0)) return "the slew limit must be 0 or more";
    if (cfg->actuator == ACT_AMPLITUDE && (cfg->out_min < 0.0 || cfg->out_max > 1.0))
        return "the amplitude limits must lie within 0 to 1 FS peak";
    if (cfg->actuator == ACT_FREQUENCY && !(cfg->out_min > 0.0 && cfg->out_max < 0.5 * c->fs))
        return "the frequency limits must lie above 0 Hz and below half the sample rate";
    return nullptr;
}

bool ctl_set(Controller* c, const CtlConfig* cfg) {
    if (ctl_problem(c, cfg)) return false;'''),
])

patch("engine/apps/engine_main.cpp", [
    # scope
    ('''                if (span < 2 || span > max_trace || type > TRIG_GENERATOR || slope > SLOPE_EITHER ||
                    mode > TRIG_FREE || sub > PULSE_OUTSIDE) {
                    fail(r, &status, 3, "scope settings out of range");
                    break;
                }''',
     '''                if (span < 2 || span > max_trace) {
                    fail(r, &status, 3, "scope span out of range for the trace buffer");
                    break;
                }
                if (type > TRIG_GENERATOR || slope > SLOPE_EITHER || mode > TRIG_FREE || sub > PULSE_OUTSIDE) {
                    fail(r, &status, 3, "scope trigger type, slope, mode or condition out of range");
                    break;
                }
                if (static_cast<uint32_t>(r->iargs[1]) >= live.channels) {
                    fail(r, &status, 3, "trigger channel out of range: not an input channel of the stream");
                    break;
                }'''),
    ('''                if (!live_set_scope(&live, &s)) {
                    fail(r, &status, 3, "scope settings out of range");
                    break;
                }''',
     '''                if (!live_set_scope(&live, &s)) {
                    fail(r, &status, 3, "scope span or point count out of range for the results mapping");
                    break;
                }'''),
    # spectrum
    ('''                if (c.nfft < 16 || c.nfft > kMaxNfft || !(overlap >= 0.0 && overlap <= 0.875) ||
                    window > WIN_BLACKMAN_HARRIS_7 || average > AVG_NONE || scaling > SCALE_DENSITY_DB ||
                    r->iargs[3] < 0) {
                    fail(r, &status, 3, "spectrum settings out of range");
                    break;
                }''',
     '''                if (c.nfft < 16 || c.nfft > kMaxNfft) {
                    fail(r, &status, 3, "FFT length out of range");
                    break;
                }
                if (!(overlap >= 0.0 && overlap <= 0.875)) {
                    fail(r, &status, 3, "overlap out of range (0 to 0.875 of a segment)");
                    break;
                }
                if (window > WIN_BLACKMAN_HARRIS_7 || average > AVG_NONE || scaling > SCALE_DENSITY_DB) {
                    fail(r, &status, 3, "window, averaging or scaling out of range");
                    break;
                }
                if (r->iargs[3] < 0) {
                    fail(r, &status, 3, "averaging count out of range");
                    break;
                }'''),
    ('''                                       triggered)) {
                    fail(r, &status, 3, "spectrum settings out of range");
                    break;
                }''',
     '''                                       triggered)) {
                    fail(r, &status, 3, "FFT length out of range for the results mapping");
                    break;
                }'''),
    # cross-spectrum
    ('''                if (r->iargs[0] < CROSS_OFF || r->iargs[0] > CROSS_REAL || r->iargs[1] < 0 || r->iargs[2] < 0 ||
                    !live_spectrum_cross(&live, static_cast<CrossForm>(r->iargs[0]), static_cast<uint32_t>(r->iargs[1]),
                                         static_cast<uint32_t>(r->iargs[2]))) {
                    fail(r, &status, 3, "cross-spectrum settings out of range, or no spectrum set");
                    break;
                }''',
     '''                if (r->iargs[0] < CROSS_OFF || r->iargs[0] > CROSS_REAL) {
                    fail(r, &status, 3, "cross-spectrum form out of range");
                    break;
                }
                if (r->iargs[0] != CROSS_OFF &&
                    (r->iargs[1] < 0 || r->iargs[2] < 0 || static_cast<uint32_t>(r->iargs[1]) >= live.channels ||
                     static_cast<uint32_t>(r->iargs[2]) >= live.channels)) {
                    fail(r, &status, 3, "cross-spectrum channel out of range: not an input channel of the stream");
                    break;
                }
                if (r->iargs[0] != CROSS_OFF && r->iargs[1] == r->iargs[2]) {
                    fail(r, &status, 3, "cross-spectrum pair out of range: the two channels are the same");
                    break;
                }
                if (!live_spectrum_cross(&live, static_cast<CrossForm>(r->iargs[0]), static_cast<uint32_t>(r->iargs[1]),
                                         static_cast<uint32_t>(r->iargs[2]))) {
                    fail(r, &status, 3, "no spectrum set, or no room for a cross-spectrum row in the results mapping");
                    break;
                }'''),
    # bursts
    ('''                        fail(r, &status, 3, "burst settings out of range");''',
     '''                        fail(r, &status, 3, "burst on time out of range: above 0 and at most the period");'''),
])
