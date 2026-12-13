"""The measurement band starts above DC's main lobe (gateway/src/measure.cpp and scm_client/measure.py alike): bins 0 to
lobe hold the segment's DC, an offset and the mean the spectrum removes from each segment (detrend_mean, as SciPy's
welch), spread by the window over its main lobe. That DC is no part of an audio band, but the band started at bin
max(1, ceil(f_lo / df)): at 192 kHz with 8192 points (23.4 Hz bins) DC's lobe lay inside a band from 20 Hz and read as
noise, THD+N -42.5 dB on a bit-exact digital loopback, -80.5 dB at 48 kHz where only its edge did. Now the band starts
at max(lobe + 1, ceil(f_lo / df)). Each anchor must occur as counted; the files' line endings are kept. Argument: the
repository root.

    python edit_measure_dc_lobe.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()


def edit(rel, pairs):
    p = ROOT / rel
    b = p.read_bytes()
    nl = "\r\n" if b"\r\n" in b else "\n"
    t = b.decode("utf-8").replace(nl, "\n")
    for old, new, count in pairs:
        if t.count(old) != count:
            raise SystemExit(f"{rel}: anchor found {t.count(old)} times, not {count}: {old[:70]!r}")
        t = t.replace(old, new)
    p.write_bytes(t.replace("\n", nl).encode("utf-8"))
    print(f"{rel}: written")


edit("gateway/src/measure.cpp", [
    ("""static void band_limits(uint32_t n_bins, double fs, double nfft, double f_lo, double f_hi, double* df, int64_t* k_lo,
                        int64_t* k_hi) {
    *df = fs / nfft;
    *k_lo = std::max<int64_t>(1, static_cast<int64_t>(std::ceil(f_lo / *df)));""",
     """// The band's bins from f_lo to f_hi, starting above DC's main lobe: bins 0 to lobe hold the segment's DC (an offset,
// and the mean the spectrum removes from each segment, spread by the window), which is no part of an audio band; with
// wide bins (8192 points at 192 kHz: 23.4 Hz) a band from 20 Hz would otherwise take DC's lobe in as noise.
static void band_limits(uint32_t n_bins, double fs, double nfft, double f_lo, double f_hi, int lobe, double* df,
                        int64_t* k_lo, int64_t* k_hi) {
    *df = fs / nfft;
    *k_lo = std::max<int64_t>(static_cast<int64_t>(lobe) + 1, static_cast<int64_t>(std::ceil(f_lo / *df)));""", 1),
    ("band_limits(n_bins, fs, nfft, f_lo, f_hi, &df, &k_lo, &k_hi);",
     "band_limits(n_bins, fs, nfft, f_lo, f_hi, lobe, &df, &k_lo, &k_hi);", 5),
])

edit("frontend/scm_client/measure.py", [
    ("    k_lo = max(1, int(math.ceil(f_lo / df)))",
     "    k_lo = max(int(lobe) + 1, int(math.ceil(f_lo / df)))  # above DC's main lobe (measure.cpp, band_limits)", 5),
])
