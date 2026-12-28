"""Fixes taken from notes/framework/android_aaudio_review.md in the AAudio backend and the preset's check, as the user
asked (each finding's verdict and outcome in that review's "Verdicts and outcomes"):

- finding 2: a shortfall between two output stamps becomes a gap in the ring only once a second, different stamp still
  shows it or AAudio counts an xrun; a one-off excursion of one stamp is dropped, and the baseline stays meanwhile;
- finding 1: an xrun with no gap committed in the same poll raises the underrun counter that FRA compares, by the xrun
  count's rise (output_note_interruptions, edit_aaudio_review.py);
- finding 3: an input whose device count runs ahead of the frames read by more than AAudio's buffer lost frames though
  its read count did not move on: that packet is marked as a discontinuity, and the console says so;
- finding 5: the first fill keeps within the buffer size AAudio actually set (getBufferSizeInFrames, not the setter's
  return); an output write or an input read that moves no frame for a second is said in the console, and again when
  frames move; the timer-mode comment matches the writes, which may block;
- finding 4: when AAudio opens another device than the one asked for, the console says so and the stream's id is the
  device that plays, so that the status's id and name agree and a preset's check sees the change; after a preset
  reopens a stream, a rate or a mode other than the preset's is named in its line.

Exact replacements, each found once; a file that holds the new text already is left as it is. Line ends kept.

    python edit_aaudio_review_stream.py <repository root>
"""
import os
import sys

ROOT = sys.argv[1]

STREAM = [
    # finding 4: the device that plays
    ("""    plat_utf8_to_wide(id, s->id, 256);
    s->io = std::calloc(""",
     """    // Android may open another device than the one asked for (Android NDK reference, AAudio,
    // AAudioStream_getDeviceId): the stream then names the device that plays, whose name it already took above, so that
    // the status's id and name agree and a preset's check sees the change (android_aaudio_review.md, finding 4).
    if (device != AAUDIO_UNSPECIFIED && s->device_id != device) {
        char granted[32];
        std::snprintf(granted, sizeof(granted), "%d", s->device_id);
        plat_utf8_to_wide(granted, s->id, 256);
        std::printf("AAudio %s: device %d asked, device %d opened instead; the stream's status names device %d\\n", dir,
                    device, s->device_id, s->device_id);
    } else {
        plat_utf8_to_wide(id, s->id, 256);
    }
    s->io = std::calloc("""),
    # finding 5: a read that moves nothing for a second, said in the console
    ("""    while (stop->load(std::memory_order_relaxed) == 0) {
        const aaudio_result_t r = AAudioStream_read(st, s->io, want, timeout_ns);
        if (r < 0) {
            if (r == AAUDIO_ERROR_TIMEOUT) continue;
            *code_out = r;
            end = loop_end_of(r);
            break;
        }
        if (r == 0) {
            if (!event) plat_sleep_ms(s->poll_ms);
            continue;
        }
""",
     """    // reads that bring no frame: said in the console after a second, and again when frames come (finding 5 of
    // android_aaudio_review.md; a stalled capture thread is said in the console, as the other systems say theirs)
    uint64_t idle_since = 0;
    bool idle_said = false;
    // the device's count ahead of the frames read by more than AAudio's buffer: said once per stretch (finding 3)
    bool overflow_said = false;
    while (stop->load(std::memory_order_relaxed) == 0) {
        const aaudio_result_t r = AAudioStream_read(st, s->io, want, timeout_ns);
        if (r < 0 && r != AAUDIO_ERROR_TIMEOUT) {
            *code_out = r;
            end = loop_end_of(r);
            break;
        }
        if (r <= 0) {
            const uint64_t now = plat_monotonic_100ns();
            if (idle_since == 0) idle_since = now;
            else if (!idle_said && now - idle_since >= 10000000) {
                std::printf("capture: AAudio has given no frame for 1 s\\n");
                std::fflush(stdout);
                idle_said = true;
            }
            if (r == 0 && !event) plat_sleep_ms(s->poll_ms);
            continue;
        }
        if (idle_said) {
            std::printf("capture: AAudio gives frames again after %.1f s without\\n",
                        static_cast<double>(plat_monotonic_100ns() - idle_since) * 1e-7);
            std::fflush(stdout);
            idle_said = false;
        }
        idle_since = 0;
"""),
    # finding 3: the device's count beyond the frames read plus AAudio's buffer
    ("""        const int32_t x = AAudioStream_getXRunCount(st);
        if (x > s->xruns) {
            pending |= BLK_DISCONTINUITY;
            s->xruns = x;
        }
""",
     """        const int32_t x = AAudioStream_getXRunCount(st);
        if (x > s->xruns) {
            pending |= BLK_DISCONTINUITY;
            s->xruns = x;
        }
        // An input's read count may count only the frames this app took (AAudio's legacy path, AudioStreamRecord,
        // which also gives no xrun count), so frames lost to an overrun need not move it on, and the packet times,
        // taken from the same stamps, cannot show them either (android_aaudio_review.md, finding 3). The device's own
        // count (getFramesWritten of an input) can: when it runs ahead of the frames read by more than AAudio's buffer
        // and a burst, frames were lost, of unknown number, and the packet is marked as a discontinuity.
        const int64_t device_count = AAudioStream_getFramesWritten(st);
        const int64_t backlog = device_count - read_after;
        const int64_t holds = static_cast<int64_t>(s->buffer_frames) + static_cast<int64_t>(s->burst_frames);
        if (device_count > 0 && backlog > holds) {
            pending |= BLK_DISCONTINUITY;
            if (!overflow_said) {
                std::printf("capture: the device ran %lld frames ahead of the frames read, more than AAudio's buffer "
                            "of %u: frames were lost, the packet is marked as a discontinuity\\n",
                            static_cast<long long>(backlog), s->buffer_frames);
                std::fflush(stdout);
                overflow_said = true;
            }
        } else {
            overflow_said = false;
        }
"""),
    # finding 5: a write that moves nothing for a second, said in the console
    ("""    uint32_t left = n;
    while (left > 0) {
        const aaudio_result_t r = AAudioStream_write(aa(s), p, static_cast<int32_t>(left), block ? 100000000LL : 0);
        if (r < 0) return r;
        p += static_cast<size_t>(r) * bpf;
        left -= static_cast<uint32_t>(r);
        if (left > 0 && (!block || stop->load(std::memory_order_relaxed) != 0)) break;
    }
""",
     """    uint32_t left = n;
    int empty = 0;  // tries in a row that took no frame, 100 ms each: said in the console after a second (finding 5)
    while (left > 0) {
        const aaudio_result_t r = AAudioStream_write(aa(s), p, static_cast<int32_t>(left), block ? 100000000LL : 0);
        if (r < 0) return r;
        if (r == 0 && block && ++empty == 10) {
            std::printf("render: AAudio has taken no frame for 1 s\\n");
            std::fflush(stdout);
        }
        if (r > 0) {
            if (empty >= 10) {
                std::printf("render: AAudio takes frames again after %.1f s without\\n", empty * 0.1);
                std::fflush(stdout);
            }
            empty = 0;
        }
        p += static_cast<size_t>(r) * bpf;
        left -= static_cast<uint32_t>(r);
        if (left > 0 && (!block || stop->load(std::memory_order_relaxed) != 0)) break;
    }
"""),
    # finding 2: the candidate gap and its confirmation
    ("""struct RenderTrack {
    uint64_t skipped = 0;
    bool have_stamp = false;
    int64_t stamp_pos = 0;
    int64_t stamp_ns = 0;
};
""",
     """struct RenderTrack {
    uint64_t skipped = 0;
    bool have_stamp = false;
    int64_t stamp_pos = 0;
    int64_t stamp_ns = 0;
    bool held = false;    // a stamp showed a shortfall beyond the threshold, not yet confirmed
    int64_t held_ns = 0;  // that stamp's time
};
"""),
    ("""// The play position on the device's time line, and its time: AAudio's stamp, the frame that left the device at the
// stamp's time, plus the frames played without data. Where the time between two stamps exceeds the frames between
// them by more than the threshold, the device played that many frames without data: they are recorded with
// output_skip, which also writes the underrun event. Without a stamp of this run yet, the frames AAudio has taken, at
// the present time. Returns whether a stamp was taken, and that stamp in *stamp_pos and *stamp_ns.
static bool play_position(AndroidAudioStream* s, Output* out, RenderTrack* t, uint64_t threshold, uint64_t* play,
                          uint64_t* qpc, int64_t* stamp_pos, int64_t* stamp_ns) {""",
     """// The play position on the device's time line, and its time: AAudio's stamp, the frame that left the device at the
// stamp's time, plus the frames played without data. Where the time between two stamps exceeds the frames between
// them by more than the threshold, the device may have played that many frames without data; but one stamp that
// strays gives the same shortfall, and the next stamp undoes it (android_aaudio_review.md, finding 2). So the shortfall
// is held, with the earlier stamp kept as the baseline, until another stamp, of another time, still shows it against
// that baseline, or AAudio counts an xrun (xrun_rose): only then are the frames recorded with output_skip, which also
// writes the underrun event, and *gap says so. A shortfall that the next stamp undoes is dropped. Without a stamp of
// this run yet, the frames AAudio has taken, at the present time. Returns whether a stamp was taken, and that stamp in
// *stamp_pos and *stamp_ns.
static bool play_position(AndroidAudioStream* s, Output* out, RenderTrack* t, uint64_t threshold, bool xrun_rose,
                          bool* gap, uint64_t* play, uint64_t* qpc, int64_t* stamp_pos, int64_t* stamp_ns) {
    *gap = false;"""),
    ("""    if (t->have_stamp && ns > t->stamp_ns) {
        const double elapsed = static_cast<double>(ns - t->stamp_ns) * 1e-9 * s->rate;
        const double shortfall = elapsed - static_cast<double>(pos - t->stamp_pos);
        if (shortfall > static_cast<double>(threshold)) {
            const uint64_t k = static_cast<uint64_t>(std::llround(shortfall));
            output_skip(out, k, static_cast<uint64_t>(pos) + t->skipped + k, static_cast<uint64_t>(ns / 100));
            t->skipped += k;
            s->frames += k;
        }
    }
    if (!t->have_stamp || ns != t->stamp_ns) {
""",
     """    bool advance = !t->have_stamp || ns != t->stamp_ns;
    if (t->have_stamp && ns > t->stamp_ns) {
        const double elapsed = static_cast<double>(ns - t->stamp_ns) * 1e-9 * s->rate;
        const double shortfall = elapsed - static_cast<double>(pos - t->stamp_pos);
        if (shortfall > static_cast<double>(threshold)) {
            if (xrun_rose || (t->held && ns != t->held_ns)) {  // confirmed: an xrun, or a second stamp shows it too
                const uint64_t k = static_cast<uint64_t>(std::llround(shortfall));
                output_skip(out, k, static_cast<uint64_t>(pos) + t->skipped + k, static_cast<uint64_t>(ns / 100));
                t->skipped += k;
                s->frames += k;
                t->held = false;
                *gap = true;
            } else {  // the first stamp to show it: held, the baseline kept
                t->held = true;
                t->held_ns = ns;
                advance = false;
            }
        } else {
            t->held = false;  // none, or undone by this stamp
        }
    }
    if (advance) {
"""),
    # finding 1: the xrun counted for FRA where no gap was committed
    ("""        const bool stamped = play_position(s, out, &track, threshold, &play, &qpc, &spos, &sns);
        const int32_t x = AAudioStream_getXRunCount(st);
        if (x > s->xruns) {
            event_write(out->events, out->stream_id, EV_UNDERRUN, output_next_index(out), qpc, out->session, 0, play,
                        "xrun");
            s->xruns = x;
        }
""",
     """        const int32_t x = AAudioStream_getXRunCount(st);
        const bool xrun_rose = x > s->xruns;
        bool gap = false;
        const bool stamped = play_position(s, out, &track, threshold, xrun_rose, &gap, &play, &qpc, &spos, &sns);
        if (xrun_rose) {
            event_write(out->events, out->stream_id, EV_UNDERRUN, output_next_index(out), qpc, out->session, 0, play,
                        "xrun");
            // AAudio tells how many interruptions, not how long: without a gap from the stamps in this poll, the
            // underrun counter that FRA compares still rises by them (android_aaudio_review.md, finding 1); with one,
            // that gap counted the interruption already
            if (!gap) output_note_interruptions(out, static_cast<uint64_t>(x - s->xruns));
            s->xruns = x;
        }
"""),
    # finding 5: the first fill within the buffer size AAudio set, and the timer-mode comment
    ("""    // The queue. Event-driven: queue_frames, refilled a burst at a time by writes that block until there is room.
    // Timer-driven: cfg->queue_frames, at most the capacity less a burst, refilled every poll interval without
    // blocking. Either way AAudio's buffer size is the queue:""",
     """    // The queue. Event-driven: queue_frames, refilled a burst at a time by writes that block until there is room.
    // Timer-driven: cfg->queue_frames, at most the capacity less a burst, refilled every poll interval by writes of at
    // most the free space, which block, 100 ms a try, only where AAudio takes less than it said it had room for.
    // Either way AAudio's buffer size is the queue:"""),
    ("""    // AAudio may hold the buffer size below what was asked; the queue, and the first fill, keep within what it took
    const int32_t size = AAudioStream_setBufferSizeInFrames(st, static_cast<int32_t>(target));
    if (size > 0 && static_cast<uint64_t>(size) < target) target = static_cast<uint64_t>(size);
""",
     """    // AAudio may hold the buffer size below what was asked, or refuse the call: the queue, and the first fill, keep
    // within the size it then has, read back rather than taken from the setter's return (finding 5 of
    // android_aaudio_review.md), so that the first fill, which does not block, is taken whole
    AAudioStream_setBufferSizeInFrames(st, static_cast<int32_t>(target));
    const int32_t size = AAudioStream_getBufferSizeInFrames(st);
    if (size > 0 && static_cast<uint64_t>(size) < target) target = static_cast<uint64_t>(size);
"""),
]

PRESET = [
    ("""            if (running) add("audio_interface", "set", std::string("Audio interface: the ") + dir + " \\"" + names[k] +
                                                           "\\" opened" + (how.empty() ? "" : " (" + how + ")"));
""",
     """            // what opened, against the preset: a rate or a mode the engine fell back to is named, since a stream
            // that runs on the device is not yet the stream the preset asked for (android_aaudio_review.md, finding 4)
            std::string differs;
            if (running) {
                State now;
                yyjson_val* s = now(in ? "/input" : "/output");
                const std::string got_mode = s && on_asio(s) ? "asio"
                                             : in            ? str(at(s, "/processing/mode"))
                                                             : str(get(s, "share_mode"));
                const int64_t got_rate = inum(get(s, "rate"), 0);
                if ((exclusive || asio) && rate > 0 && got_rate != rate)
                    differs += ", at " + std::to_string(got_rate) + " Hz, not the preset's " + std::to_string(rate);
                if (!got_mode.empty() && got_mode != mode) differs += ", in mode " + got_mode + ", not " + mode;
            }
            if (running) add("audio_interface", "set", std::string("Audio interface: the ") + dir + " \\"" + names[k] +
                                                           "\\" opened" + (how.empty() ? "" : " (" + how + ")") +
                                                           differs);
"""),
]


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


edit("engine/src/aaudio_stream.cpp", STREAM)
edit("gateway/src/preset.cpp", PRESET)
