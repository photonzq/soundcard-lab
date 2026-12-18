"""The stream recorder's limit for an event whose end still moves (recording.md, Section 7): limit_index in
recorder_core.h/.cpp bounds the copy without ending the recording, the block records past it wait, and the sidecar
carries the event's `trigger` object (rec_set_trigger_info). Argument: the repository root."""
import sys
from pathlib import Path
root = Path(sys.argv[1])
def edit(rel, pairs):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, a[:70])
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8", newline="\n")

edit("gateway/recorder/recorder_core.h", [
("""    bool has_stop;
    int64_t stop_index;  // exclusive, when has_stop""",
"""    bool has_stop;
    int64_t stop_index;  // exclusive, when has_stop
    // A recording on a trigger (recording.md, Section 7): the copy goes up to this index (exclusive) and waits there,
    // without ending, while the event's end may still move; INT64_MAX for none. The block records past it wait too.
    int64_t limit_index;"""),
("""    uint64_t first_clock_base;
    double first_clock_sum;
    uint32_t first_clock_n;
};""",
"""    uint64_t first_clock_base;
    double first_clock_sum;
    uint32_t first_clock_n;
    std::string trigger_json;  // (under mu) the sidecar's `trigger` object as JSON text, "" for none
};"""),
("""void rec_add_events(StreamRecorder* r, const std::vector<EventData>& events);""",
"""void rec_add_events(StreamRecorder* r, const std::vector<EventData>& events);
// The sidecar's `trigger` object (interfaces.md, Section 15.5) as JSON text, written with the next sidecar: the start's
// and the end's.
void rec_set_trigger_info(StreamRecorder* r, const std::string& json);"""),
])

edit("gateway/recorder/recorder_core.cpp", [
("""    r->has_stop = has_stop;
    r->stop_index = stop_index;
    r->doc = yyjson_mut_doc_new(nullptr);""",
"""    r->has_stop = has_stop;
    r->stop_index = stop_index;
    r->limit_index = INT64_MAX;
    r->trigger_json.clear();
    r->doc = yyjson_mut_doc_new(nullptr);"""),
("""    write_time(d, s, r);
    const bool ended = std::strcmp(phase, "ended") == 0;""",
"""    write_time(d, s, r);
    std::string trig;
    {
        std::lock_guard<std::mutex> lock(r->mu);
        trig = r->trigger_json;
    }
    if (!trig.empty()) {  // a recording on a trigger: the event (recording.md, Section 7)
        yyjson_doc* t = yyjson_read(trig.data(), trig.size(), 0);
        if (t != nullptr) yyjson_mut_obj_add_val(d, s, "trigger", yyjson_val_mut_copy(d, yyjson_doc_get_root(t)));
        yyjson_doc_free(t);
    }
    const bool ended = std::strcmp(phase, "ended") == 0;"""),
("""    r->block_seq = c;
    if (lost) {""",
"""    const uint64_t seq0 = c - recs.size();  // the sequence number of recs[0]
    uint64_t next_seq = c;
    if (lost) {"""),
("""    for (size_t i = start; i < recs.size(); ++i) {
        int64_t fi = static_cast<int64_t>(recs[i].first_index), fr = recs[i].frames;
        bool keep""",
"""    for (size_t i = start; i < recs.size(); ++i) {
        int64_t fi = static_cast<int64_t>(recs[i].first_index), fr = recs[i].frames;
        if (fi >= r->limit_index) {  // past an event's end as it stands: taken at a later poll if the end moves
            next_seq = seq0 + i;
            break;
        }
        bool keep"""),
("""    if (n != n0) {
        std::lock_guard<std::mutex> lock(r->mu);
        r->first_clock_base = base;""",
"""    r->block_seq = next_seq;
    if (n != n0) {
        std::lock_guard<std::mutex> lock(r->mu);
        r->first_clock_base = base;"""),
("""    const int64_t poll_start = r->next_index;
    while (!r->has_stop || r->next_index < r->stop_index) {""",
"""    const int64_t poll_start = r->next_index;
    while ((!r->has_stop || r->next_index < r->stop_index) && r->next_index < r->limit_index) {"""),
("""        uint64_t nmax = r->max_frames;
        if (r->has_stop) nmax = std::min(nmax, static_cast<uint64_t>(r->stop_index - r->next_index));""",
"""        uint64_t nmax = r->max_frames;
        if (r->has_stop) nmax = std::min(nmax, static_cast<uint64_t>(r->stop_index - r->next_index));
        nmax = std::min(nmax, static_cast<uint64_t>(r->limit_index - r->next_index));"""),
("""void rec_add_events(StreamRecorder* r, const std::vector<EventData>& events) {""",
"""void rec_set_trigger_info(StreamRecorder* r, const std::string& json) {
    std::lock_guard<std::mutex> lock(r->mu);
    r->trigger_json = json;
}

void rec_add_events(StreamRecorder* r, const std::vector<EventData>& events) {"""),
])
print("ok")
