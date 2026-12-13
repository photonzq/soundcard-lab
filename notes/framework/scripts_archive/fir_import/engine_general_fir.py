"""The engine's FIRs for any taps (plan Section 63): the generator's filter takes an even number of taps as well, and
the input filter takes raw taps the gateway loads (code 98, eight at a time into the staging area, as code 94 does for
the generator) in place of the Gaussian made from its width, without the Gaussian's rule that the taps sum to 1. Run
once from the repository's root; refuses if an anchor is missing."""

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


patch("engine/src/gen_filter.h", [
    ("""constexpr uint32_t kGfMaxTaps = 4095;        // an odd number; the exact kinds take any length up to it""",
     """constexpr uint32_t kGfMaxTaps = 4095;        // any length up to it, symmetric or not (plan Section 63)"""),
])
patch("engine/src/gen_filter.cpp", [
    ("""    if (L < 0 || L > static_cast<int64_t>(kGfMaxTaps) || (L > 0 && L % 2 == 0)) return "taps: 0 or odd, at most 4095";""",
     """    if (L < 0 || L > static_cast<int64_t>(kGfMaxTaps)) return "taps: 0 to 4095";  // any length (plan Section 63)"""),
])

patch("engine/src/command_ring.h", [
    ("""    CMD_FILTER_OFF = 92,    // no filter on the channels named""",
     """    CMD_FILTER_OFF = 92,    // no filter on the channels named
    // args[0..7] eight FIR taps of the input filter into the staging area, iargs[0] the first's index, iargs[1] the
    // load number; code 91 with args[2] = the taps' count uses them in place of the Gaussian (plan Section 63)
    CMD_FILTER_TAPS = 98,"""),
])

patch("engine/src/input_filter.h", [
    ("""// first- and second-order terms, which avoids computing its zeros), then a Gaussian linear-phase FIR when one is
// asked for (its taps are made here from its width).""",
     """// first- and second-order terms, which avoids computing its zeros), then an FIR: the Gaussian linear-phase FIR,
// whose taps are made here from its width, or any taps the gateway loads (code 98; plan Section 63)."""),
    ("""constexpr uint32_t kFilterMaxTaps = 255;     // Gaussian FIR taps per channel, at most""",
     """constexpr uint32_t kFilterMaxTaps = 255;     // FIR taps per channel, at most"""),
])

patch("engine/src/input_filter.cpp", [
    ("""    double sum = 0.0;
    for (uint32_t i = 0; i < c->n_taps; ++i) {
        if (!std::isfinite(c->taps[i])) return "an FIR tap is not finite";
        sum += c->taps[i];
    }
    if (c->n_taps > 0 && !(std::fabs(sum - 1.0) < 1e-9)) return "the FIR taps do not sum to 1";""",
     """    // any finite taps (plan Section 63): the Gaussian's sum of 1 is not asked of others, a high-pass's sums to 0
    for (uint32_t i = 0; i < c->n_taps; ++i)
        if (!std::isfinite(c->taps[i])) return "an FIR tap is not finite";"""),
])

patch("engine/apps/engine_main.cpp", [
    ("""    case CMD_FILTER_OFF: return "FILTER_OFF";""",
     """    case CMD_FILTER_OFF: return "FILTER_OFF";
    case CMD_FILTER_TAPS: return "FILTER_TAPS";"""),
    ("""        int64_t load_id = -1;
        uint32_t loaded = 0;  // bit k: section k is staged""",
     """        int64_t load_id = -1;
        uint32_t loaded = 0;  // bit k: section k is staged
        double taps[kFilterMaxTaps] = {};
        uint64_t taps_loaded[(kFilterMaxTaps + 63) / 64] = {};  // bit m: tap m is staged (code 98)"""),
    ("""                if (id != fstage.load_id) {
                    fstage.load_id = id;
                    fstage.loaded = 0;
                }
                for (int i = 0; i < 5; ++i) fstage.sos[k][i] = r->args[i];""",
     """                if (id != fstage.load_id) {
                    fstage.load_id = id;
                    fstage.loaded = 0;
                    std::memset(fstage.taps_loaded, 0, sizeof(fstage.taps_loaded));
                }
                for (int i = 0; i < 5; ++i) fstage.sos[k][i] = r->args[i];"""),
    ("""            case CMD_FILTER_APPLY:
            case CMD_FILTER_OFF: {
                if (!live_ready || in.slot < 0 || !host.slots[in.slot].has_filter) {""",
     """            case CMD_FILTER_TAPS: {  // eight FIR taps into the staging area (plan Section 63)
                const int64_t k = r->iargs[0], id = r->iargs[1];
                if (k < 0 || k >= static_cast<int64_t>(kFilterMaxTaps)) {
                    fail(r, &status, 3, "tap number out of range");
                    break;
                }
                if (id != fstage.load_id) {
                    fstage.load_id = id;
                    fstage.loaded = 0;
                    std::memset(fstage.taps_loaded, 0, sizeof(fstage.taps_loaded));
                }
                for (int64_t i = 0; i < 8 && k + i < static_cast<int64_t>(kFilterMaxTaps); ++i) {
                    fstage.taps[k + i] = r->args[i];
                    fstage.taps_loaded[(k + i) / 64] |= uint64_t{1} << ((k + i) % 64);
                }
                uint32_t staged = 0;
                for (uint64_t w : fstage.taps_loaded)
                    for (uint64_t b = w; b; b &= b - 1) ++staged;
                r->results[0] = staged;
                reply(r, 0, "taps staged");
                break;
            }
            case CMD_FILTER_APPLY:
            case CMD_FILTER_OFF: {
                if (!live_ready || in.slot < 0 || !host.slots[in.slot].has_filter) {"""),
    ("""                    if (r->args[1] > 0.0) {  // the Gaussian FIR, from its width in frames
                        chc.fir_sigma = r->args[1];
                        chc.n_taps = filter_gaussian_taps(r->args[1], chc.taps);
                        if (chc.n_taps == 0) {
                            fail(r, &status, 3, "the Gaussian FIR would need more than 255 taps");
                            break;
                        }
                    }""",
     """                    // args[2]: the staged taps' count (code 98), any taps, in place of the Gaussian (plan Section 63)
                    const double nt_d = r->args[2];
                    if (!(nt_d >= 0.0 && nt_d <= static_cast<double>(kFilterMaxTaps)) || nt_d != std::floor(nt_d)) {
                        fail(r, &status, 3, "tap count out of range");
                        break;
                    }
                    const auto nt = static_cast<uint32_t>(nt_d);
                    if (nt > 0 && r->args[1] > 0.0) {
                        fail(r, &status, 3, "a Gaussian width and taps together");
                        break;
                    }
                    if (nt > 0) {
                        bool staged = id == fstage.load_id;
                        for (uint32_t m = 0; staged && m < nt; ++m)
                            staged = (fstage.taps_loaded[m / 64] >> (m % 64)) & 1u;
                        if (!staged) {
                            fail(r, &status, 3, "not every tap was staged under this load number");
                            break;
                        }
                        chc.n_taps = nt;
                        std::memcpy(chc.taps, fstage.taps, sizeof(double) * nt);
                    }
                    if (r->args[1] > 0.0) {  // the Gaussian FIR, from its width in frames
                        chc.fir_sigma = r->args[1];
                        chc.n_taps = filter_gaussian_taps(r->args[1], chc.taps);
                        if (chc.n_taps == 0) {
                            fail(r, &status, 3, "the Gaussian FIR would need more than 255 taps");
                            break;
                        }
                    }"""),
])
