"""Engine console: under a command's line, what was requested and what is allowed when the command is refused, and
what was adjusted (clamped to a limit, or replaced by a default) when it is accepted with a change; a refusal without
its own detail prints the command's raw arguments. Argument: the repository root."""
import sys

root = sys.argv[1]
path = f"{root}/engine/apps/engine_main.cpp"
s = open(path, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"


def rep(old, new, count=1):
    global s
    old = old.replace("\n", nl)
    new = new.replace("\n", nl)
    if s.count(old) != count:
        raise SystemExit(f"anchor found {s.count(old)} times: {old[:80]!r}")
    s = s.replace(old, new)


# the helper
rep('''static void log_status(const char* fmt, ...) {''',
    '''// A command's debug detail for the console: what was requested and what is allowed when it is refused, what was
// adjusted (clamped to a limit, or replaced by a default) when it is accepted with a change. Appended to a buffer that
// is printed under the command's own line.
static void detailf(char* buf, size_t cap, const char* fmt, ...) {
    const size_t n = std::strlen(buf);
    if (n + 4 >= cap) return;
    if (n > 0) {
        std::strcat(buf, "; ");
    }
    const size_t m = std::strlen(buf);
    va_list ap;
    va_start(ap, fmt);
    std::vsnprintf(buf + m, cap - m, fmt, ap);
    va_end(ap);
}

static void log_status(const char* fmt, ...) {'''),

# the buffer, per command
rep('''            switch (r->code) {
            case CMD_PING:''',
    '''            char detail[768] = "";
#define DETAIL(...) detailf(detail, sizeof(detail), __VA_ARGS__)
            switch (r->code) {
            case CMD_PING:'''),

# printing it
rep('''            if (!quiet) {
                log_status("cmd %s (target %u): %s%s%s", command_code_name(r->code), r->target,
                           status == CS_DONE ? "ok" : "error",
                           r->reply[0] ? " - " : "", r->reply);
            }''',
    '''            if (!quiet) {
                log_status("cmd %s (target %u): %s%s%s", command_code_name(r->code), r->target,
                           status == CS_DONE ? "ok" : "error",
                           r->reply[0] ? " - " : "", r->reply);
                if (detail[0]) {
                    log_status("  %s", detail);
                } else if (status != CS_DONE) {  // a refusal without its own detail: the command's raw arguments
                    log_status("  requested: args %g %g %g %g %g %g %g %g; iargs %lld %lld %lld %lld", r->args[0],
                               r->args[1], r->args[2], r->args[3], r->args[4], r->args[5], r->args[6], r->args[7],
                               static_cast<long long>(r->iargs[0]), static_cast<long long>(r->iargs[1]),
                               static_cast<long long>(r->iargs[2]), static_cast<long long>(r->iargs[3]));
                }
            }
#undef DETAIL'''),

# tone
rep('''                    if (!(f > 0.0 && f < 0.5 * rs.rate) || !(a >= 0.0)) {
                        fail(r, &status, 3, "frequency or amplitude out of range");
                        break;
                    }
                    if (a > limit) {
                        a = limit;
                        text = "held at the level limit";
                    }''',
    '''                    if (!(f > 0.0 && f < 0.5 * rs.rate) || !(a >= 0.0)) {
                        DETAIL("requested: tone %u at %g Hz, amplitude %g FS peak; allowed: above 0 and below %g Hz, "
                               "amplitude 0 or more", r->target, f, a, 0.5 * rs.rate);
                        fail(r, &status, 3, "frequency or amplitude out of range");
                        break;
                    }
                    if (a > limit) {
                        DETAIL("clipped: tone %u amplitude %g -> %g FS peak (the level limit, %.2f dBFS)", r->target, a,
                               limit, 20.0 * std::log10(limit));
                        a = limit;
                        text = "held at the level limit";
                    }'''),

# source: duty default and the level limit
rep('''                q.duty = r->args[2] > 0.0 ? r->args[2] : 0.5;''',
    '''                q.duty = r->args[2] > 0.0 ? r->args[2] : 0.5;
                if (q.kind == SRK_WAVE && !(r->args[2] > 0.0))
                    DETAIL("adjusted: source %u duty %g -> 0.5 (0 or less means the default)", r->target, r->args[2]);'''),
rep('''                if (std::fabs(q.amplitude) > limit) {  // peak, rms or value: held at the level limit
                    q.amplitude = q.amplitude < 0.0 ? -limit : limit;''',
    '''                if (std::fabs(q.amplitude) > limit) {  // peak, rms or value: held at the level limit
                    DETAIL("clipped: source %u level %g -> %g FS (the level limit, %.2f dBFS)", r->target, q.amplitude,
                           q.amplitude < 0.0 ? -limit : limit, 20.0 * std::log10(limit));
                    q.amplitude = q.amplitude < 0.0 ? -limit : limit;'''),
rep('''                        if (q.tone_amp[i] > limit) {''',
    '''                        if (q.tone_amp[i] > limit) {
                            DETAIL("clipped: source %u tone %u (%g Hz) amplitude %g -> %g FS peak (the level limit)",
                                   r->target, i + 1, q.tone_freq[i], q.tone_amp[i], limit);'''),

# scope
rep('''                if (span < 2 || span > max_trace) {
                    fail(r, &status, 3, "scope span out of range for the trace buffer");
                    break;
                }''',
    '''                if (span < 2 || span > max_trace) {
                    DETAIL("requested: span %g s = %llu frames; allowed: 2 to %llu frames", r->args[0],
                           static_cast<unsigned long long>(span), static_cast<unsigned long long>(max_trace));
                    fail(r, &status, 3, "scope span out of range for the trace buffer");
                    break;
                }'''),
rep('''                if (type > TRIG_GENERATOR || slope > SLOPE_EITHER || mode > TRIG_FREE || sub > PULSE_OUTSIDE) {''',
    '''                if (type > TRIG_GENERATOR || slope > SLOPE_EITHER || mode > TRIG_FREE || sub > PULSE_OUTSIDE) {
                    DETAIL("requested: trigger type %u (0 to %u), slope %u (0 to %u), mode %u (0 to %u), condition %u "
                           "(0 to %u)", type, static_cast<unsigned>(TRIG_GENERATOR), slope,
                           static_cast<unsigned>(SLOPE_EITHER), mode, static_cast<unsigned>(TRIG_FREE), sub,
                           static_cast<unsigned>(PULSE_OUTSIDE));'''),
rep('''                if (static_cast<uint32_t>(r->iargs[1]) >= live.channels) {''',
    '''                if (static_cast<uint32_t>(r->iargs[1]) >= live.channels) {
                    DETAIL("requested: trigger channel %lld (from 0); the input stream has %u channels",
                           static_cast<long long>(r->iargs[1]), live.channels);'''),
rep('''                double pre = r->args[1];
                pre = pre < 0.0 ? 0.0 : (pre > 1.0 ? 1.0 : pre);''',
    '''                double pre = r->args[1];
                if (pre < 0.0 || pre > 1.0)
                    DETAIL("clipped: trigger position %g -> %g of the span (0 to 1)", pre, pre < 0.0 ? 0.0 : 1.0);
                pre = pre < 0.0 ? 0.0 : (pre > 1.0 ? 1.0 : pre);'''),
rep('''                tc->hysteresis = r->args[3] > 0.0 ? r->args[3] : 0.0;''',
    '''                tc->hysteresis = r->args[3] > 0.0 ? r->args[3] : 0.0;
                if (r->args[3] < 0.0) DETAIL("clipped: hysteresis %g -> 0 FS (0 or more)", r->args[3]);'''),
rep('''                if (!live_set_scope(&live, &s)) {
                    fail(r, &status, 3, "scope span or point count out of range for the results mapping");''',
    '''                if (!live_set_scope(&live, &s)) {
                    DETAIL("requested: span %llu frames, %u points; the results mapping limits both",
                           static_cast<unsigned long long>(s.scope.span), s.max_points);
                    fail(r, &status, 3, "scope span or point count out of range for the results mapping");'''),

# spectrum
rep('''                if (c.nfft < 16 || c.nfft > kMaxNfft) {
                    fail(r, &status, 3, "FFT length out of range");''',
    '''                if (c.nfft < 16 || c.nfft > kMaxNfft) {
                    DETAIL("requested: FFT length %u; allowed: 16 to %u", c.nfft, static_cast<unsigned>(kMaxNfft));
                    fail(r, &status, 3, "FFT length out of range");'''),
rep('''                if (!(overlap >= 0.0 && overlap <= 0.875)) {''',
    '''                if (!(overlap >= 0.0 && overlap <= 0.875)) {
                    DETAIL("requested: overlap %g; allowed: 0 to 0.875", overlap);'''),
rep('''                if (window > WIN_BLACKMAN_HARRIS_7 || average > AVG_NONE || scaling > SCALE_DENSITY_DB) {''',
    '''                if (window > WIN_BLACKMAN_HARRIS_7 || average > AVG_NONE || scaling > SCALE_DENSITY_DB) {
                    DETAIL("requested: window %u (0 to %u), averaging %u (0 to %u), scaling %u (0 to %u)", window,
                           static_cast<unsigned>(WIN_BLACKMAN_HARRIS_7), average, static_cast<unsigned>(AVG_NONE),
                           scaling, static_cast<unsigned>(SCALE_DENSITY_DB));'''),
rep('''                if (r->iargs[3] < 0) {
                    fail(r, &status, 3, "averaging count out of range");''',
    '''                if (r->iargs[3] < 0) {
                    DETAIL("requested: averaging count %lld; allowed: 0 or more", static_cast<long long>(r->iargs[3]));
                    fail(r, &status, 3, "averaging count out of range");'''),

# cross-spectrum
rep('''                    fail(r, &status, 3, "cross-spectrum channel out of range: not an input channel of the stream");''',
    '''                    DETAIL("requested: channels %lld and %lld (from 0); the input stream has %u channels",
                           static_cast<long long>(r->iargs[1]), static_cast<long long>(r->iargs[2]), live.channels);
                    fail(r, &status, 3, "cross-spectrum channel out of range: not an input channel of the stream");'''),

# bursts
rep('''                        fail(r, &status, 3, "burst on time out of range: above 0 and at most the period");''',
    '''                        DETAIL("requested: source %u bursts of %g s every %g s (%llu of %llu frames)", r->target,
                               r->args[1], r->args[0], static_cast<unsigned long long>(c.burst_on),
                               static_cast<unsigned long long>(c.burst_period));
                        fail(r, &status, 3, "burst on time out of range: above 0 and at most the period");'''),

# demodulator: refusal detail and the output rate used
rep('''                if (!lockin_set_demod(live_lockin(&live), j, &c, &enbw, &settle)) {''',
    '''                if (!lockin_set_demod(live_lockin(&live), j, &c, &enbw, &settle)) {
                    DETAIL("requested: demodulator %u, input %s, channels A %u and B %u, reference %u (number %u), "
                           "frequency %g Hz, harmonic %u, poles %u, tau %g s, periods %u, ratio to %d; the input "
                           "stream has %u channels", j, c.input == LI_DIFFERENCE ? "difference" : "one channel", c.a,
                           c.b, static_cast<unsigned>(c.ref), ref_number, c.freq, c.harmonic, c.poles, c.tau,
                           c.sync_periods, c.ratio_to, live_lockin(&live)->channels);'''),
rep('''                lockin_keep[j] = {true, c, ref_number};''',
    '''                if (r->args[3] > 0.0 && std::fabs(lockin_rate(live_lockin(&live)) - r->args[3]) > 1e-9)
                    DETAIL("adjusted: output rate %g -> %g Sa/s (the nearest rate that divides the sample rate and "
                           "is fast enough for the shortest filter)", r->args[3], lockin_rate(live_lockin(&live)));
                lockin_keep[j] = {true, c, ref_number};'''),

# statistics window
rep('''                if (!(window >= 0.0) || window > 1e6) {
                    fail(r, &status, 2, "statistics window out of range");''',
    '''                if (!(window >= 0.0) || window > 1e6) {
                    DETAIL("requested: statistics window %g s; allowed: 0 (keep) to 1e6 s", window);
                    fail(r, &status, 2, "statistics window out of range");'''),
rep('''                lockin_set_stats(live_lockin(&live), window, reset);''',
    '''                lockin_set_stats(live_lockin(&live), window, reset);
                if (window > 0.0) {  // the window in outputs is held to 2 to 2^20 outputs at the bank's rate
                    const LockinBank* kb = live_lockin(&live);
                    for (uint32_t j = 0; j < kMaxDemods; ++j) {
                        if (!kb->d[j].enabled) continue;
                        const double used = kb->d[j].nw / lockin_rate(kb);
                        if (std::fabs(used - window) > 0.5 / lockin_rate(kb))
                            DETAIL("clipped: statistics window %g -> %g s (%u outputs at %g Sa/s; 2 to 1048576 outputs)",
                                   window, used, kb->d[j].nw, lockin_rate(kb));
                        break;
                    }
                }'''),

# fast demodulator
rep('''                    if (!fast_set(g_fast, j, &c)) {''',
    '''                    if (!fast_set(g_fast, j, &c)) {
                        DETAIL("requested: fast demodulator %u, input %u, reference %u, tone %u, frequency %g Hz, "
                               "harmonic %u, poles %u, tau %g s, phase %g rad; half the sample rate is %g Hz", j, c.input,
                               c.ref, c.tone, c.freq, c.harmonic, c.poles, c.tau, c.phase_offset, 0.5 * g_fast->fs);'''),

# controller
rep('''                    if (!ctl_set(g_ctl, &c)) {''',
    '''                    if (!ctl_set(g_ctl, &c)) {
                        DETAIL("requested: fast demodulator %u, quantity %u, actuator %u, tone %u, setpoint %g, kp %g, "
                               "ki %g, limits %g to %g, slew %g", c.demod, c.quantity, c.actuator, c.tone, c.setpoint,
                               c.kp, c.ki, c.out_min, c.out_max, c.slew);'''),

# PLL defaults and refusal
rep('''                    pc.min_amplitude = r->args[3] > 0.0 ? r->args[3] : 1e-4;''',
    '''                    pc.min_amplitude = r->args[3] > 0.0 ? r->args[3] : 1e-4;
                    if (!(r->args[1] > 0.0)) DETAIL("adjusted: PLL loop bandwidth %g -> 1 Hz (the default)", r->args[1]);
                    if (!(r->args[2] > 0.0)) DETAIL("adjusted: PLL lock limit %g -> 0.05 rad rms (the default)", r->args[2]);
                    if (!(r->args[3] > 0.0)) DETAIL("adjusted: PLL minimum amplitude %g -> 1e-4 FS rms (the default)",
                                                    r->args[3]);'''),
rep('''                    if (!lockin_set_pll(live_lockin(&live), r->target, &pc)) {''',
    '''                    if (!lockin_set_pll(live_lockin(&live), r->target, &pc)) {
                        DETAIL("requested: PLL %u on channel %u (from 0), start %g Hz, bandwidth %g Hz; the input stream "
                               "has %u channels", r->target, pc.channel, pc.f_start, pc.bandwidth,
                               live_lockin(&live)->channels);'''),


open(path, "w", encoding="utf-8", newline="").write(s)
print("patched", path)
