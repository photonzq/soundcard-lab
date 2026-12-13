"""Follow-up to lockin_history_gateway.py: frames without capture time (no capture stream, or block records that do not
reach back) go into the lock-in history with index_rate 0, "the index counts frames at the output rate", so that Save
CSV names that time basis and a new output rate starts such a history again, as before; the checks' hook follows.
Run once from the repository's root:

    python notes/framework/scripts_archive/perf/lockin_history_fallback.py"""
from pathlib import Path

ROOT = Path.cwd()


def edit(rel, pairs):
    p = ROOT / rel
    s = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    for a, b in pairs:
        a = a.replace("\n", nl)
        b = b.replace("\n", nl)
        k = s.count(a)
        if k != 1:
            raise SystemExit(f"{rel}: {k} matches for:\n{a[:300]}")
        s = s.replace(a, b)
    p.write_bytes(s.encode("utf-8"))
    print("edited", rel)


edit("gateway/src/files_data.h", [
    ("""// Frames at indices first, first + step, ... of a time base of index_rate indices per second (the lock-in stream's
// outputs by capture index: step D, index_rate the capture rate), at rate frames per second. Unlike stream_history_add,
// another rate keeps the frames held, the ring growing to the new rate's length when that is longer; only an index
// below the end of the frames added before, or another index_rate, starts the history again.
""", """// Frames at indices first, first + step, ... of a time base of index_rate indices per second (the lock-in stream's
// outputs by capture index: step D, index_rate the capture rate), at rate frames per second. Unlike stream_history_add,
// another rate keeps the frames held, the ring growing to the new rate's length when that is longer; only an index
// below the end of the frames added before, or another index_rate, starts the history again. index_rate 0: the index
// counts frames at rate (the lock-in frame's index), and another rate starts the history again too.
"""),
])

edit("gateway/src/files_data.cpp", [
    ("""    if (frames == 0 || step < 1 || !(rate > 0.0) || !(index_rate > 0.0)) return;
    const bool fresh = h->index_rate != index_rate || (h->has_end && first < h->end);
""", """    if (frames == 0 || step < 1 || !(rate > 0.0) || !(index_rate >= 0.0)) return;
    const bool fresh = h->index_rate != index_rate || (h->has_end && first < h->end) ||
                       (index_rate == 0.0 && h->rate != rate);  // by frame index, another rate is another time base
"""),
])

edit("gateway/src/files.h", [
    ("""// lock-in stream, whether or not a page shows the lock-in, at indices first, first + step, ... of index_rate indices
// per second (by capture index: step D and the capture rate; without block records: step 1 and the output rate).
""", """// lock-in stream, whether or not a page shows the lock-in, at indices first, first + step, ... of index_rate indices
// per second (by capture index: step D and the capture rate; without capture time: step 1 and index_rate 0, the
// lock-in frame's index at the output rate).
"""),
])

edit("gateway/src/lockin.cpp", [
    ("""        if (g_history_add != nullptr)
            g_history_add(static_cast<uint64_t>(p.capture), step, rate, per_s, data, p.frames, ch);
""", """        if (g_history_add != nullptr)
            g_history_add(static_cast<uint64_t>(p.capture), step, rate, by_capture ? fs : 0.0, data, p.frames, ch);
"""),
])

edit("gateway/checks/files_check.cpp", [
    ("""    files_lockin_history_add(1000, 1, 100.0, 100.0, data.data(), 50, 16);
""", """    files_lockin_history_add(1000, 1, 100.0, 0.0, data.data(), 50, 16);
"""),
])

edit("gateway/checks/lockin_check.cpp", [
    ("""// The frames carry lock-in index * 16 + channel, so that each value says where it came from. By the lock-in index
// (step 1, index_rate the output rate) `first` is that index; by capture index the values give it, and the frames of
// a call must follow on from the first.
""", """// The frames carry lock-in index * 16 + channel, so that each value says where it came from. By the lock-in index
// (index_rate 0) `first` is that index; by capture index the values give it, and the frames of a call must follow on
// from the first.
"""),
    ("""    const uint64_t lk = step == 1 && index_rate == rate ? first : static_cast<uint64_t>(data[0]) / 16;
""", """    const uint64_t lk = index_rate == 0.0 ? first : static_cast<uint64_t>(data[0]) / 16;
"""),
    ("""    check_num("tick 4: ... and indices per second, the output rate (Hz)", g_hist_index_rate, 100.0, 0.0);
""", """    check_num("tick 4: ... and indices per second 0, the lock-in index at the output rate", g_hist_index_rate, 0.0, 0.0);
"""),
])
