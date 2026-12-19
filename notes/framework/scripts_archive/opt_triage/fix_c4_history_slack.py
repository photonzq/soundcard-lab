"""C4, its gateway part (performance_review.md, "Suggested optimizations"; framework_plan.md, Section 104): the scope
history (processing.cpp, ScopeHistory), 2.2 s of every channel behind the Generator page's preview and the gateway's
own scope, moved its whole content at every add to make room for the new frames: up to 400 MB/s at 192 kHz and eight
channels, under the gateway's lock. The buffer now holds a quarter of the window more than the window; new frames go
after the newest, and only when the slack is full do the frames that stay move to the start, so each frame moves about
five times in all instead of once per add for as long as it stays. history_newest still returns the newest frames in
one piece, so its callers and their results are unchanged. main_check gains check_history_slack: the history against a
plain copy of the newest frames after every add of 1 to 25 000 frames, with breaks. Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        if s.count(a) != 1:
            sys.exit(f"{rel}: not found once: {a[:80]!r}")
        s = s.replace(a, b)
    p.write_bytes(s.replace("\n", eol).encode("utf-8"))
    print("edited", rel)


edit("gateway/src/processing.h", [
    ("""struct ScopeHistory {
    uint32_t channels;
    uint64_t cap;            // frames buf holds
    std::vector<float> buf;  // cap x channels
    uint64_t n;              // valid frames at the end of buf
    uint64_t end_index;      // engine index one past the newest frame
    uint64_t epoch;
};""",
     """// buf holds a quarter of cap more than cap: new frames go after the newest, and only when that slack is full do the
// frames that stay move to the start (framework_plan.md, Section 104), so that an add no longer moves the whole
// history.
struct ScopeHistory {
    uint32_t channels;
    uint64_t cap;            // frames the history keeps, the newest
    uint64_t room;           // frames buf holds: cap and the slack
    std::vector<float> buf;  // room x channels
    uint64_t w;              // frames written into buf: the newest frame is frame w - 1
    uint64_t n;              // valid frames, the last n before w
    uint64_t end_index;      // engine index one past the newest frame
    uint64_t epoch;
};"""),
])

edit("gateway/src/processing.cpp", [
    ("""void history_init(ScopeHistory* h, uint32_t channels, uint64_t frames) {
    h->channels = channels;
    h->cap = frames;
    h->buf.assign(static_cast<size_t>(frames * channels), 0.0f);
    h->n = 0;""",
     """void history_init(ScopeHistory* h, uint32_t channels, uint64_t frames) {
    h->channels = channels;
    h->cap = frames;
    h->room = frames + std::max<uint64_t>(frames / 4, 1);
    h->buf.assign(static_cast<size_t>(h->room * channels), 0.0f);
    h->w = 0;
    h->n = 0;"""),
    ("""    if (m >= cap) {
        std::memcpy(h->buf.data(), data + (m - cap) * ch, static_cast<size_t>(cap * ch) * sizeof(float));
        h->n = cap;
    } else if (m > 0) {
        std::memmove(h->buf.data(), h->buf.data() + m * ch, static_cast<size_t>((cap - m) * ch) * sizeof(float));
        std::memcpy(h->buf.data() + (cap - m) * ch, data, static_cast<size_t>(m * ch) * sizeof(float));
        h->n = std::min(cap, h->n + m);
    }""",
     """    if (m >= cap) {
        std::memcpy(h->buf.data(), data + (m - cap) * ch, static_cast<size_t>(cap * ch) * sizeof(float));
        h->w = cap;
        h->n = cap;
    } else if (m > 0) {
        if (h->w + m > h->room) {  // the slack is full: the frames that stay move to the start
            const uint64_t keep = std::min(h->n, cap - m);
            std::memmove(h->buf.data(), h->buf.data() + (h->w - keep) * ch,
                         static_cast<size_t>(keep * ch) * sizeof(float));
            h->w = keep;
        }
        std::memcpy(h->buf.data() + h->w * ch, data, static_cast<size_t>(m * ch) * sizeof(float));
        h->w += m;
        h->n = std::min(cap, h->n + m);
    }"""),
    ("""    frames = std::min(frames, h->n);
    *got = frames;
    return h->buf.data() + (h->cap - frames) * h->channels;""",
     """    frames = std::min(frames, h->n);
    *got = frames;
    return h->buf.data() + (h->w - frames) * h->channels;"""),
])

CHECK = r"""
// The scope history with slack (framework_plan.md, Section 104): after every add of 1 to 25 000 frames of three
// channels into a history of 20 000 (so that the slack of 5000 fills and empties often, and some adds hold more than
// the whole history), with a break now and then, the newest frames it gives equal a plain copy of the newest frames
// fed.
static void check_history_slack() {
    ScopeHistory h;
    history_init(&h, 3, 20000);
    std::vector<float> ref;  // the frames fed since the last break, interleaved
    uint64_t index = 0, lcg = 11, adds = 0, wrong = 0, short_count = 0;
    std::vector<float> data;
    for (int step = 0; step < 600; ++step) {
        lcg = lcg * 6364136223846793005ull + 1442695040888963407ull;
        const uint64_t m = 1 + (lcg >> 33) % (step % 50 == 7 ? 25000 : 3000);
        const bool brk = (lcg >> 20) % 41 == 0;
        data.resize(m * 3);
        for (uint64_t i = 0; i < m * 3; ++i) data[i] = static_cast<float>(index * 3 + i);
        if (brk) {
            ref.clear();
            index += 777;  // the data do not follow on
        }
        history_add(&h, index, data.data(), m, brk);
        ref.insert(ref.end(), data.begin(), data.end());
        index += m;
        ++adds;
        const uint64_t keep = std::min<uint64_t>(ref.size() / 3, 20000);
        uint64_t got = 0;
        const float* y = history_newest(&h, keep, &got);
        short_count += got != keep || h.n != keep;
        if (got == keep && std::memcmp(y, ref.data() + ref.size() - keep * 3, keep * 3 * sizeof(float)) != 0) ++wrong;
        if (ref.size() > 3 * 20000) ref.erase(ref.begin(), ref.end() - 3 * 20000);
    }
    check_num("scope history with slack: adds", static_cast<double>(adds), 600.0, 0);
    check_num("scope history with slack: adds whose newest frames differ from the plain copy",
              static_cast<double>(wrong), 0.0, 0);
    check_num("scope history with slack: adds that held a wrong count", static_cast<double>(short_count), 0.0, 0);
}
"""

edit("gateway/checks/main_check.cpp", [
    ("""// The state names the platform the gateway was built for (interfaces.md, Section 27), which the main page words its""",
     CHECK.lstrip("\n") + """
// The state names the platform the gateway was built for (interfaces.md, Section 27), which the main page words its"""),
    ("""    check_platform();
""", """    check_platform();
    check_history_slack();
"""),
])
