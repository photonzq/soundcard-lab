import pathlib, sys
root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        assert s.count(old) == 1, (rel, old[:70])
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


edit("engine/src/command_ring.h", [(
    """    CMD_SPECTRUM_HOLD = 38,
""", """    CMD_SPECTRUM_HOLD = 38,
    // The scope's persistence (Section 23): iargs[0] width, [1] height (pixels), [2] PersistFlags (bit 0 on, bit 1 per
    // sample, bit 2 length in seconds), [3] the channels (bit c: channel c) whose level range args[2] .. args[3] (FS)
    // becomes; args[0] the length (records or seconds; 0 or less: infinite), [1] snapshots per second, [4] a tag the
    // pictures carry back. Every setting clears the picture.
    CMD_PERSIST_SET = 39,
""")])

edit("engine/apps/engine_main.cpp", [
    ("""    case CMD_SPECTRUM_HOLD: return "SPECTRUM_HOLD";
""", """    case CMD_SPECTRUM_HOLD: return "SPECTRUM_HOLD";
    case CMD_PERSIST_SET: return "PERSIST_SET";
"""),
    ("""    double meters_interval = 0.1;  // the meters' update interval, kept across a reopen of the input (Section 19)
""", """    double meters_interval = 0.1;  // the meters' update interval, kept across a reopen of the input (Section 19)
    // The scope's persistence as the last PERSIST_SET left it, set again after a reopen of the input (Section 23).
    PersistConfig persist_keep = {};
    for (uint32_t c = 0; c < kPersistMaxChannels; ++c) {
        persist_keep.y_min[c] = -1.0f;
        persist_keep.y_max[c] = 1.0f;
    }
    double persist_rate = 10.0, persist_tag = 0.0;
"""),
    ("""        if (!live_meters_init(&live, kMetersSlot, meters_interval))  // the meters (Section 19)
            std::printf("meters could not be set up\\n");
""", """        if (!live_meters_init(&live, kMetersSlot, meters_interval))  // the meters (Section 19)
            std::printf("meters could not be set up\\n");
        if (!live_persist_init(&live, kPersistSlot))  // the scope's persistence (Section 23)
            std::printf("scope persistence could not be set up\\n");
        else if ((persist_keep.flags & PERSIST_ON) && !live_set_persist(&live, &persist_keep, persist_rate, persist_tag))
            std::printf("scope persistence could not be set again\\n");
"""),
    ("""            case CMD_SCOPE_ARM:
            case CMD_SCOPE_OFF:
                if (!live_ready) {""", """            case CMD_PERSIST_SET: {
                if (!live_ready) {
                    fail(r, &status, 1, "no input stream");
                    break;
                }
                PersistConfig c = persist_keep;
                c.width = static_cast<uint32_t>(r->iargs[0]);
                c.height = static_cast<uint32_t>(r->iargs[1]);
                c.flags = static_cast<uint32_t>(r->iargs[2]) & (PERSIST_ON | PERSIST_PER_SAMPLE | PERSIST_SECONDS);
                c.length = r->args[0];
                const uint64_t mask = static_cast<uint64_t>(r->iargs[3]);
                const double rate = r->args[1] > 0.0 ? r->args[1] : 10.0;
                if (c.flags & PERSIST_ON) {
                    if (c.width < kPersistMinSize || c.width > kPersistMaxWidth || c.width % 4 != 0 ||
                        c.height < kPersistMinSize || c.height > kPersistMaxHeight) {
                        DETAIL("requested: %u x %u pixels; allowed: width %u to %u in steps of 4, height %u to %u",
                               c.width, c.height, kPersistMinSize, kPersistMaxWidth, kPersistMinSize,
                               kPersistMaxHeight);
                        fail(r, &status, 3, "persistence size out of range");
                        break;
                    }
                    if (!std::isfinite(c.length)) {
                        fail(r, &status, 3, "persistence length not a number");
                        break;
                    }
                    if (!(rate >= 0.5 && rate <= 100.0)) {
                        DETAIL("requested: %g snapshots per second; allowed: 0.5 to 100", rate);
                        fail(r, &status, 3, "persistence rate out of range");
                        break;
                    }
                    if (mask != 0 && !(r->args[2] < r->args[3] && std::isfinite(r->args[2]) &&
                                       std::isfinite(r->args[3]))) {
                        DETAIL("requested: levels %g to %g FS; the lower must be below the upper", r->args[2],
                               r->args[3]);
                        fail(r, &status, 3, "persistence level range empty");
                        break;
                    }
                }
                for (uint32_t k = 0; k < kPersistMaxChannels; ++k)
                    if (mask & (uint64_t{1} << k)) {
                        c.y_min[k] = static_cast<float>(r->args[2]);
                        c.y_max[k] = static_cast<float>(r->args[3]);
                    }
                if (!live_set_persist(&live, &c, rate, r->args[4])) {
                    fail(r, &status, 3, "persistence could not be set (memory or slot)");
                    break;
                }
                persist_keep = c;
                persist_rate = rate;
                persist_tag = r->args[4];
                r->results[0] = static_cast<double>(live.persist.generation);
                reply(r, 0, (c.flags & PERSIST_ON) ? "persistence set" : "persistence off");
                break;
            }
            case CMD_SCOPE_ARM:
            case CMD_SCOPE_OFF:
                if (!live_ready) {"""),
])
print("ok")
