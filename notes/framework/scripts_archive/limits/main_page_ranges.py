"""The main page's and the histogram's arbitrary caps removed (plan Section 57, the user's picks): the scope's holdoff,
the measurement's harmonics, the spectrum's overlap (below 1, the hop at least one frame), its average count and time
(the engine's 32-bit count), the scope average's count (32 bits), the spectrogram's FFT length (16 to 2^24), the
histogram's bins (any number) and its time (any length, in at most 100 blocks, with a memory guard), and the page's
display rate (no upper bound). The pages offer the longer choices. Run once from the repository's root; refuses if an
anchor is missing."""

import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")


def patch(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        if s.count(a) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(a)} times: {a[:70]!r}")
        s = s.replace(a, b)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("patched", rel)


patch("gateway/src/main_page.cpp", [
    ("""    jset_num(d, c, "holdoff", clampd(jnum(c, "holdoff", 0.0), 0.0, 1.0));""",
     """    jset_num(d, c, "holdoff", clampd(jnum(c, "holdoff", 0.0), 0.0, 1e9));  // any (plan Section 57)"""),
    ("""    const double h = clampd(mnum(m, "harmonics", static_cast<double>(jint(c, "harmonics", 9))), 1.0, 50.0);""",
     """    // any number: the measurement stops at the band's top and at Nyquist (plan Section 57); the bound keeps an int
    const double h = clampd(mnum(m, "harmonics", static_cast<double>(jint(c, "harmonics", 9))), 1.0, 2147483645.0);"""),
    ("""    if (mhas(m, "overlap")) jset_num(d, c, "overlap", clampd(mnum(m, "overlap", before.overlap), 0.0, 0.875));""",
     """    // below 1: the hop stays at least one frame (plan Section 57)
    if (mhas(m, "overlap"))
        jset_num(d, c, "overlap", clampd(mnum(m, "overlap", before.overlap), 0.0, std::nextafter(1.0, 0.0)));"""),
    ("""        jset_int(d, c, "count", static_cast<int64_t>(clampd(mnum(m, "count", static_cast<double>(before.count)), 1.0, 1e7)));
    if (mhas(m, "seconds")) jset_num(d, c, "seconds", clampd(mnum(m, "seconds", before.seconds), 1e-3, 86400.0));""",
     """        jset_int(d, c, "count",
                 static_cast<int64_t>(clampd(mnum(m, "count", static_cast<double>(before.count)), 1.0, 4294967295.0)));
    // the count and the time only above 0; the engine's count is 32 bits (plan Section 57)
    if (mhas(m, "seconds")) jset_num(d, c, "seconds", clampd(mnum(m, "seconds", before.seconds), 1e-9, 1e12));"""),
    ("""    if (by == "seconds")
        return segments_for_seconds(jnum(c, "seconds", 1.0), fs, nfft, hop_from_overlap(nfft, jnum(c, "overlap", 0.5)));
    if (by == "unbounded" && avg == "linear") return 0;
    return jint(c, "count", 100);""",
     """    if (by == "seconds")  // at most the engine's 32-bit count
        return std::min<int64_t>(4294967295,
                                 segments_for_seconds(jnum(c, "seconds", 1.0), fs, nfft,
                                                      hop_from_overlap(nfft, jnum(c, "overlap", 0.5))));
    if (by == "unbounded" && avg == "linear") return 0;
    return std::min<int64_t>(4294967295, jint(c, "count", 100));"""),
    ("""        jset_int(d, c, "count", static_cast<int64_t>(clampd(mnum(m, "count", static_cast<double>(count0)), 1.0, 1e6)));""",
     """        jset_int(d, c, "count",  // the engine's 32-bit count (plan Section 57)
                 static_cast<int64_t>(clampd(mnum(m, "count", static_cast<double>(count0)), 1.0, 4294967295.0)));"""),
])

patch("engine/apps/engine_main.cpp", [
    ("""                    if (mode < 0 || mode > SAVG_EXPONENTIAL || count < 0 || count > 1000000 ||
                        (mode == SAVG_EXPONENTIAL && count < 1)) {
                        DETAIL("requested: mode %lld (0 off, 1 linear, 2 exponential), count %lld (0 to 1000000; the "
                               "exponential's at least 1)", static_cast<long long>(mode), static_cast<long long>(count));""",
     """                    if (mode < 0 || mode > SAVG_EXPONENTIAL || count < 0 || count > 4294967295ll ||
                        (mode == SAVG_EXPONENTIAL && count < 1)) {
                        DETAIL("requested: mode %lld (0 off, 1 linear, 2 exponential), count %lld (0 to 4294967295, "
                               "32 bits; the exponential's at least 1)", static_cast<long long>(mode),
                               static_cast<long long>(count));"""),
    ("""                if (!(overlap >= 0.0 && overlap <= 0.875)) {
                    DETAIL("requested: overlap %g; allowed: 0 to 0.875", overlap);""",
     """                if (!(overlap >= 0.0 && overlap < 1.0)) {  // the hop at least one frame (plan Section 57)
                    DETAIL("requested: overlap %g; allowed: 0 to below 1", overlap);"""),
])

patch("gateway/src/processing.cpp", [
    ("""        if ((n & (n - 1)) == 0 && n >= 256 && n <= 16384) n_nfft = static_cast<uint32_t>(n);""",
     """        // any power of two from 16 (plan Section 57); a row's bytes times the rows a second stay the same at any
        // length, and 2^24 keeps the transform's buffers in reason
        if (n > 0 && (n & (n - 1)) == 0 && n >= 16 && n <= (1 << 24)) n_nfft = static_cast<uint32_t>(n);"""),
])

patch("gateway/src/histogram.cpp", [
    ("""static bool power_of_two_bins(uint32_t b) { return b >= 64 && b <= 4096 && (b & (b - 1)) == 0; }""",
     """// Any number of bins and any time (plan Section 57). Over a time of T seconds the histogram keeps blocks of
// max(0.1 s, T / 100), so that the time is followed to 1 % with at most 100 blocks; the blocks' counts must fit in
// kHistMemory bytes.
constexpr double kHistMemory = 512.0 * 1024 * 1024;
static double hist_block_seconds(double window_s) { return std::max(0.1, window_s / 100.0); }
static size_t hist_ring_blocks(double window_s) {
    return window_s > 0 ? static_cast<size_t>(std::ceil(window_s / hist_block_seconds(window_s) - 1e-9)) : 0;
}
static bool hist_fits(uint32_t channels, uint32_t bins, double window_s) {
    return (static_cast<double>(hist_ring_blocks(window_s)) + 2.0) * channels * (bins + 4.0) * 8.0 <= kHistMemory;
}"""),
    ("""    if (channels == 0 || !(rate > 0) || !power_of_two_bins(bins) || !(lo >= -1.0) || !(hi <= 1.0) || !(lo < hi) ||
        !(window_s == 0.0 || window_s == 1.0 || window_s == 10.0))
        return false;""",
     """    if (channels == 0 || !(rate > 0) || bins < 1 || !(lo >= -1.0) || !(hi <= 1.0) || !(lo < hi) ||
        !(window_s >= 0.0 && window_s <= 1e12) || !hist_fits(channels, bins, window_s))
        return false;"""),
    ("""    h->block_frames = std::max<uint64_t>(1, static_cast<uint64_t>(std::llround(0.1 * rate)));""",
     """    h->block_frames = std::max<uint64_t>(1, static_cast<uint64_t>(std::llround(hist_block_seconds(window_s) * rate)));"""),
    ("""    const size_t cap = window_s > 0 ? static_cast<size_t>(std::llround(window_s * 10.0)) : 0;""",
     """    const size_t cap = hist_ring_blocks(window_s);"""),
    ("""    if (!power_of_two_bins(s.bins)) {
        g_message = "bins refused: a power of two from 64 to 4096";
        return true;
    }""",
     """    if (s.bins < 1) {
        g_message = "bins refused: at least 1";
        return true;
    }"""),
    ("""    if (!(s.window_s == 0.0 || s.window_s == 1.0 || s.window_s == 10.0)) {
        g_message = "time refused: until cleared (0), the last second (1) or the last ten seconds (10)";
        return true;
    }""",
     """    if (!(s.window_s >= 0.0 && s.window_s <= 1e12)) {
        g_message = "time refused: until cleared (0) or the last seconds (above 0)";
        return true;
    }
    if (G->stream != nullptr && !hist_fits(G->stream->channels, s.bins, s.window_s)) {
        g_message = "refused: these bins over this time need more than 512 MB; fewer bins or a shorter time";
        return true;
    }"""),
])

patch("gateway/src/histogram.h", [
    ("""// Settings out of range (bins not a power of two from 64 to 4096, not -1 <= lo < hi <= 1, window_s not 0, 1 or 10, no
// channels or rate) are refused with false and nothing changed.""",
     """// Settings out of range (no bins, not -1 <= lo < hi <= 1, window_s below 0, blocks over 512 MB, no channels or rate)
// are refused with false and nothing changed. Any number of bins and any time (plan Section 57): over window_s the
// blocks are max(0.1 s, window_s / 100) long."""),
])

patch("gateway/src/gw_core.cpp", [
    ("""            if (!std::isnan(r)) set_page_rate(m->page, r < 0.0 ? 0.0 : r > 120.0 ? 120.0 : r);""",
     """            if (!std::isnan(r)) set_page_rate(m->page, r < 0.0 ? 0.0 : r);  // no upper bound (plan Section 57)"""),
])

patch("frontend/web/index.html", [
    ('<input id="tholdoff" type="number" min="0" max="1000" step="any" value="0">',
     '<input id="tholdoff" type="number" min="0" step="any" value="0">'),
    ('<input id="savg-count" data-savg="count" type="number" min="1" max="1000000" step="1" value="64">',
     '<input id="savg-count" data-savg="count" type="number" min="1" max="4294967295" step="1" value="64">'),
    ('<input id="m-harm" type="number" min="1" max="50" step="1" value="9">',
     '<input id="m-harm" type="number" min="1" step="1" value="9">'),
    ('<input id="avg-seconds" data-avglen="seconds" type="number" min="0.001" step="any" value="1">',
     '<input id="avg-seconds" data-avglen="seconds" type="number" min="0" step="any" value="1">'),
    ("""                    <option value="0.875">87.5 %</option>
                </select>
                <label for="ytop">Top of the scale</label>""",
     """                    <option value="0.875">87.5 %</option>
                    <option value="0.9375">93.75 %</option>
                    <option value="0.96875">96.875 %</option>
                </select>
                <label for="ytop">Top of the scale</label>"""),
    ("""                <select id="sg-nfft" hidden>
                    <option value="256">256</option>""",
     """                <select id="sg-nfft" hidden>
                    <option value="16">16</option>
                    <option value="32">32</option>
                    <option value="64">64</option>
                    <option value="128">128</option>
                    <option value="256">256</option>"""),
    ("""                    <option value="16384">16384</option>
                </select>
                <select id="sg-window" hidden>""",
     """                    <option value="16384">16384</option>
                    <option value="32768">32768</option>
                    <option value="65536">65536</option>
                    <option value="131072">131072</option>
                    <option value="262144">262144</option>
                    <option value="524288">524288</option>
                    <option value="1048576">1048576</option>
                </select>
                <select id="sg-window" hidden>"""),
])

patch("frontend/web/meters.html", [
    ("""                        <select id="mt-hist-bins" data-persist>
                            <option value="64">64</option>""",
     """                        <select id="mt-hist-bins" data-persist>
                            <option value="16">16</option>
                            <option value="32">32</option>
                            <option value="64">64</option>"""),
    ("""                            <option value="4096">4096</option>
                        </select></span>""",
     """                            <option value="4096">4096</option>
                            <option value="8192">8192</option>
                            <option value="16384">16384</option>
                            <option value="32768">32768</option>
                            <option value="65536">65536</option>
                        </select></span>"""),
    ("""                            <option value="10">the last 10 s</option>
                        </select></span>""",
     """                            <option value="10">the last 10 s</option>
                            <option value="60">the last minute</option>
                            <option value="600">the last 10 minutes</option>
                            <option value="3600">the last hour</option>
                            <option value="86400">the last day</option>
                        </select></span>"""),
])

patch("gateway/src/histogram.cpp", [
    ("""#include <algorithm>
#include <cstring>""", """#include <algorithm>
#include <cmath>
#include <cstring>"""),
])
