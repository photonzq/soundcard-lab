"""The scope and spectrum buffers enlarged as the user asked (plan Section 57): the scope's span 10 s (was 1 s; at
most the input ring less 0.1 s, which the ring's rounding up to a power of two leaves at every common rate), its
points per channel 131072 (was 8192; the page's width clamp follows, 2 points a pixel), and the spectrum's FFT length
524288 (was 262144). The triggered average's slot follows the span. Run once from the repository's root; refuses if an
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


patch("engine/src/live.h", [
    ("""// The results slots must exist in the mapping:""",
     """// The longest scope trace (plan Section 57): 10 s of the input, at most its ring less 0.1 s, so that a trace's
// first frames are still in the ring when its last arrive (the ring, rounded up to a power of two from its 10 s, leaves
// 0.9 s or more at every common rate).
inline uint32_t live_max_trace_frames(uint32_t rate, uint64_t ring_capacity) {
    const uint64_t want = 10ull * rate, margin = rate / 10;
    const uint64_t room = ring_capacity > margin ? ring_capacity - margin : 0;
    return static_cast<uint32_t>(want < room ? want : room);
}

// The results slots must exist in the mapping:"""),
])

patch("engine/src/engine_host.cpp", [
    ("""    // the scope's average at full rate (slot 9): the longest trace, one second of the input
    live_slot_requests(static_cast<uint32_t>(capture_slot), h->slots[capture_slot].views.ring.channels,
                       max_scope_points, max_nfft, req, h->slots[capture_slot].views.ring.capacity > 0 ?
                       static_cast<uint32_t>(h->slots[capture_slot].views.hdr->sample_rate) : 0);""",
     """    // the scope's average at full rate (slot 9): the longest trace (live_max_trace_frames, 10 s)
    const StreamViews& cv = h->slots[capture_slot].views;
    live_slot_requests(static_cast<uint32_t>(capture_slot), cv.ring.channels, max_scope_points, max_nfft, req,
                       cv.ring.capacity > 0 ? live_max_trace_frames(cv.hdr->sample_rate, cv.ring.capacity) : 0);"""),
])

patch("engine/apps/engine_main.cpp", [
    ("""constexpr uint32_t kScopePoints = 8192;   // values per channel of a scope result (the gateway asks for 2 per pixel)
constexpr uint32_t kMaxNfft = 262144;     // longest spectrum segment""",
     """constexpr uint32_t kScopePoints = 131072;  // values per channel of a scope result (the gateway asks for 2 per pixel)
constexpr uint32_t kMaxNfft = 524288;      // longest spectrum segment (plan Section 57: both enlarged)"""),
    ("""        max_trace = in.ws.rate;  // the longest trace: 1 s""",
     """        // the longest trace: 10 s, at most the input's ring less 0.1 s (live_max_trace_frames; plan Section 57)
        max_trace = live_max_trace_frames(in.ws.rate, host.slots[in.slot].views.ring.capacity);"""),
])

patch("gateway/src/main_page.cpp", [
    ("""static const int kScopePoints = 8192;           // the engine's scope slot holds this many values per channel""",
     """static const int kScopePoints = 131072;         // the engine's scope slot holds this many values per channel"""),
    ("""    jset_num(d, c, "span", clampd(jnum(c, "span", 0.01), 1e-4, 1.0));""",
     """    jset_num(d, c, "span", clampd(jnum(c, "span", 0.01), 1e-4, 10.0));  // 10 s (plan Section 57)"""),
    ("""    if (m_int(m, "pixels", &v)) jset_int(d, c, "pixels", std::min<int64_t>(std::max<int64_t>(v, 100), 4000));""",
     """    // 2 points a pixel fill the engine's 131072 (plan Section 57)
    if (m_int(m, "pixels", &v)) jset_int(d, c, "pixels", std::min<int64_t>(std::max<int64_t>(v, 100), kScopePoints / 2));"""),
    ("""    if (m_int(m, "nfft", &v) && (v & (v - 1)) == 0 && v >= 256 && v <= (1 << 18)) jset_int(d, c, "nfft", v);""",
     """    if (m_int(m, "nfft", &v) && (v & (v - 1)) == 0 && v >= 256 && v <= (1 << 19)) jset_int(d, c, "nfft", v);"""),
])

patch("frontend/web/index.html", [
    ("""                    <option value="1">1 s</option>
                </select>
                <label for="vrange">Vertical range</label>""",
     """                    <option value="1">1 s</option>
                    <option value="2">2 s</option>
                    <option value="5">5 s</option>
                    <option value="10">10 s</option>
                </select>
                <label for="vrange">Vertical range</label>"""),
    ("""                    <option value="262144">262144</option>
                </select>
                <select id="window" hidden>""",
     """                    <option value="262144">262144</option>
                    <option value="524288">524288</option>
                </select>
                <select id="window" hidden>"""),
])

patch("gateway/src/processing.cpp", [
    ("""        if ((n & (n - 1)) == 0 && n >= 256 && n <= (1 << 18) && n != s->nfft) {""",
     """        if ((n & (n - 1)) == 0 && n >= 256 && n <= (1 << 19) && n != s->nfft) {  // the engine's 524288"""),
])
