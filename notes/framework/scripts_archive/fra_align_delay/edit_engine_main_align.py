import sys
p = sys.argv[1]
raw = open(p, "rb").read()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")

def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        raise SystemExit(f"expected {count} of {old[:60]!r}, found {n}")
    s = s.replace(old, new)

rep('    case CMD_FRA_SWEEP_START: return "FRA_SWEEP_START";\n',
    '    case CMD_FRA_SWEEP_START: return "FRA_SWEEP_START";\n    case CMD_FRA_ALIGN: return "FRA_ALIGN";\n')
rep('''            if (settling && (r->code == CMD_TONE_SET || r->code == CMD_SOURCE_SET ||
                             r->code == CMD_FRA_START || r->code == CMD_FRA_SWEEP_START)) {''',
    '''            if (settling && (r->code == CMD_TONE_SET || r->code == CMD_SOURCE_SET ||
                             r->code == CMD_FRA_START || r->code == CMD_FRA_SWEEP_START ||
                             (r->code == CMD_FRA_ALIGN && r->iargs[0] == 1))) {''')
# the streams' keys before a run (framework_plan.md, Section 89)
rep('''    int fra_owner = -1;
    auto fail = [](CommandRecord* r, uint32_t* status, int32_t code, const char* text) {''',
    '''    int fra_owner = -1;
    // The input and output streams' generation and session (StreamStatus): the FRA keeps a delay alignment for these
    // (framework_plan.md, Section 89). Only while both streams are open.
    auto fra_keys = [&]() {
        FraStreamKeys k;
        if (in.slot >= 0 && rslot >= 0) {
            k.in_generation = host_status(&host, in.slot)->generation;
            k.in_session = host_status(&host, in.slot)->session;
            k.out_generation = host_status(&host, rslot)->generation;
            k.out_session = host_status(&host, rslot)->session;
        }
        return k;
    };
    auto fail = [](CommandRecord* r, uint32_t* status, int32_t code, const char* text) {''')
rep('''                fra.stop_generation = seen_stop;
                fra.results = host.results;  // the worker publishes the result so far into the run's slot (Section 13.2)
                fra.filtered_input = use_filtered;  // before the worker starts: its partial results carry the flag''',
    '''                fra.stop_generation = seen_stop;
                fra.results = host.results;  // the worker publishes the result so far into the run's slot (Section 13.2)
                fra.filtered_input = use_filtered;  // before the worker starts: its partial results carry the flag
                fra.keys = fra_keys();  // a stepped run without a reference input uses the alignment kept for these''')
handler = '''            case CMD_FRA_ALIGN: {
                // The FRA's delay alignment (framework_plan.md, Section 89; interfaces.md, Section 13.5): iargs[0] 0
                // reads the alignment kept for the streams open now, 1 measures one, 2 forgets it.
                const int64_t action = r->iargs[0];
                if (action == 0) {
                    const FraAlignment* a = live_ready && in.slot >= 0 && rslot >= 0 ? fra_alignment_now(fra, fra_keys())
                                                                                        : nullptr;
                    const double none = std::numeric_limits<double>::quiet_NaN();
                    r->results[0] = a ? a->offset_frames : none;
                    r->results[1] = a ? a->quality : none;
                    r->results[2] = a ? std::chrono::duration<double>(std::chrono::steady_clock::now() - a->at).count()
                                      : none;
                    r->results[3] = a ? static_cast<double>(a->output) + 256.0 * a->response +
                                        65536.0 * (a->filtered ? 1 : 0) + 131072.0 * (a->by_run ? 1 : 0) +
                                        262144.0 * std::llround(1000.0 * a->seconds)
                                      : 0.0;
                    reply(r, 0, a ? "delay kept" : "no delay kept");
                    break;
                }
                if (action == 2) {
                    fra_alignment_forget(fra);
                    reply(r, 0, "delay forgotten");
                    break;
                }
                if (action != 1) {
                    fail(r, &status, 3, "unknown alignment action");
                    break;
                }
                if (!live_ready || rslot < 0) {
                    fail(r, &status, 1, "FRA needs input and output");
                    break;
                }
                if (in.end.load() >= 0 || !output_running()) {
                    fail(r, &status, 1, in.end.load() >= 0 ? "input device disconnected"
                                                           : "output device disconnected");
                    break;
                }
                if (fra.worker.joinable()) {
                    fail(r, &status, 6, "an FRA sweep is running");
                    break;
                }
                FraSettings cfg = {};
                cfg.level_dbfs = r->args[0];
                cfg.response = r->iargs[2];
                cfg.reference = -1;
                {  // iargs[1] as code 70's: the output, a mask of outputs in bits 32 to 63, the filtered input in bit 16
                    const uint64_t packed = static_cast<uint64_t>(r->iargs[1]);
                    const uint32_t mask = static_cast<uint32_t>(packed >> 32);
                    cfg.output = static_cast<int64_t>(packed & 0xFFu);
                    if (mask != 0) {
                        cfg.output_mask = mask;
                        uint32_t lowest = 0;
                        while (!(mask >> lowest & 1u)) ++lowest;
                        cfg.output = lowest;
                    }
                }
                const uint64_t search = rcfg.queue_frames + rs.buffer_frames + in.ws.buffer_frames +
                                        static_cast<uint64_t>(0.5 * fs_out);
                auto& capture = host.slots[in.slot];
                const bool use_filtered = ((static_cast<uint64_t>(r->iargs[1]) >> 16) & 1u) && capture.has_filter;
                StreamViews& fra_in = use_filtered ? capture.fviews : capture.views;
                fra.stop_generation = seen_stop;
                fra.results = host.results;
                fra.filtered_input = use_filtered;
                fra.keys = fra_keys();
                auto& output = host.slots[rslot];
                const char* why = fra_align_start(fra, cfg, r->args[1], staging, *queue, fra_in, output.views,
                                                  output.output.counters, limit, search, &gfbank);
                if (why) {
                    DETAIL("requested: delay alignment, %g s at %g dBFS; output %lld, outputs mask 0x%x, response "
                           "input %lld; level limit %.2f dBFS", r->args[1], cfg.level_dbfs,
                           static_cast<long long>(cfg.output), cfg.output_mask, static_cast<long long>(cfg.response),
                           20.0 * std::log10(limit));
                    DETAIL("input stream %u Hz, %u channels, ring %llu frames", fra_in.hdr->sample_rate,
                           fra_in.ring.channels, static_cast<unsigned long long>(fra_in.ring.capacity));
                    fail(r, &status, 3, why);
                    break;
                }
                fra_owner = static_cast<int>(r->client);
                r->results[0] = static_cast<double>(fra.id);
                r->results[1] = fra.total;
                reply(r, 0, kFraAligning);
                break;
            }
            case CMD_FRA_CANCEL:
'''
rep('            case CMD_FRA_CANCEL:\n', handler)
# the read is a poll: not logged when it succeeds
rep('''            const bool quiet = (r->code == CMD_PING || r->code == CMD_SOURCE_STATUS || r->code == CMD_FRA_STATUS ||
                                r->code == CMD_HARMONICS_MEASURE) &&''',
    '''            const bool quiet = (r->code == CMD_PING || r->code == CMD_SOURCE_STATUS || r->code == CMD_FRA_STATUS ||
                                r->code == CMD_HARMONICS_MEASURE || (r->code == CMD_FRA_ALIGN && r->iargs[0] == 0)) &&''')
out = s.replace("\n", "\r\n") if crlf else s
open(p, "wb").write(out.encode("utf-8"))
print("ok, crlf" if crlf else "ok, lf")
