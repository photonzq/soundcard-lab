"""engine/src/live.cpp and live.h: lockin_run built a std::vector of the batch's frames on every call, an allocation
in the processing thread at each batch; the frames now go into a buffer allocated once beside the lock-in's output
buffer (live_lockin_init) and freed with it (live_free). Also live_set_scope set scope_on twice, the second time
after every_trace_as_needed, which does not touch it: the second assignment is removed. Both were found by the comment
pass. Keeps each file's line ends; refuses unless each passage occurs once. Run from the repository root.
"""
import sys

EDITS = {
    "engine/src/live.h": [
        ("""    LockinOutput* lockin_out;
    uint32_t lockin_out_cap;
""",
         """    LockinOutput* lockin_out;
    uint32_t lockin_out_cap;
    // lockin_out_cap frames of kLockinChannels floats: a batch's outputs laid out as the lock-in stream's frames,
    // allocated once with lockin_out so that lockin_run allocates nothing in the processing thread
    float* lockin_frames;
"""),
    ],
    "engine/src/live.cpp": [
        ("""    L->lockin_out = static_cast<LockinOutput*>(std::malloc(L->lockin_out_cap * sizeof(LockinOutput)));
    L->lockin_on = L->lockin_out != nullptr;
""",
         """    L->lockin_out = static_cast<LockinOutput*>(std::malloc(L->lockin_out_cap * sizeof(LockinOutput)));
    L->lockin_frames = static_cast<float*>(
        std::malloc(static_cast<size_t>(L->lockin_out_cap) * kLockinChannels * sizeof(float)));
    L->lockin_on = L->lockin_out != nullptr && L->lockin_frames != nullptr;
"""),
        ("""    std::free(L->lockin_out);
    reader_free(&L->reader);
""",
         """    std::free(L->lockin_out);
    std::free(L->lockin_frames);
    reader_free(&L->reader);
"""),
        ("""    every_trace_as_needed(L);  // every trace for the persistence or the average, else one trigger at a time
    L->scope_on = true;
""",
         """    every_trace_as_needed(L);  // every trace for the persistence or the average, else one trigger at a time
"""),
        ("""    std::vector<float> frames(static_cast<size_t>(n) * ch);
    for (uint32_t i = 0; i < n; ++i) std::memcpy(&frames[static_cast<size_t>(i) * ch], L->lockin_out[i].xy, ch * sizeof(float));
""",
         """    // the frames in the buffer allocated with lockin_out (n <= lockin_out_cap, lockin_feed's bound): no allocation here
    float* frames = L->lockin_frames;
    for (uint32_t i = 0; i < n; ++i)
        std::memcpy(&frames[static_cast<size_t>(i) * ch], L->lockin_out[i].xy, ch * sizeof(float));
"""),
        ("""        ring_write(&s->ring, frames.data() + static_cast<size_t>(done) * ch, m);""",
         """        ring_write(&s->ring, frames + static_cast<size_t>(done) * ch, m);"""),
    ],
}

for path, edits in EDITS.items():
    raw = open(path, "rb").read().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    for old, new in edits:
        if text.count(old) != 1:
            sys.exit(f"refused: {path}: a passage found {text.count(old)} times: {old[:70]!r}")
    for old, new in edits:
        text = text.replace(old, new)
    open(path, "wb").write((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print("edited", path)
