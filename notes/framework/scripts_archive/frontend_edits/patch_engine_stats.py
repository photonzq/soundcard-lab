"""Engine: the lock-in statistics window for all demodulators and a reset of the statistics (command 65,
LOCKIN_STATS), without starting the filters again. Argument: the repository root."""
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


patch("engine/src/command_ring.h", [
    ('''    CMD_PLL_OFF = 55,
''',
     '''    CMD_PLL_OFF = 55,
    // The statistics of every demodulator: args[0] the window (s; 0 keeps it), iargs[0] bit 0 starts them again.
    // The filters keep running; a window that changes keeps the newest outputs that fit.
    CMD_LOCKIN_STATS = 65,
'''),
])

patch("engine/src/lockin.h", [
    ('''// Mean and standard deviation of X and Y over the statistics window.
void lockin_stats(const LockinBank* k, uint32_t j, double* mx, double* my, double* sx, double* sy);''',
     '''// Mean and standard deviation of X and Y over the statistics window.
void lockin_stats(const LockinBank* k, uint32_t j, double* mx, double* my, double* sx, double* sy);
// The statistics window of every demodulator that is on (s; window <= 0 keeps it), keeping the newest outputs that
// fit the new window, and, if `reset`, the statistics started again. The filters are not touched.
void lockin_set_stats(LockinBank* k, double window, bool reset);'''),
])

patch("engine/src/lockin.cpp", [
    ('''void lockin_stats(const LockinBank* k, uint32_t j, double* mx, double* my, double* sx, double* sy) {''',
     '''// The history length, in outputs, of a statistics window at the bank's output rate.
static uint32_t stats_outputs(const LockinBank* k, double window) {
    uint32_t nw = static_cast<uint32_t>(std::llround(window * k->fs / k->D));
    if (nw < 2) nw = 2;
    if (nw > (1u << 20)) nw = 1u << 20;
    return nw;
}

void lockin_set_stats(LockinBank* k, double window, bool reset) {
    for (uint32_t j = 0; j < kMaxDemods; ++j) {
        Demodulator* d = &k->d[j];
        if (!d->enabled) continue;
        if (window > 0.0) {
            d->cfg.stats_window = window;
            const uint32_t nw = stats_outputs(k, window);
            if (nw != d->nw || !d->hist) {
                double* h = static_cast<double*>(std::calloc(2 * static_cast<size_t>(nw), sizeof(double)));
                if (!h) continue;  // out of memory: the old window stays
                // the newest outputs that fit, oldest first, at the start of the new history
                const uint32_t m = d->hist ? (d->hcount < nw ? d->hcount : nw) : 0;
                for (uint32_t q = 0; q < m; ++q) {
                    const uint32_t src = (d->hpos + d->nw - m + q) % d->nw;
                    h[2 * q] = d->hist[2 * src];
                    h[2 * q + 1] = d->hist[2 * src + 1];
                }
                std::free(d->hist);
                d->hist = h;
                d->nw = nw;
                d->hcount = m;
                d->hpos = m % nw;
            }
        }
        if (reset) d->hpos = d->hcount = 0;
    }
}

void lockin_stats(const LockinBank* k, uint32_t j, double* mx, double* my, double* sx, double* sy) {'''),
    ('''        uint32_t nw = static_cast<uint32_t>(std::llround(d->cfg.stats_window * k->fs / k->D));
        if (nw < 2) nw = 2;
        if (nw > (1u << 20)) nw = 1u << 20;
        if (nw != d->nw || !d->hist) {''',
     '''        const uint32_t nw = stats_outputs(k, d->cfg.stats_window);
        if (nw != d->nw || !d->hist) {'''),
])
