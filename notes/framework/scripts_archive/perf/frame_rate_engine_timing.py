"""Engine: the main loop's 2 ms wait kept to the millisecond on Windows (plat_sleep_ms_precise: a high-resolution
waitable timer instead of Sleep, which rounds up to the 15.6 ms tick and held the loop to about 64 rounds a second),
and the persistence pictures kept to their schedule (the next is due one interval after the last was due, not after
the round that published it, so that rounds coarser than the interval do not stretch it: 30 a second asked for gave 22).

    python engine_timing.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

root = Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if new in s:
            continue
        assert s.count(old) == 1, (rel, old[:70])
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


edit("engine/src/platform.h", [(
"""void plat_sleep_ms(uint32_t ms);
""", """void plat_sleep_ms(uint32_t ms);
// A wait that keeps to the millisecond: on Windows Sleep rounds up to the system timer's tick, 15.6 ms by default,
// so this waits on a high-resolution waitable timer (Sleep where the system has none); on Linux nanosleep already does.
void plat_sleep_ms_precise(uint32_t ms);
""")])

edit("engine/src/platform_win.cpp", [(
"""void plat_sleep_ms(uint32_t ms) { Sleep(ms); }
""", """void plat_sleep_ms(uint32_t ms) { Sleep(ms); }

void plat_sleep_ms_precise(uint32_t ms) {
    // one timer per thread that waits, for the process's life (Windows 10 1803 and later have high-resolution timers)
    thread_local HANDLE timer =
        CreateWaitableTimerExW(nullptr, nullptr, CREATE_WAITABLE_TIMER_HIGH_RESOLUTION, TIMER_ALL_ACCESS);
    LARGE_INTEGER due;
    due.QuadPart = -static_cast<LONGLONG>(ms) * 10000;  // relative, in 100 ns
    if (timer == nullptr || !SetWaitableTimer(timer, &due, 0, nullptr, nullptr, FALSE)) {
        Sleep(ms);
        return;
    }
    WaitForSingleObject(timer, INFINITE);
}
""")])

edit("engine/src/platform_posix.cpp", [(
"""bool plat_process_alive(uint32_t pid) {
    if (pid == 0) return false;""", """void plat_sleep_ms_precise(uint32_t ms) { plat_sleep_ms(ms); }

bool plat_process_alive(uint32_t pid) {
    if (pid == 0) return false;""")])

edit("engine/apps/engine_main.cpp", [(
"""        std::this_thread::sleep_for(std::chrono::milliseconds(live_ready ? 2 : 5));
    }
""", """        // 2 ms between rounds while the processing runs, kept to the millisecond also on Windows, whose Sleep would
        // make it 15.6 ms and hold the scope's traces and the persistence's pictures to about 64 a second
        // (performance_review.md, Faster frame rates)
        plat_sleep_ms_precise(live_ready ? 2 : 5);
    }
""")])

edit("engine/src/live.cpp", [(
"""        if (L->persist_due || ((L->persist_dirty || fading) && newest >= L->persist_last + L->persist_every)) {
            publish_persist(L, newest);
            ++published;
        }""", """        if (L->persist_due || ((L->persist_dirty || fading) && newest >= L->persist_last + L->persist_every)) {
            // The pictures keep their schedule: the next is due one interval after this one was due, not after the
            // round that published it, so that rounds coarser than the interval do not stretch it (on Windows'
            // 15.6 ms rounds 30 a second asked for gave 22); after a setting, or a pause in the traces, the schedule
            // starts again from now.
            const bool on_schedule = !L->persist_due && newest < L->persist_last + 2 * L->persist_every;
            const uint64_t due_at = L->persist_last + L->persist_every;
            publish_persist(L, newest);
            if (on_schedule) L->persist_last = due_at;
            ++published;
        }""")])
