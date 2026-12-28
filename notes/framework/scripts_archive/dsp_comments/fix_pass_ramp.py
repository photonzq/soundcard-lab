"""The pass-through's ramp cap before any code 44: pass_init set it to 240 frames, and only code 44 (CMD_PASS_SET) put
the generator queue's ramp in its place, while the gateway sends code 44 only when the settings differ from the
defaults, so that above 120 kHz the ramps at missing frames lasted 240 frames rather than min(margin, generator ramp)
until then; the comment pass described it. pass_set_ramp_max (passthrough.h/.cpp) now sets the cap alone, keeping
the other settings, and engine_main.cpp calls it each time it opens the output and makes the generator queue, so
that the cap is the queue's ramp at the rate opened from the start. Keeps each file's line ends; refuses unless each
passage occurs once. Run from the repository root.
"""
import sys

EDITS = {
    "engine/src/passthrough.h": [
        ("""// Command thread: new settings. The render thread measures the offset again.
void pass_configure(PassThrough* p, const PassConfig* c);
""",
         """// Command thread: new settings. The render thread measures the offset again.
void pass_configure(PassThrough* p, const PassConfig* c);
// Command thread: the cap on the ramps at missing frames alone (frames; 0: none), the other settings kept as they are;
// engine_main.cpp sets it to the generator queue's ramp whenever it opens the output, so that it follows the rate.
void pass_set_ramp_max(PassThrough* p, uint32_t ramp_max);
"""),
    ],
    "engine/src/passthrough.cpp": [
        ("""    // latency 0 (the least offset plus the margin), Delta 0 (none measured yet), and ramps capped at 240 frames. The
    // 240 is a design choice; it is 5 ms at 48 kHz, while the engine's generator ramp defaults to 10 ms
    // (engine_main.cpp, --ramp-ms), which code 44 puts in its place (engine_main.cpp, CMD_PASS_SET). With the 2 ms
    // margin the cap binds only above 120 kHz, where 2 ms exceeds 240 frames.
""",
         """    // latency 0 (the least offset plus the margin), Delta 0 (none measured yet), and ramps capped at 240 frames. The
    // 240 is a design choice, 5 ms at 48 kHz, that holds only until the output opens: engine_main.cpp then sets the
    // cap to the generator queue's ramp (pass_set_ramp_max; --ramp-ms, 10 ms by default) at the rate opened, and code
    // 44 sets it the same way (CMD_PASS_SET). Before that change the cap stayed at 240 frames until a code 44, which
    // the gateway sends only for settings other than the defaults, so that above 120 kHz, where the 2 ms margin
    // exceeds 240 frames, the ramps were shorter than the margin and than the generator's ramp.
"""),
        ("""void pass_configure(PassThrough* p, const PassConfig* c) {
    const uint64_t s = p->cfg_seq.load(std::memory_order_relaxed);
    p->cfg_seq.store(s + 1, std::memory_order_relaxed);
    std::atomic_thread_fence(std::memory_order_release);
    p->pending = *c;
    p->cfg_seq.store(s + 2, std::memory_order_release);
}
""",
         """void pass_configure(PassThrough* p, const PassConfig* c) {
    const uint64_t s = p->cfg_seq.load(std::memory_order_relaxed);
    p->cfg_seq.store(s + 1, std::memory_order_relaxed);
    std::atomic_thread_fence(std::memory_order_release);
    p->pending = *c;
    p->cfg_seq.store(s + 2, std::memory_order_release);
}

    // The command thread is the seqlock's only writer, so it may read `pending` directly: no write can be in progress.
void pass_set_ramp_max(PassThrough* p, uint32_t ramp_max) {
    PassConfig c = p->pending;
    c.ramp_max = ramp_max;
    pass_configure(p, &c);
}
"""),
    ],
    "engine/apps/engine_main.cpp": [
        ("""        gf_bank_reset(&gfbank, static_cast<double>(rs.rate), queue->ramp_frames);  // no filter until loaded again
""",
         """        gf_bank_reset(&gfbank, static_cast<double>(rs.rate), queue->ramp_frames);  // no filter until loaded again
        // the pass-through's ramps at missing frames last at most the generator's ramp at this rate, from the start
        // and not only after a code 44 (passthrough.cpp, pass_init)
        pass_set_ramp_max(g_pass, queue->ramp_frames);
"""),
    ],
}

for path, edits in EDITS.items():
    raw = open(path, "rb").read().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    for old, new in edits:
        if text.count(old) != 1:
            sys.exit(f"refused: {path}: a passage found {text.count(old)} times: {old[:70]!r}")
        text = text.replace(old, new)
    open(path, "wb").write((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print("edited", path)
