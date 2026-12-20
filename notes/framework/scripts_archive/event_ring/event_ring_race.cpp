// The event ring's mixed records (engine/src/events.h; framework_plan.md, Section 107): the interleaving that lets a
// reader accept a record whose fields come from two writers, shown step by step on the ring as it is, and the same
// steps and a multi-threaded stress against a writer that claims its slot with a compare-and-swap before writing.
//
// Part 1 replays, in one thread, the order of memory operations the race needs: writer A reserves event i, stores 0
// in the slot's sequence word, writes its first fields and stops (a preemption); a full ring of events follows, the
// last of which, event j = i + capacity, lands on A's slot and completes; A then writes its remaining fields and
// stores i + 1. Part 2 replays the same steps with the claiming writer. Part 3 runs W writers and one reader, as
// core_checks' check_events does, with both writers, several times, and counts the records a reader accepted whose
// fields disagree. Every check prints value, reference, error and tolerance.
//
// Build (x64 Native Tools prompt, from the repository root):
//   cl /nologo /O2 /EHsc /std:c++17 /I engine\src notes\framework\scripts_archive\event_ring\event_ring_race.cpp
// Run:  event_ring_race.exe [runs]   (default 10 runs per configuration; a few seconds each)
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <thread>
#include <vector>

#include "events.h"

static int g_fail = 0;
static void check(const char* what, double value, double ref, double tol) {
    const double err = value - ref;
    const bool ok = (err < 0 ? -err : err) <= tol;
    if (!ok) ++g_fail;
    std::printf("  %s  %s: value %.6g, reference %.6g, error %+.3g, tolerance %.3g\n", ok ? "pass" : "FAIL", what, value,
                ref, err, tol);
}

struct Ring {
    std::vector<EventRecord> recs;
    EventRingHeader hdr;
    EventRing view;
    explicit Ring(uint64_t cap) : recs(cap) {
        for (auto& r : recs) r.seq.store(0);
        hdr.capacity = cap;
        hdr.mask = cap - 1;
        hdr.count.store(0);
        view.hdr = &hdr;
        view.recs = recs.data();
    }
};

// The proposed writer: the slot is claimed before any field is written. The sequence word holds 0 (never written),
// n + 1 (event n complete) or kBusy | (n + 1) (event n being written). A writer that finds the slot busy, or finds a
// newer event already complete in it, gives its own event up and writes nothing; otherwise it claims the slot with a
// compare-and-swap, so that at most one writer ever writes a slot's fields. Returns false when the event was given up.
constexpr uint64_t kBusy = 1ull << 63;
inline bool event_write_claim(EventRing* e, uint32_t stream, uint32_t code, uint64_t index, uint64_t qpc_100ns,
                              uint32_t session, uint64_t arg0, uint64_t arg1, const char* text) {
    if (e == nullptr || e->hdr == nullptr) return false;
    const uint64_t i = e->hdr->count.fetch_add(1, std::memory_order_acq_rel);
    EventRecord* r = &e->recs[i & e->hdr->mask];
    uint64_t cur = r->seq.load(std::memory_order_relaxed);
    do {
        if ((cur & kBusy) != 0 || cur >= i + 1) return false;
    } while (!r->seq.compare_exchange_weak(cur, kBusy | (i + 1), std::memory_order_acq_rel, std::memory_order_relaxed));
    std::atomic_thread_fence(std::memory_order_release);
    r->index = index;
    r->qpc_100ns = qpc_100ns;
    r->code = code;
    r->session = session;
    r->arg0 = arg0;
    r->arg1 = arg1;
    r->stream = stream;
    std::memset(r->text, 0, sizeof(r->text));
    if (text != nullptr) {
        size_t n = std::strlen(text);
        std::memcpy(r->text, text, n < sizeof(r->text) ? n : sizeof(r->text));
    }
    r->seq.store(i + 1, std::memory_order_release);
    return true;
}

static bool consistent(const EventData& d) { return d.index == d.arg0 * 1000000000ull + d.arg1; }

static void part1() {
    std::printf("Part 1. The ring as it is (events.h): writer A stopped after its first two fields\n");
    Ring g(8);
    EventRing* e = &g.view;
    // A: the first steps of event_write, in its order, for writer 7's event 5
    const uint64_t i = e->hdr->count.fetch_add(1, std::memory_order_acq_rel);
    EventRecord* r = &e->recs[i & e->hdr->mask];
    r->seq.store(0, std::memory_order_relaxed);
    std::atomic_thread_fence(std::memory_order_release);
    r->index = 7 * 1000000000ull + 5;
    r->qpc_100ns = 0;
    // a full ring of events from writer 1 while A is stopped; the last, event j = 8, lands on A's slot
    for (uint64_t k = 1; k <= 8; ++k) event_write(e, 0, EV_MARK, 1 * 1000000000ull + k, 0, 0, 1, k, "x");
    const uint64_t j = i + 8;
    EventData d{};
    bool ok = event_read(e, j, &d);
    check("event j read before A resumes: accepted (1 = yes)", ok, 1, 0);
    check("  and consistent (1 = yes)", ok && consistent(d), 1, 0);
    // A resumes: its remaining fields, while event j's sequence word stands complete
    r->code = EV_MARK;
    r->session = 0;
    r->arg0 = 7;
    r->arg1 = 5;
    r->stream = 0;
    ok = event_read(e, j, &d);  // a reader's copy before A's last store
    check("event j read after A's later fields, before A's last store: accepted (1 = yes)", ok, 1, 0);
    std::printf("      the record accepted as event %llu: index %llu (writer 1, event 8), arg0 %llu, arg1 %llu (writer 7, "
                "event 5)\n", (unsigned long long)d.number, (unsigned long long)d.index, (unsigned long long)d.arg0,
                (unsigned long long)d.arg1);
    check("  and consistent (0 = no: its fields come from two writers)", ok && consistent(d), 0, 0);
    r->seq.store(i + 1, std::memory_order_release);
    ok = event_read(e, i, &d);
    check("event i after A's last store: accepted (1 = yes)", ok, 1, 0);
    check("  and consistent (0 = no: A's first two fields were writer 1's)", ok && consistent(d), 0, 0);
    check("event j after A's last store: refused (0 = refused)", event_read(e, j, &d), 0, 0);
}

static void part2() {
    std::printf("Part 2. The claiming writer: the same steps\n");
    {
        Ring g(8);
        EventRing* e = &g.view;
        const uint64_t i = e->hdr->count.fetch_add(1, std::memory_order_acq_rel);
        EventRecord* r = &e->recs[i & e->hdr->mask];
        uint64_t cur = r->seq.load(std::memory_order_relaxed);
        const bool claimed = r->seq.compare_exchange_strong(cur, kBusy | (i + 1));
        check("A claims its slot (1 = yes)", claimed, 1, 0);
        std::atomic_thread_fence(std::memory_order_release);
        r->index = 7 * 1000000000ull + 5;
        r->qpc_100ns = 0;
        int written = 0;
        for (uint64_t k = 1; k <= 8; ++k) written += event_write_claim(e, 0, EV_MARK, 1000000000ull + k, 0, 0, 1, k, "x");
        check("writer 1's eight events: the one on A's busy slot given up (7 written)", written, 7, 0);
        EventData d{};
        check("event j while A writes: refused (0 = refused)", event_read(e, i + 8, &d), 0, 0);
        r->code = EV_MARK;
        r->session = 0;
        r->arg0 = 7;
        r->arg1 = 5;
        r->stream = 0;
        std::memset(r->text, 0, sizeof(r->text));
        r->seq.store(i + 1, std::memory_order_release);
        const bool ok = event_read(e, i, &d);
        check("event i after A's last store: accepted and consistent (1 = yes)", ok && consistent(d) && d.arg0 == 7, 1, 0);
    }
    {
        Ring g(8);
        EventRing* e = &g.view;
        // A reserves event i and stops before claiming; event j = i + 8 then completes on its slot
        const uint64_t i = e->hdr->count.fetch_add(1, std::memory_order_acq_rel);
        for (uint64_t k = 1; k <= 8; ++k) event_write_claim(e, 0, EV_MARK, 1000000000ull + k, 0, 0, 1, k, "x");
        EventRecord* r = &e->recs[i & e->hdr->mask];
        uint64_t cur = r->seq.load(std::memory_order_relaxed);
        const bool gives_up = (cur & kBusy) != 0 || cur >= i + 1;
        check("A, overtaken before claiming, finds a newer event complete and gives its own up (1 = yes)", gives_up, 1, 0);
        EventData d{};
        const bool ok = event_read(e, i + 8, &d);
        check("event j stays accepted and consistent (1 = yes)", ok && consistent(d) && d.arg0 == 1 && d.arg1 == 8, 1, 0);
    }
}

template <bool kClaim>
static void stress(int writers, uint64_t per, int runs, const char* label) {
    uint64_t torn_total = 0, read_total = 0, dropped_total = 0, runs_torn = 0, last_missing_total = 0;
    for (int run = 0; run < runs; ++run) {
        Ring g(1024);
        EventRing* e = &g.view;
        std::atomic<int> running{writers};
        std::atomic<uint64_t> dropped{0};
        std::vector<std::thread> th;
        for (int w = 0; w < writers; ++w)
            th.emplace_back([&, w] {
                for (uint64_t k = 0; k < per; ++k) {
                    if (kClaim) {
                        if (!event_write_claim(e, 0, EV_MARK, uint64_t(w) * 1000000000ull + k, 0, 0, uint64_t(w), k, "x"))
                            dropped.fetch_add(1);
                    } else {
                        event_write(e, 0, EV_MARK, uint64_t(w) * 1000000000ull + k, 0, 0, uint64_t(w), k, "x");
                    }
                }
                running.fetch_sub(1);
            });
        uint64_t read_ok = 0, torn = 0;
        while (running.load() > 0) {
            const uint64_t c = event_count(e);
            for (uint64_t i = c > 512 ? c - 512 : 0; i < c; ++i) {
                EventData d;
                if (!event_read(e, i, &d)) continue;
                ++read_ok;
                if (!consistent(d) || d.number != i) ++torn;
            }
        }
        for (auto& x : th) x.join();
        const uint64_t c = event_count(e);
        uint64_t last_ok = 0;
        for (uint64_t i = c - 1024; i < c; ++i) {
            EventData d;
            if (event_read(e, i, &d) && consistent(d)) ++last_ok;
        }
        torn_total += torn;
        read_total += read_ok;
        dropped_total += dropped.load();
        last_missing_total += 1024 - last_ok;
        if (torn) ++runs_torn;
    }
    std::printf("  %-40s %d writers, %d runs: %llu records read, %llu inconsistent in %llu runs; %llu events given up; "
                "%llu of the last 1024 missing over all runs\n", label, writers, runs, (unsigned long long)read_total,
                (unsigned long long)torn_total, (unsigned long long)runs_torn, (unsigned long long)dropped_total,
                (unsigned long long)last_missing_total);
    if (kClaim) {
        check("    claiming writer: inconsistent records accepted", double(torn_total), 0, 0);
        check("    claiming writer: events missing among the last 1024 equal events given up near the end (<=)",
              last_missing_total <= dropped_total ? 0 : 1, 0, 0);
    }
}

int main(int argc, char** argv) {
    const int runs = argc > 1 ? std::atoi(argv[1]) : 10;
    part1();
    part2();
    std::printf("Part 3. Stress, 200 000 events a writer, a ring of 1024, one reader on the newest 512 (%u logical CPUs)\n",
                std::thread::hardware_concurrency());
    const auto t0 = std::chrono::steady_clock::now();
    for (int w : {4, 16}) {
        stress<false>(w, 200000, runs, "as it is (events.h):");
        stress<true>(w, 200000, runs, "claiming writer:");
    }
    const double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("Part 3 took %.1f s\n", s);
    std::printf(g_fail ? "SOME CHECKS FAIL\n" : "All checks pass.\n");
    return g_fail ? 1 : 0;
}
