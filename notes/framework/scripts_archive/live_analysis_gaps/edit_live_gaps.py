"""The fixes of plan Section 134 as the user chose them (framework_plan.md, Section 134.4), in three groups of edits:

  publish_check  the regression of the triggered spectrum's publication (triggered_average_checks.cpp), applied first
                 so that it can be run against the code before the fix
  publish        the fix: a trigger publishes the spectrum only when its segment entered the average or was left out
                 for a clipped sample (case A; engine/src/live.cpp)
  lost           the frames the live analysis loses counted into the results mapping's header, the readout's
                 engine_missed_frames and the Scope panel's line beside the gateway's count, reset with the input's
                 counters (case E), the lag measured at each poll, and console lines for a loss and for a lag beyond
                 1 s (case G at the user's 1 s), with their checks

Each edit replaces a text found exactly once; the files keep their line ends. Argument: the groups to apply, in order
(for example: publish_check publish lost). Run from the repository's root.
"""
import pathlib
import sys

PUBLISH_CHECK = {
    "engine/diagnostics/triggered_average_checks.cpp": [
        ("""//     the triggered spectrum with the vector average lowers the floor against the power average.
""",
         """//     the triggered spectrum with the vector average lowers the floor against the power average. The triggered
//     spectrum is then published only when a trigger's segment entered the average or was left out: not again once
//     the average is complete or held, and at once for a clipped trigger (framework_plan.md, Section 134.4).
"""),
        ("""    check("spectrum: the tone at bin 85 (dBFS, 20 log10 0.5 = -6.02)", tone, -6.02, 0.1);
    live_free(&L);
}
""",
         """    check("spectrum: the tone at bin 85 (dBFS, 20 log10 0.5 = -6.02)", tone, -6.02, 0.1);
    // The triggered spectrum is published only when a trigger's segment entered the average or was left out for a
    // clipped sample (framework_plan.md, Section 134.4): a complete average and a held one are not published again
    // at the triggers that follow, and a clipped trigger is, so that the left-out count goes up at once.
    auto feed = [&](int packets, double amp, double n1) {  // n1: channel 1's noise rms
        for (int p = 0; p < packets; ++p) {
            for (uint32_t i = 0; i < pkt; ++i) {
                const double s = amp * std::sin(2.0 * kPi * kTone * static_cast<double>(pos + i) / fs);
                buf[i * ch] = static_cast<float>(s + 0.02 * g(rng));
                buf[i * ch + 1] = static_cast<float>(s + n1 * g(rng));
            }
            ingest_packet(&in, buf.data(), pkt, pos, 0, 0);
            pos += pkt;
            live_poll(&L);
        }
    };
    auto number = [&]() { return results_read(mem.p, 1, &hdr, vals.data(), vals.size()); };
    const uint64_t n_complete = number();
    feed(100, 0.5, 0.2);  // 1 s: about eleven more triggered segments' time
    check("triggered spectrum, complete: results published at the triggers of 1 s more",
          static_cast<double>(number() - n_complete), 0, 0);
    live_spectrum_clear(&L);
    feed(40, 0.5, 0.2);  // 0.4 s: a few segments of a new average
    const uint64_t n_running = number();
    const uint64_t seg_running = hdr.segments;
    check("  a new average after Clear: published, not yet complete (segments 1 to 15)",
          n_running > n_complete && seg_running >= 1 && seg_running < 16 ? 1 : 0, 1, 0);
    live_spectrum_hold(&L, true);
    const uint64_t n_held = number();
    check("  Hold: published once more, flagged held (1 = yes)",
          n_held == n_running + 1 && (hdr.flags & RESF_HELD) != 0 ? 1 : 0, 1, 0);
    feed(100, 0.5, 0.2);
    check("  held: results published at the triggers of 1 s more", static_cast<double>(number() - n_held), 0, 0);
    live_spectrum_hold(&L, false);
    WelchConfig rj = wc;
    rj.reject_overload = true;
    check("  with overload rejection", live_set_spectrum(&L, &rj, SCALE_POWER_DBFS, 0, true), 1, 0);
    feed(40, 0.5, 0.02);  // far from 0.999 FS on both channels
    const uint64_t n_clean = number();
    const uint64_t seg_clean = hdr.segments;
    feed(40, 1.2, 0.02);  // every trigger's segment holds samples beyond 0.999 FS
    const uint64_t n_clipped = number();
    SpectrumResultInfo si;
    std::memcpy(&si, reinterpret_cast<const uint8_t*>(&hdr) + 152, sizeof(si));
    check("  clipped triggers: published, their segments left out and none added (1 = yes)",
          seg_clean >= 1 && n_clipped > n_clean && si.rejected_segments > 0 && hdr.segments == seg_clean ? 1 : 0, 1,
          0);
    live_free(&L);
}
"""),
    ],
}

PUBLISH = {
    "engine/src/live.cpp": [
        ("""                if (c.frames == nfft && c.first_index == L->trig_spec_start) {
                    welch_break(&L->welch);
                    welch_set_shift(&L->welch, L->trig_spec_shift);
                    welch_feed(&L->welch, L->trig_spec_buf, nfft, L->trig_spec_start);
                    if (L->welch.segments > 0) {
                        publish_spectrum(L);
                        ++published;
                    }
                }
""",
         """                if (c.frames == nfft && c.first_index == L->trig_spec_start) {
                    welch_break(&L->welch);
                    welch_set_shift(&L->welch, L->trig_spec_shift);
                    // Published when the trigger's segment entered the average or was left out for a clipped
                    // sample: a completed or held average adds nothing at a trigger and went out once already, as
                    // on the untriggered path (framework_plan.md, Section 134.4)
                    const uint64_t rejected = L->welch.rejected;
                    const uint32_t added = welch_feed(&L->welch, L->trig_spec_buf, nfft, L->trig_spec_start);
                    if (L->welch.segments > 0 && (added > 0 || L->welch.rejected != rejected)) {
                        publish_spectrum(L);
                        ++published;
                    }
                }
"""),
    ],
}

LOST = {
    "engine/src/results_layout.h": [
        ("""    uint32_t engine_pid;
    uint32_t reserved;
    uint8_t pad[64 - 32];
    ResultSlotInfo slots[kMaxResultSlots];
};
""",
         """    uint32_t engine_pid;
    uint32_t reserved;
    // The input frames the engine's live analysis lost, overwritten before its readers read them, since the input's
    // counters were last reset; written by the engine at each poll, 0 from an engine that does not write it
    // (framework_plan.md, Section 134.4; interfaces.md, Section 10)
    std::atomic<uint64_t> analysis_missed_frames;
    uint8_t pad[64 - 40];
    ResultSlotInfo slots[kMaxResultSlots];
};
static_assert(offsetof(ResultsHeader, analysis_missed_frames) == 32, "results header layout");
"""),
    ],
    "engine/src/live.h": [
        ("""    uint64_t last_break;  // index of the latest break seen (UINT64_MAX: none)
""",
         """    uint64_t last_break;  // index of the latest break seen (UINT64_MAX: none)
    uint64_t lag_max;           // the most frames waiting at a poll's start since live_take_lag (Section 134.4)
    uint64_t missed_published;  // the lost frames last written into the results mapping's header
"""),
        ("""// Read, process and publish; returns the number of results published.
uint32_t live_poll(Live* L);
""",
         """// Read, process and publish; returns the number of results published.
uint32_t live_poll(Live* L);

// The input frames the analysis lost, overwritten before its readers read them (the filtered and the raw reader),
// since live_init or live_reset_missed; each poll writes the count into the results mapping's header
// (analysis_missed_frames; framework_plan.md, Section 134.4). live_reset_missed starts it again at 0, with the input's
// counters.
uint64_t live_missed_frames(const Live* L);
void live_reset_missed(Live* L);
// The most frames that waited for the reader at the start of a poll since the previous call, then 0 again: how far
// the analysis lagged the input, a few milliseconds' worth while the thread keeps up (framework_plan.md, Section
// 134.4).
uint64_t live_take_lag(Live* L);
"""),
    ],
    "engine/src/live.cpp": [
        ("""static void queue_triggered_spectrum(Live* L, const ScopeTrace& trace) {
""",
         """uint64_t live_missed_frames(const Live* L) {
    return L->reader.missed_total + (L->raw_separate ? L->raw_reader.missed_total : 0);
}

// The lost frames into the results mapping's header, when they changed (framework_plan.md, Section 134.4).
static void publish_missed(Live* L) {
    const uint64_t missed = live_missed_frames(L);
    if (missed == L->missed_published) return;
    static_cast<ResultsHeader*>(L->res)->analysis_missed_frames.store(missed, std::memory_order_relaxed);
    L->missed_published = missed;
}

void live_reset_missed(Live* L) {
    L->reader.missed_total = 0;
    if (L->raw_separate) L->raw_reader.missed_total = 0;
    publish_missed(L);
}

uint64_t live_take_lag(Live* L) {
    const uint64_t lag = L->lag_max;
    L->lag_max = 0;
    return lag;
}

static void queue_triggered_spectrum(Live* L, const ScopeTrace& trace) {
"""),
        ("""uint32_t live_poll(Live* L) {
    uint32_t published = 0;
""",
         """uint32_t live_poll(Live* L) {
    uint32_t published = 0;
    // How far the input this poll begins with lags the newest frame written: a few milliseconds' worth while the
    // thread keeps up; the engine's console names a lag beyond a second (framework_plan.md, Section 134.4)
    if (L->reader.started) {
        const uint64_t w = L->in->ring.counts->write_count.load(std::memory_order_acquire);
        const uint64_t lag = w > L->reader.next_index ? w - L->reader.next_index : 0;
        if (lag > L->lag_max) L->lag_max = lag;
    }
"""),
        ("""    ReadResult r = reader_poll(&L->reader);
    const uint64_t newest = r.first_index + r.frames;
""",
         """    ReadResult r = reader_poll(&L->reader);
    const uint64_t newest = r.first_index + r.frames;
    publish_missed(L);
"""),
    ],
    "engine/apps/engine_main.cpp": [
        ("""    uint64_t last_slow_renders = 0, t_slow_said = 0;  // the generator's slow blocks said so far (Section 133.4)
""",
         """    uint64_t last_slow_renders = 0, t_slow_said = 0;  // the generator's slow blocks said so far (Section 133.4)
    uint64_t live_missed_said = 0;  // the input frames the live analysis lost, said so far (Section 134.4)
"""),
        ("""                r->results[0] = asked;
                reply(r, 0, "counters reset at next packet");
""",
         """                // the frames the live analysis lost start again with the input's counters (Section 134.4)
                if ((which & 1) != 0 && live_ready) live_reset_missed(&live);
                r->results[0] = asked;
                reply(r, 0, "counters reset at next packet");
"""),
        ("""            if (live_ready && live.zoom != nullptr) {
                // the zoom's worker fell behind (records overwritten before it read them), or a feed of the zoom held
""",
         """            if (live_ready) {
                // The input frames the live analysis lost, its readers having fallen more than the ring behind, and
                // the lag before that, beyond a second (the user's choice), at most once a second each: its results
                // start again after a loss, and while it lags the pages show results that old (Section 134.4)
                constexpr double kLiveLagSaid = 1.0;  // s
                const uint64_t missed = live_missed_frames(&live);
                if (missed < live_missed_said) live_missed_said = missed;  // the counters were reset
                if (missed > live_missed_said) {
                    log_status("live analysis: %llu input frames overwritten before it read them (%llu in all); its "
                               "results start again after them",
                               static_cast<unsigned long long>(missed - live_missed_said),
                               static_cast<unsigned long long>(missed));
                    live_missed_said = missed;
                }
                const double lag_s = static_cast<double>(live_take_lag(&live)) / live.fs;
                if (lag_s > kLiveLagSaid)
                    log_status("live analysis: %.1f s behind the input; its results are that old", lag_s);
            }
            if (live_ready && live.zoom != nullptr) {
                // the zoom's worker fell behind (records overwritten before it read them), or a feed of the zoom held
"""),
    ],
    "gateway/src/engine_link.h": [
        ("""bool results_read_slot(const ResultsMap* r, const char* slot, uint64_t newer_than, Result* out, int tries = 8);
""",
         """bool results_read_slot(const ResultsMap* r, const char* slot, uint64_t newer_than, Result* out, int tries = 8);
// The input frames the engine's live analysis lost, from the mapping's header (0 from an engine that does not write
// it; framework_plan.md, Section 134.4).
uint64_t results_analysis_missed(const ResultsMap* r);
"""),
    ],
    "gateway/src/engine_link.cpp": [
        ("""bool results_read_slot(const ResultsMap* r, const char* slot, uint64_t newer_than, Result* out, int tries) {
""",
         """uint64_t results_analysis_missed(const ResultsMap* r) {
    if (r == nullptr || r->m.base == nullptr) return 0;  // as results_published
    return static_cast<const ResultsHeader*>(r->m.base)->analysis_missed_frames.load(std::memory_order_relaxed);
}

bool results_read_slot(const ResultsMap* r, const char* slot, uint64_t newer_than, Result* out, int tries) {
"""),
    ],
    "gateway/src/main_page.cpp": [
        ("""    jset_int(d, o, "missed_frames", 0);
    jset_int(d, o, "segments", 0);
""",
         """    jset_int(d, o, "missed_frames", 0);
    // the input frames the engine's analysis lost, from the results mapping's header (framework_plan.md, Section 134.4)
    jset_int(d, o, "engine_missed_frames", live ? static_cast<int64_t>(results_analysis_missed(G->results)) : 0);
    jset_int(d, o, "segments", 0);
"""),
    ],
    "frontend/web/app.js": [
        ("""    const missed = m.missed_frames || 0;
    showIn($("scope-missed"), missed > 0 ? `${fnum(missed, 6, 0, false)} frames missed by the gateway` : "");
    $("scope-missed").title = missed > 0 ? `${missed} frames of the input missed by the gateway since its reader ` +
        "started or Reset counters (Engine panel)" : "";
""",
         """    // The engine's analysis's lost frames on the same line, first (framework_plan.md, Section 134.4): the frames its
    // readers lost when it fell more than its ring behind, after which its results start again.
    const missed = m.missed_frames || 0, eMissed = m.engine_missed_frames || 0;
    const parts = [], tips = [];
    if (eMissed > 0) {
        parts.push(`${fnum(eMissed, 6, 0, false)} frames missed by the engine's analysis`);
        tips.push(`${eMissed} frames of the input lost by the engine's analysis (scope, spectrum, meters, lock-in), ` +
            "which fell behind by more than its ring holds; its results start again after them");
    }
    if (missed > 0) {
        parts.push(`${fnum(missed, 6, 0, false)} ${eMissed > 0 ? "by" : "frames missed by"} the gateway`);
        tips.push(`${missed} frames of the input missed by the gateway's own reader since it started`);
    }
    showIn($("scope-missed"), parts.join(", "));
    $("scope-missed").title = tips.length ? `${tips.join("; ")}; Reset counters (Engine panel) starts ` +
        `${tips.length > 1 ? "both" : "it"} again` : "";
"""),
    ],
    "engine/diagnostics/core_checks.cpp": [
        ("""// The latest-frame spectrum leaves out the transforms that cannot be published (framework_plan.md, Section 104): two
""",
         """// The frames the live analysis loses are counted, written into the results mapping's header and started again by
// live_reset_missed, and its lag is the frames that waited at a poll's start (framework_plan.md, Section 134.4). A
// ring of 65 536 frames with writes of up to 512: 4096 frames read, then 73 728 written before the next poll, so that
// the writer stands at w = 77 824 and the oldest frame left intact is w + 512 - 65 536 = 12 800; the reader,
// expecting 4096, has lost 12 800 - 4096 = 8704.
static void check_lost_frames_reported() {
    std::printf("live analysis: its lost frames counted and in the results header, its lag measured\\n");
    TestStream t;
    test_stream(&t, 1 << 16, 1, 512, 256);
    Ingest in;
    ingest_init(&in, &t.v.ring, &t.v.blocks, nullptr, FMT_F32, 1, 48000, 512, 48000);
    ResultSlotRequest req[kLiveSlots];
    live_slot_requests(0, 1, 1000, 4096, req);
    const uint64_t bytes = results_layout_bytes(req, kLiveSlots);
    Block mem = block_alloc(bytes);
    results_init(mem.p, bytes, req, kLiveSlots, 99);
    const ResultsHeader* h = static_cast<const ResultsHeader*>(mem.p);
    Live L;
    live_init(&L, &t.v, mem.p, 0, 1, 48000, 4096);
    reader_start_at(&L.reader, 0);
    std::vector<float> packet(512);
    uint64_t pos = 0;
    auto push = [&](uint64_t frames) {  // a tone, so that no packet repeats the one before
        for (uint64_t end = pos + frames; pos < end; pos += 512) {
            for (uint32_t i = 0; i < 512; ++i)
                packet[i] = static_cast<float>(0.25 * std::sin(2.0 * 3.14159265358979323846 * 1000.0 *
                                                               static_cast<double>(pos + i) / 48000.0));
            ingest_packet(&in, packet.data(), 512, pos, 0, 0);
        }
    };
    push(4096);
    live_poll(&L);
    check("4096 frames read: frames lost", static_cast<double>(live_missed_frames(&L)), 0, 0);
    check("  the lag at the poll's start (frames waiting)", static_cast<double>(live_take_lag(&L)), 4096, 0);
    check("  taken: 0 until the next poll", static_cast<double>(live_take_lag(&L)), 0, 0);
    push(73728);
    live_poll(&L);
    check("73 728 frames written before the next poll: frames lost (12 800 - 4096)",
          static_cast<double>(live_missed_frames(&L)), 8704, 0);
    check("  in the results mapping's header", static_cast<double>(h->analysis_missed_frames.load()), 8704, 0);
    check("  the lag at the poll's start (frames)", static_cast<double>(live_take_lag(&L)), 73728, 0);
    live_reset_missed(&L);
    check("reset with the input's counters: the count and the header's (sum)",
          static_cast<double>(live_missed_frames(&L) + h->analysis_missed_frames.load()), 0, 0);
    live_free(&L);
    ingest_free(&in);
    block_free(&mem);
    block_free(&t.mem);
}

// The latest-frame spectrum leaves out the transforms that cannot be published (framework_plan.md, Section 104): two
"""),
        ("""    check_complete_average_published();
""",
         """    check_complete_average_published();
    check_lost_frames_reported();
"""),
    ],
    "gateway/checks/main_check.cpp": [
        ("""            check_int("the band set back: the first text", back == text ? 1 : 0, 1);
        }
        G->stream = nullptr;
        G->results = nullptr;
        main_results_closed();
        delete r2;
""",
         """            check_int("the band set back: the first text", back == text ? 1 : 0, 1);
        }
        // The input frames the engine's analysis lost, from the results mapping's header (framework_plan.md, Section
        // 134.4): 0 as laid out, then the count the engine writes, the gateway's own count left as it was
        {
            auto field = [](const std::string& t, const char* k) {
                yyjson_doc* x = yyjson_read(t.data(), t.size(), 0);
                const int64_t v = x ? I(yyjson_doc_get_root(x), k) : -1;
                if (x) yyjson_doc_free(x);
                return v;
            };
            check_int("readout: the engine's lost frames as laid out", field(main_readout(), "engine_missed_frames"),
                      0);
            static_cast<ResultsHeader*>(base)->analysis_missed_frames.store(1234, std::memory_order_relaxed);
            const std::string t = main_readout();
            check_int("readout: the engine's lost frames from the header", field(t, "engine_missed_frames"), 1234);
            check_int("readout: the gateway's own count left as it was", field(t, "missed_frames"), 0);
        }
        G->stream = nullptr;
        G->results = nullptr;
        main_results_closed();
        delete r2;
"""),
    ],
    # the readout's reference given the new field, 0 for a mapping as laid out (reference data kept with the code)
    "gateway/checks/data/main_gateway.json": [
        ('''"triggered": false, "missed_frames": 0, "segments": 15,''',
         '''"triggered": false, "missed_frames": 0, "engine_missed_frames": 0, "segments": 15,'''),
    ],
    "frontend/checks/page_logic_check.js": [
        ("""deliver(JSON.stringify({type: "readout", peaks: [{channel: 0, freq_hz: 1000.01, level_dbfs: -20.0}], triggered: true,
                        missed_frames: 0, segments: 4, run_state: "running"}));
""",
         """// The Scope panel's line of lost input frames: the engine's analysis's first, then the gateway's, each named
// (framework_plan.md, Section 134.4)
const missedLine = (gw, eng) => {
    deliver(JSON.stringify({type: "readout", peaks: [], triggered: true, missed_frames: gw, engine_missed_frames: eng,
                            segments: 4, run_state: "running"}));
    return elements["scope-missed"].textContent.replace(/\\s+/g, " ").trim();
};
check("Scope panel: the engine's lost frames alone (1 = as expected)",
      missedLine(0, 1234) === "1234 frames missed by the engine's analysis" ? 1 : 0, 1, 0);
check("  both counts (1 = as expected)",
      missedLine(56, 1234) === "1234 frames missed by the engine's analysis, 56 by the gateway" ? 1 : 0, 1, 0);
check("  the gateway's alone, as before (1 = as expected)",
      missedLine(56, 0) === "56 frames missed by the gateway" ? 1 : 0, 1, 0);
check("  none: the line empty (1 = as expected)", missedLine(0, 0) === "" ? 1 : 0, 1, 0);
deliver(JSON.stringify({type: "readout", peaks: [{channel: 0, freq_hz: 1000.01, level_dbfs: -20.0}], triggered: true,
                        missed_frames: 0, segments: 4, run_state: "running"}));
"""),
    ],
}

GROUPS = {"publish_check": PUBLISH_CHECK, "publish": PUBLISH, "lost": LOST}


def apply_group(name):
    for path, edits in GROUPS[name].items():
        p = pathlib.Path(path)
        raw = p.read_bytes()
        if b"\0" in raw:
            raise SystemExit(f"{path}: a NUL byte, the file was read stale")
        crlf = b"\r\n" in raw
        text = raw.decode("utf-8").replace("\r\n", "\n")
        for old, new in edits:
            if text.count(old) != 1:
                raise SystemExit(f"{path}: not found once: {old[:80]!r}")
            text = text.replace(old, new)
        if crlf:
            text = text.replace("\n", "\r\n")
        p.write_bytes(text.encode("utf-8"))
        print(name, "edited", path, len(edits))


if __name__ == "__main__":
    if len(sys.argv) < 2 or any(a not in GROUPS for a in sys.argv[1:]):
        raise SystemExit(__doc__)
    for group in sys.argv[1:]:
        apply_group(group)
