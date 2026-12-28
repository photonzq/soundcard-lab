"""Fixes taken from notes/framework/android_aaudio_review.md, as the user asked (each finding's verdict and outcome in
that review's "Verdicts and outcomes"):

- finding 8: the ingest's repeat test needs trustworthy times on both packets (BLK_TIMESTAMP_ERROR on either one, or a
  discontinuity, leaves the packet alone);
- finding 7, the engine's part: the output's volume report is dropped whenever the output device changes or closes,
  so that a reading of the previous output never stands for the new one;
- finding 1, the counter: output_note_interruptions raises the underrun counter that FRA compares, for an
  interruption that AAudio counted but whose length is unknown.

Exact replacements, each found once; a file that holds the new text already is left as it is. Line ends kept.

    python edit_aaudio_review.py <repository root>
"""
import os
import sys

ROOT = sys.argv[1]

EDITS = {
    "engine/src/ingest.h": [
        ("""    uint64_t prev_qpc;
    bool has_prev;
""",
         """    uint64_t prev_qpc;
    bool has_prev;
    bool prev_time_ok;  // the previous packet's time came from the device, not marked BLK_TIMESTAMP_ERROR
"""),
    ],
    "engine/src/ingest.cpp": [
        ("""// A repeat: the same frames as the previous packet, with a time stamp that advanced by less than half of that
// packet's duration, which no packet of new frames can have.
static bool is_repeat(const Ingest* in, const void* data, uint32_t frames, uint64_t qpc_100ns, uint32_t flags) {
    if (!in->drop_repeats || !in->has_prev || data == nullptr || (flags & BLK_SILENT) || frames != in->prev_frames)
        return false;
""",
         """// A repeat: the same frames as the previous packet, with a time stamp that advanced by less than half of that
// packet's duration, which no packet of new frames can have. Both times must be the device's: a time estimated from a
// read's return (BLK_TIMESTAMP_ERROR) says nothing of when the frames were captured, and two packets drained from a
// backlog can come a millisecond apart with the same samples, as silence and periodic signals give; across a
// discontinuity the previous packet is no reference either (android_aaudio_review.md, finding 8).
static bool is_repeat(const Ingest* in, const void* data, uint32_t frames, uint64_t qpc_100ns, uint32_t flags) {
    if (!in->drop_repeats || !in->has_prev || data == nullptr || (flags & BLK_SILENT) || frames != in->prev_frames)
        return false;
    if (!in->prev_time_ok || (flags & (BLK_TIMESTAMP_ERROR | BLK_DISCONTINUITY))) return false;
"""),
        ("""    if (in->has_prev) {
        std::memcpy(in->prev_raw, data, static_cast<size_t>(frames) * format_bytes(in->format) * in->channels);
        in->prev_frames = frames;
        in->prev_qpc = qpc_100ns;
    }
""",
         """    if (in->has_prev) {
        std::memcpy(in->prev_raw, data, static_cast<size_t>(frames) * format_bytes(in->format) * in->channels);
        in->prev_frames = frames;
        in->prev_qpc = qpc_100ns;
        in->prev_time_ok = !(flags & BLK_TIMESTAMP_ERROR);
    }
"""),
    ],
    "engine/src/android_reports.cpp": [
        ("""void android_reports_set_output_device(int32_t device_id) {
    std::lock_guard<std::mutex> lock(g_mutex);
    g_output_device = device_id;
}
""",
         """void android_reports_set_output_device(int32_t device_id) {
    std::lock_guard<std::mutex> lock(g_mutex);
    // Another output, or none: the volume reported for the one before is no longer this output's, so it is unknown
    // until the app reports again (android_aaudio_review.md, finding 7).
    if (device_id != g_output_device) g_volume = {false, false, 0.0, 0.0};
    g_output_device = device_id;
}
"""),
    ],
    "engine/src/output.h": [
        ("""// The device played `frames` frames without new data: record them as a gap of zeros and move the index on.
void output_skip(Output* o, uint64_t frames, uint64_t play_position, uint64_t qpc_100ns);
""",
         """// The device played `frames` frames without new data: record them as a gap of zeros and move the index on.
void output_skip(Output* o, uint64_t frames, uint64_t play_position, uint64_t qpc_100ns);

// The device counted `count` interruptions whose length nobody knows (AAudio's xrun count): the underrun counter, which
// FRA compares over a measurement, rises by them without a gap in the ring (android_aaudio_review.md, finding 1).
void output_note_interruptions(Output* o, uint64_t count);
"""),
    ],
    "engine/src/output.cpp": [
        ("""void output_skip(Output* o, uint64_t frames, uint64_t play_position, uint64_t qpc_100ns) {
""",
         """void output_note_interruptions(Output* o, uint64_t count) {
    if (count > 0) bump(&o->counters.underruns, count);
}

void output_skip(Output* o, uint64_t frames, uint64_t play_position, uint64_t qpc_100ns) {
"""),
    ],
}


def edit(rel, pairs):
    path = os.path.join(ROOT, rel)
    raw = open(path, "rb").read()
    crlf = b"\r\n" in raw
    text = raw.decode("utf-8").replace("\r\n", "\n")
    made = 0
    for old, new in pairs:
        if text.count(new) == 1 and text.count(old) == (1 if old in new else 0):
            continue
        if text.count(old) != 1:
            sys.exit(f"{rel}: the text to replace occurs {text.count(old)} times, not once: {old[:70]!r}")
        text = text.replace(old, new)
        made += 1
    if made:
        out = text.replace("\n", "\r\n") if crlf else text
        open(path + ".tmp", "wb").write(out.encode("utf-8"))
        os.replace(path + ".tmp", path)
    print(f"{rel}: {made} of {len(pairs)} edits made ({'CRLF' if crlf else 'LF'})")


for rel, pairs in EDITS.items():
    edit(rel, pairs)
