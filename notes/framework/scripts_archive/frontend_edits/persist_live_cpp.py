import pathlib, sys
p = pathlib.Path(sys.argv[1])
s = p.read_bytes().decode("utf-8").replace("\r\n", "\n")


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new)


rep("""    std::free(L->bins);
    std::free(L->cross);
    if (L->welch_ready) welch_free(&L->welch);
    std::memset(L, 0, sizeof(*L));
}
""", """    std::free(L->bins);
    std::free(L->cross);
    if (L->welch_ready) welch_free(&L->welch);
    persist_free(&L->persist);
    std::memset(L, 0, sizeof(*L));
}
""")

rep("""    L->scope_set = *s;
    scope_init(&L->scope, &s->scope);
    L->scope_on = true;
    return true;
}
""", """    // The persistence picture's columns are the span from the trace's start: another span or trigger position makes
    // its traces incomparable with the counted ones, so the picture starts again (other settings keep it).
    const uint64_t pre = s->scope.pre_frames < s->scope.span ? s->scope.pre_frames : s->scope.span;
    const bool same_axis = L->scope_on && L->scope.cfg.span == s->scope.span && L->scope.cfg.pre_frames == pre;
    L->scope_set = *s;
    scope_init(&L->scope, &s->scope);
    L->scope_on = true;
    if (L->persist_on && !same_axis) {
        persist_clear(&L->persist);
        L->persist_due = true;
    }
    return true;
}

bool live_persist_init(Live* L, uint32_t persist_slot) {
    const ResultsHeader* h = static_cast<const ResultsHeader*>(L->res);
    const uint32_t ch = L->channels < kPersistMaxChannels ? L->channels : kPersistMaxChannels;
    if (persist_slot >= h->slot_count || h->slots[persist_slot].kind != RES_PERSIST ||
        h->slots[persist_slot].max_channels < ch ||
        h->slots[persist_slot].max_points < kPersistMaxWidth * kPersistMaxHeight / 4)
        return false;
    L->persist_slot = persist_slot;
    L->persist_ready = true;
    return true;
}

bool live_set_persist(Live* L, const PersistConfig* cfg, double rate_hz, double tag) {
    if (!L->persist_ready) return false;
    if (!(cfg->flags & PERSIST_ON)) {
        const uint32_t generation = L->persist.generation;
        persist_free(&L->persist);  // the buffers (up to 80 MB) go when the persistence is off
        L->persist.generation = generation + 1;
        L->persist_on = false;
        L->persist_tag = tag;
        return true;
    }
    if (!(rate_hz >= 0.5 && rate_hz <= 100.0)) return false;
    if (!persist_set(&L->persist, cfg, L->channels)) return false;
    L->persist_on = true;
    L->persist_every = static_cast<uint64_t>(L->fs / rate_hz);
    if (L->persist_every == 0) L->persist_every = 1;
    L->persist_due = true;
    L->persist_dirty = false;
    L->persist_last_fade = 1.0;
    L->persist_tag = tag;
    L->persist_lost = 0;
    return true;
}
""")

rep("""static void queue_triggered_spectrum(Live* L, const ScopeTrace& trace) {""",
    """// Count one trace into the persistence picture: its frames from the ring (each channel's, up to the picture's), or
// nothing when they overlap the trace counted before (no copy is made then), were overwritten or contain a break.
static void persist_trace(Live* L, const ScopeTrace& t) {
    Persist* p = &L->persist;
    if (t.first_index < p->last_end) {
        ++p->skipped;
        return;
    }
    const bool broken = L->last_break != UINT64_MAX && L->last_break > t.first_index &&
                        L->last_break < t.first_index + t.frames;
    LossyCopy c = {};
    if (!broken) {
        const uint64_t K = L->in->hdr->largest_write_frames;
        c = ring_copy_lossy(&L->in->ring, t.first_index, t.frames, K, L->trace);
    }
    if (broken || c.frames != t.frames || c.first_index != t.first_index) {
        ++L->persist_lost;
        return;
    }
    if (persist_add(p, L->trace, L->channels, t.first_index, t.frames, t.trigger_time, L->scope.cfg.pre_frames,
                    L->scope.cfg.span, L->fs))
        L->persist_dirty = true;
}

// Publish the persistence picture: each channel's bytes, then the metadata at byte 152 (PersistResultInfo).
static void publish_persist(Live* L, uint64_t newest) {
    const Persist* p = &L->persist;
    const uint32_t W = p->cfg.width, H = p->cfg.height;
    const double fade = persist_fade(p, static_cast<double>(newest) / L->fs);
    ResultBuffer* b = results_begin(L->res, L->persist_slot);
    uint8_t* v = reinterpret_cast<uint8_t*>(results_values(b));
    for (uint32_t c = 0; c < p->channels; ++c) persist_encode(p, c, fade, v + static_cast<uint64_t>(c) * W * H);
    uint32_t flags = 0;
    if (L->filtered_active) flags |= RESF_FILTERED;
    if (L->scope.stopped) flags |= RESF_STOPPED;
    b->kind = RES_PERSIST;
    b->channels = p->channels;
    b->points = W * H / 4;
    b->flags = flags;
    b->first_index = 0;
    b->end_index = p->last_end;
    b->trigger_time = 0.0;
    const double span = static_cast<double>(L->scope.cfg.span);
    b->x0 = -static_cast<double>(L->scope.cfg.pre_frames) / L->fs;
    b->dx = span / W / L->fs;
    b->sample_rate = L->fs;
    b->trigger_channel = L->scope_set.scope.trigger.channel;
    b->trace_frames = L->scope.cfg.span;
    PersistResultInfo info = {};
    info.width = W;
    info.height = H;
    info.flags = p->cfg.flags;
    info.generation = p->generation;
    info.records = p->records;
    info.skipped = p->skipped + L->persist_lost;
    info.length = p->cfg.length > 0.0 ? p->cfg.length : 0.0;
    info.fade = fade;
    info.tag = L->persist_tag;
    info.dropped = L->scope.dropped;
    std::memcpy(reinterpret_cast<uint8_t*>(b) + 152, &info, sizeof(info));
    results_publish(L->res, L->persist_slot, b);
    L->persist_last = newest;
    L->persist_due = false;
    L->persist_dirty = false;
    L->persist_last_fade = fade;
}

static void queue_triggered_spectrum(Live* L, const ScopeTrace& trace) {""")

rep("""    ReadResult r = reader_poll(&L->reader);
    const uint64_t newest = r.first_index + r.frames;
    const uint32_t ch = L->channels;
    ScopeTrace t;
""", """    ReadResult r = reader_poll(&L->reader);
    const uint64_t newest = r.first_index + r.frames;
    const uint32_t ch = L->channels;
    ScopeTrace t, last = {};
    bool have_last = false;
    // Every trace the scope gives: counted into the persistence picture and offered to the triggered spectrum; only the
    // newest of the call is published as the scope's trace (a page shows only the newest anyway).
    auto take = [&](const ScopeTrace& tr) {
        if (L->persist_on) persist_trace(L, tr);
        queue_triggered_spectrum(L, tr);
        last = tr;
        have_last = true;
    };
""")

rep("""        if (L->scope_on) {
            const uint32_t tc = L->scope_set.scope.trigger.channel;
            if (scope_feed(&L->scope, data + tc, ch, pc->first_index, pc->frames, !pc->after_break, newest, &t)) {
                publish_scope(L, &t);
                ++published;
                queue_triggered_spectrum(L, t);
            }
        }
    }
    if (L->scope_on) {  // a trace whose post-trigger frames have now arrived, or an auto or free-running trace
        if (scope_feed(&L->scope, nullptr, 1, newest, 0, true, newest, &t)) {
            publish_scope(L, &t);
            ++published;
            queue_triggered_spectrum(L, t);
        }
    }
""", """        if (L->scope_on) {  // the piece's triggers, then every trace that is ready (scope_feed gives one per call)
            const uint32_t tc = L->scope_set.scope.trigger.channel;
            const uint64_t end = pc->first_index + pc->frames;
            bool got = scope_feed(&L->scope, data + tc, ch, pc->first_index, pc->frames, !pc->after_break, newest, &t);
            while (got) {
                take(t);
                got = scope_feed(&L->scope, nullptr, 1, end, 0, true, newest, &t);
            }
        }
    }
    if (L->scope_on) {  // traces whose post-trigger frames have now arrived, or an auto or free-running trace
        while (scope_feed(&L->scope, nullptr, 1, newest, 0, true, newest, &t)) take(t);
    }
    if (have_last) {
        publish_scope(L, &last);
        ++published;
    }
    if (L->persist_on) {
        // A snapshot after a setting, and then at most at the rate: while traces come in, and in seconds while the
        // picture still fades (its brightest pixel above half a step of 255).
        const bool fading = (L->persist.cfg.flags & PERSIST_SECONDS) && L->persist.records > 0 &&
                            L->persist_last_fade > 1.0 / (510.0 * 510.0);
        if (L->persist_due || ((L->persist_dirty || fading) && newest >= L->persist_last + L->persist_every)) {
            publish_persist(L, newest);
            ++published;
        }
    }
""")
p.write_bytes(s.replace("\n", "\r\n").encode("utf-8"))
print("ok")
