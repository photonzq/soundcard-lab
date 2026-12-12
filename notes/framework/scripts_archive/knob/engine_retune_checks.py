"""dsp_checks.cpp: check_lockin_retune, the live retune of a fixed oscillator (command 76; interfaces.md, Section 16.8):
for the bank, the oscillator's phase kept at the retune frame exactly, the sections' state and the statistics kept, the
settled flag waiting again, the new frequency's component read with the phase a fresh Set gives moved by the phase
base, the synchronous mean started again at its new length, the refusals and their replies' length, and a Set after
a retune starting from base 0; for a fast demodulator, the phase accumulator going on (not starting at 0 as a Set
does), the output invalid until the section settles, the new component read, and the refusals.

Argument: the repository root.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
P = ROOT / "notes/framework/scripts_archive/engine_diagnostics/dsp_checks.cpp"

FN = r'''// The live retune of a fixed oscillator (command 76, LOCKIN_RETUNE; interfaces.md, Section 16.8): the bank's
// lockin_retune and the fast demodulators' fast_retune.
static void check_lockin_retune() {
    std::printf("lock-in: a fixed oscillator retuned live (command 76)\n");
    const double fs = kFs, A1 = 0.2, p1 = 0.3, f1 = 1000.0, A2 = 0.1, p2 = 1.1, f2 = 1500.0;
    auto signal = [&](uint64_t i) {  // two tones, so that a retune from f1 to f2 reads the second one
        const double t = static_cast<double>(i) / fs;
        return static_cast<float>(A1 * std::cos(2.0 * kPiD * f1 * t + p1) + A2 * std::cos(2.0 * kPiD * f2 * t + p2));
    };
    // 1. The bank: demodulator 0 retuned from f1 to f2; demodulator 1 set at f2 at the same frame, for the phase.
    {
        const uint64_t n = 5 * kFs;
        std::vector<float> x(n);
        for (uint64_t i = 0; i < n; ++i) x[i] = signal(i);
        LockinBank k;
        lockin_init(&k, fs, 1);
        DemodConfig c = demod_defaults();
        c.ref = REF_OSCILLATOR;
        c.freq = f1;
        c.tau = 0.02;
        lockin_set_demod(&k, 0, &c, nullptr, nullptr);
        lockin_set_rate(&k, 100.0);
        uint64_t next = 0;
        LockinOutput last = {};
        auto feed = [&](double seconds) {
            const uint64_t end = std::min<uint64_t>(n, next + static_cast<uint64_t>(seconds * fs));
            std::vector<LockinOutput> out(500);
            for (; next < end; next += 480) {
                const uint64_t m = std::min<uint64_t>(480, end - next);
                const uint32_t got = lockin_feed(&k, x.data() + next, next, m, out.data(), 500);
                if (got) last = out[got - 1];
            }
        };
        feed(2.0);
        check("before: settled at f1 (1 = yes)", lockin_settled(&k, 0), 1, 0);
        check("before: R at f1 (FS rms)", std::hypot(last.xy[0], last.xy[1]), A1 / std::sqrt(2.0), 1e-4);
        const Demodulator* d = &k.d[0];
        const uint64_t n0 = k.next_index, P_before = d->osc_base + d->osc_step * n0;
        double zr[4], zi[4];
        std::memcpy(zr, d->zr, sizeof(zr));
        std::memcpy(zi, d->zi, sizeof(zi));
        const uint32_t held = d->hcount;
        bool restarted = true;
        const char* problem = lockin_retune(&k, 0, f2, n0, &restarted);
        check("retune to f2: accepted (1 = yes)", problem == nullptr, 1, 0);
        check("retune to f2: the sections' filter not started again (1 = started)", restarted, 0, 0);
        check("the oscillator's phase at the retune frame kept exactly (1 = equal)",
              d->osc_base + d->osc_step * n0 == P_before, 1, 0);
        check("the oscillator's step is f2's (1 = equal)", d->osc_step == nco_step(f2, fs), 1, 0);
        check("the sections' state kept (1 = equal)",
              std::memcmp(zr, d->zr, sizeof(zr)) == 0 && std::memcmp(zi, d->zi, sizeof(zi)) == 0, 1, 0);
        check("the statistics kept (outputs held)", d->hcount, held, 0);
        check("the settled flag waits again (1 = settled)", lockin_settled(&k, 0), 0, 0);
        c.freq = f2;
        lockin_set_demod(&k, 1, &c, nullptr, nullptr);  // a fresh Set at f2 at the same frame: phase base 0
        feed(2.0);
        check("2 s after: settled at f2 (1 = yes)", lockin_settled(&k, 0), 1, 0);
        const double r0 = std::hypot(last.xy[0], last.xy[1]), t0 = std::atan2(last.xy[1], last.xy[0]);
        const double t1 = std::atan2(last.xy[3], last.xy[2]);
        check("2 s after: R at f2 (FS rms)", r0, A2 / std::sqrt(2.0), 1e-4);
        // Z = LP{x exp(-i P)}: the retuned oscillator's phase is the fresh one's plus the base, so theta is less by it
        const double want = t1 - nco_radians(d->osc_base);
        check("2 s after: its phase, the fresh Set's less the phase base (rad, wrapped)",
              std::remainder(t0 - want, 2.0 * kPiD), 0.0, 1e-4);
        check("2 s after: the fresh Set's R at f2 alike (FS rms)",
              std::hypot(last.xy[2], last.xy[3]), A2 / std::sqrt(2.0), 1e-4);

        // refusals change nothing
        const uint64_t step = d->osc_step, base = d->osc_base;
        const char* why = lockin_retune(&k, 5, f1, k.next_index, nullptr);
        check("demodulator 6, off: refused as 'demodulator is off' (1 = yes)",
              why != nullptr && std::strcmp(why, "demodulator is off") == 0, 1, 0);
        why = lockin_retune(&k, 0, 0.0, k.next_index, nullptr);
        check("0 Hz: refused (1 = yes)", why != nullptr && std::strcmp(why, "oscillator Hz must be above 0") == 0, 1, 0);
        why = lockin_retune(&k, 0, 0.5 * fs, k.next_index, nullptr);
        check("fs/2: refused (1 = yes)",
              why != nullptr && std::strcmp(why, "h times Hz must be below fs/2") == 0, 1, 0);
        why = lockin_retune(&k, 8, f1, k.next_index, nullptr);
        check("demodulator 9, beyond the bank: refused (1 = yes)", why != nullptr, 1, 0);
        DemodConfig g = demod_defaults();
        g.ref = REF_PLL;
        g.pll = 0;
        lockin_set_demod(&k, 2, &g, nullptr, nullptr);
        why = lockin_retune(&k, 2, f1, k.next_index, nullptr);
        check("a demodulator on a PLL: refused as 'reference is not an oscillator' (1 = yes)",
              why != nullptr && std::strcmp(why, "reference is not an oscillator") == 0, 1, 0);
        check("the refusals left demodulator 1's oscillator alone (1 = yes)", d->osc_step == step && d->osc_base == base,
              1, 0);
        const char* replies[] = {"demodulator is off", "reference is not an oscillator", "oscillator Hz must be above 0",
                                 "h times Hz must be below fs/2", "retuned, mean started again"};
        size_t longest = 0;
        for (const char* r : replies) longest = std::max(longest, std::strlen(r));
        check("the replies fit CommandRecord::reply[32] (longest, characters)", static_cast<double>(longest) < 32, 1, 0);

        // a Set after a retune starts from phase base 0 again
        c.freq = f1;
        lockin_set_demod(&k, 0, &c, nullptr, nullptr);
        check("a Set after a retune: phase base 0 (1 = yes)", d->osc_base == 0, 1, 0);

        // the synchronous mean: its length follows the new period, and it starts again
        DemodConfig s = demod_defaults();
        s.ref = REF_OSCILLATOR;
        s.freq = f1;
        s.poles = 0;
        s.sync_periods = 2;
        lockin_set_demod(&k, 3, &s, nullptr, nullptr);
        check("synchronous mean of 2 periods at 1 kHz: L (frames)", static_cast<double>(k.d[3].L), 96, 0);
        feed(0.5);
        why = lockin_retune(&k, 3, f2, k.next_index, &restarted);
        check("synchronous mean retuned to 1.5 kHz: accepted (1 = yes)", why == nullptr, 1, 0);
        check("  its mean started again (1 = yes)", restarted, 1, 0);
        check("  L at 1.5 kHz (frames)", static_cast<double>(k.d[3].L), 64, 0);
        check("  its statistics start again (outputs held)", k.d[3].hcount, 0, 0);
        feed(0.5);
        check("  0.5 s after: settled again (1 = yes)", lockin_settled(&k, 3), 1, 0);
        lockin_free(&k);
    }
    // 2. A fast demodulator: one section of 20 ms at f1, retuned to f2 after 0.5 s, on f2's tone alone (one section
    //    leaves the 2f term at 1/(4 pi f2 tau) = 1/377 of R).
    {
        const double tau = 20e-3;
        auto tone2 = [&](uint64_t i) {
            return static_cast<float>(A2 * std::cos(2.0 * kPiD * f2 * static_cast<double>(i) / fs + p2));
        };
        FastLockin* f = new FastLockin;
        fast_init(f, fs, nullptr);
        FastConfig c = {true, 0, FAST_OSCILLATOR, 0, f1, 1, 0.0, 1, tau};
        fast_set(f, 0, &c);
        TestRing ring(1 << 16, 1);
        fast_feed(f, &ring.r, 0);
        std::vector<float> pkt(480);
        uint64_t written = 0;
        FastOut o = {};
        auto feed = [&](uint64_t frames) {
            for (uint64_t done = 0; done < frames; done += 480) {
                for (uint32_t i = 0; i < 480; ++i) pkt[i] = tone2(written + i);
                ring.write(pkt.data(), 480);
                written += 480;
                fast_feed(f, &ring.r, ring_write_count(&ring.r));
            }
            fast_latest(f, 0, &o);
        };
        feed(kFs / 2);
        check("fast, before: valid (1 = yes)", o.valid, 1, 0);
        const uint64_t phase_before = f->osc_phase[0];
        const char* why = fast_retune(f, 0, f2);
        check("fast retune to f2: accepted (1 = yes)", why == nullptr, 1, 0);
        feed(480);
        check("fast, one packet after: the phase accumulator went on at the new step (1 = yes)",
              f->osc_phase[0] == phase_before + 480 * nco_step(f2, fs), 1, 0);
        check("fast, one packet after: not valid while the section settles again (1 = valid)", o.valid, 0, 0);
        feed(3 * kFs / 10);
        check("fast, 0.3 s after: valid (1 = yes)", o.valid, 1, 0);
        check("fast, 0.3 s after: R at f2 (FS rms)", std::hypot(o.x, o.y), A2 / std::sqrt(2.0), 5e-4);
        why = fast_retune(f, 1, f1);
        check("fast demodulator 2, off: refused as 'fast demodulator is off' (1 = yes)",
              why != nullptr && std::strcmp(why, "fast demodulator is off") == 0, 1, 0);
        why = fast_retune(f, 0, 0.5 * fs);
        check("fast, fs/2: refused (1 = yes)", why != nullptr, 1, 0);
        c.freq = f1;
        fast_set(f, 0, &c);
        feed(480);
        check("fast, a Set after a retune: the accumulator starts at 0 again (1 = yes)",
              f->osc_phase[0] == 480 * nco_step(f1, fs), 1, 0);
        delete f;
    }
}

'''

s = P.read_text(encoding="utf-8")
nl = "\r\n" if "\r\n" in s else "\n"
for old, new in [("int main() {", FN.replace("\n", nl) + "int main() {"),
                 ("    check_lockin_restart();", "    check_lockin_restart();" + nl + "    check_lockin_retune();")]:
    if s.count(old) != 1:
        sys.exit(f"not found once: {old!r}")
    s = s.replace(old, new)
P.write_text(s, encoding="utf-8", newline="")
print("ok")
