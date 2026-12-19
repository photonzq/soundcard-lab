"""One-off edit of engine/diagnostics/spectrum_extras_checks.cpp for the user's case C of framework_plan.md,
Section 101.3, after edit_extras_checks.py: group 9.

 9. The correlation forms take Hann whatever the spectrum's window, and the phase transform is not divided: a clean
    delay of 170 frames (0.66 of N/4 at N = 1024) reads 1 in both forms with HFT144D and with Hann as the spectrum's
    window (the phase transform read 1/c_w, 4.4 with HFT144D); and with HFT144D as the spectrum's window, the right
    lag is found within the gateway's limit, 0.7 of N/4, in at least 190 of 200 trials of 4 frames with each
    channel's own noise 7 dB above the common one, at delays of 0 and 170 frames, in both forms.

Also adds the group to the file's opening list. Argument: the path of spectrum_extras_checks.cpp.
"""
import sys

p = sys.argv[1]
t = open(p, encoding="utf-8", newline="").read()
crlf = "\r\n" in t
t = t.replace("\r\n", "\n")


def sub(old, new):
    global t
    if t.count(old) != 1:
        sys.exit(f"expected one of {old[:70]!r}, found {t.count(old)}")
    t = t.replace(old, new)


sub("""//  8. Two independent white noises: the averaged cross-spectrum's power over the channels' falls as 1/M, M the
//     equivalent count, at 50 and 96.875 % overlap.
""", """//  8. Two independent white noises: the averaged cross-spectrum's power over the channels' falls as 1/M, M the
//     equivalent count, at 50 and 96.875 % overlap.
//  9. The correlation forms take Hann whatever the spectrum's window, and the phase transform is not divided (plan
//     Section 101.3): a clean delay near the edge reads 1 in both forms with HFT144D and with Hann; with HFT144D the
//     right lag is found within 0.7 of N/4 in at least 190 of 200 noisy trials, at lag 0 and near the edge.
""")

NEW = r'''    std::printf("9. the correlation forms take Hann whatever the spectrum's window; the phase transform is not divided\n");
    {
        const uint32_t n = 1024;
        // a clean delay of 170 frames, 0.66 of n/4: both forms read 1 there (the phase transform, divided by the
        // window's correlation, read 1/c_w: 4.4 with HFT144D's own frames)
        for (WindowKind win : {WIN_HFT144D, WIN_HANN}) {
            for (bool phat : {false, true}) {
                WelchConfig c = {n, n / 2, 2, win, 48000.0, true, AVG_LINEAR, 0};
                Welch w;
                welch_init(&w, &c);
                welch_set_cross(&w, phat ? CROSS_CORRELATION_PHAT : CROSS_CORRELATION, 0, 1);
                const auto x = pair(size_t{n} * 400, 170, 0.0, false, 29);
                welch_feed(&w, x.data(), x.size() / 2, 0);
                std::vector<double> r(welch_bins(&w));
                welch_correlation(&w, phat, r.data());
                const std::string what = std::string(win == WIN_HANN ? "spectrum's window Hann" : "spectrum's window HFT144D") +
                                         ", " + (phat ? "phase transform" : "plain") + ", a clean delay of 170 frames";
                check(what + ": the value at it", r[n / 4 + 170], 1.0, 0.03);
                welch_free(&w);
            }
        }
        // the right lag within the gateway's limit, 0.7 of n/4 (gateway/src/measure.h, kCorrLagFraction), over 200
        // trials of 4 frames at 50 % overlap; the common white noise of rms 0.1 on both channels, channel b later by
        // `delay`, and each channel's own noise of rms 0.1 sqrt(5), 7 dB above it; HFT144D as the spectrum's window
        const int limit = static_cast<int>(0.7 * (n / 4));
        for (int delay : {0, 170}) {
            for (bool phat : {false, true}) {
                int right = 0;
                for (int trial = 0; trial < 200; ++trial) {
                    const size_t frames = 3 * size_t{n / 2} + n;
                    std::mt19937_64 rng(5000 + trial);
                    std::normal_distribution<double> common(0.0, 0.1), own(0.0, 0.1 * std::sqrt(5.0));
                    std::vector<double> s(frames + 256);
                    for (double& v : s) v = common(rng);
                    std::vector<float> x(2 * frames);
                    for (size_t i = 0; i < frames; ++i) {
                        x[2 * i] = static_cast<float>(s[200 + i] + own(rng));
                        x[2 * i + 1] = static_cast<float>(s[200 + i - delay] + own(rng));
                    }
                    WelchConfig c = {n, n / 2, 2, WIN_HFT144D, 48000.0, true, AVG_LINEAR, 0};
                    Welch w;
                    welch_init(&w, &c);
                    welch_set_cross(&w, phat ? CROSS_CORRELATION_PHAT : CROSS_CORRELATION, 0, 1);
                    welch_feed(&w, x.data(), frames, 0);
                    std::vector<double> r(welch_bins(&w));
                    welch_correlation(&w, phat, r.data());
                    int best = 0;
                    double big = -1.0;
                    for (int lag = -limit; lag <= limit; ++lag) {
                        const double v = std::fabs(r[n / 4 + lag]);
                        if (v > big) {
                            big = v;
                            best = lag;
                        }
                    }
                    right += best == delay;
                    welch_free(&w);
                }
                check(std::string(phat ? "phase transform" : "plain") + ", HFT144D, 4 noisy frames, delay " +
                          std::to_string(delay) + ": the right lag in trials of 200 (at least 190)",
                      right, 200.0, 10.0);
            }
        }
    }
    std::printf("%d checks, %d failed\n", g_checks, g_failures);
'''

sub("""    std::printf("%d checks, %d failed\\n", g_checks, g_failures);
""", NEW)

if crlf:
    t = t.replace("\n", "\r\n")
open(p, "w", encoding="utf-8", newline="").write(t)
print("spectrum_extras_checks.cpp: group 9 added")
