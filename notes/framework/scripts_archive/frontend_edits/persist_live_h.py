import pathlib, sys
p = pathlib.Path(sys.argv[1])
s = p.read_bytes().decode("utf-8").replace("\r\n", "\n")
def rep(old, new):
    global s
    assert s.count(old) == 1, old[:60]
    s = s.replace(old, new)
rep("""//   - a scope trace whenever the trigger state machine has one (at most one per call): the frames of the trace,
//     reduced to minimum-maximum pairs if they are more than max_points, with x0 = (first_index - trigger_time) / fs;
""", """//   - the newest scope trace the trigger state machine has given since the previous call: the frames of the trace,
//     reduced to minimum-maximum pairs if they are more than max_points, with x0 = (first_index - trigger_time) / fs;
//     every trace it gives, not only the newest, goes into the persistence picture (persistence.h) when that is on,
//     which is published at most at its snapshot rate;
""")
rep("""#include "meters.h"
""", """#include "meters.h"
#include "persistence.h"
""")
rep("""    bool filtered_active;  // a filter is set on some channel: results of the filtered stream say so (RESF_FILTERED)
};
""", """    bool filtered_active;  // a filter is set on some channel: results of the filtered stream say so (RESF_FILTERED)
    // The scope's persistence (persistence.h; interfaces.md, Section 23).
    bool persist_ready;          // the slot exists (live_persist_init)
    bool persist_on;
    Persist persist;
    uint32_t persist_slot;
    uint64_t persist_every;      // frames of capture between snapshots
    uint64_t persist_last;       // capture index of the latest snapshot
    bool persist_due;            // a snapshot goes out at the next poll, whatever the rate (after a setting)
    bool persist_dirty;          // traces counted since the latest snapshot
    double persist_last_fade;    // the fade of the latest snapshot
    double persist_tag;          // the client's number for its latest setting
    uint64_t persist_lost;       // traces not counted because their frames were overwritten or contain a break
};
""")
rep("""// Read, process and publish; returns the number of results published.
uint32_t live_poll(Live* L);

// Results of a capture stream, including the completed FRA run and the input filter.
constexpr uint32_t kLiveSlots = 7;
""", """// The scope's persistence (interfaces.md, Section 23): live_persist_init checks the slot (kind RES_PERSIST, room for
// the largest picture of min(channels, kPersistMaxChannels) channels); live_set_persist then takes the settings
// (PERSIST_ON in cfg->flags; without it the persistence is off and its buffers freed), clears the picture and
// publishes it at the next poll; afterwards every trace the scope takes is counted, and the picture is published at
// most rate_hz times a second of capture while it changes. tag is any number the client chooses; the picture carries
// it back. Taking scope settings with another span or trigger position clears the picture.
bool live_persist_init(Live* L, uint32_t persist_slot);
bool live_set_persist(Live* L, const PersistConfig* cfg, double rate_hz, double tag);

// Read, process and publish; returns the number of results published.
uint32_t live_poll(Live* L);

// Results of a capture stream, including the completed FRA run, the input filter and the scope's persistence.
constexpr uint32_t kLiveSlots = 8;
""")
rep("""    out[kFilterSlot] = {RES_FILTER, stream_slot, channels, 2 * kFilterColumns, "filter"};
}""", """    out[kFilterSlot] = {RES_FILTER, stream_slot, channels, 2 * kFilterColumns, "filter"};
    out[kPersistSlot] = {RES_PERSIST, stream_slot, channels < kPersistMaxChannels ? channels : kPersistMaxChannels,
                         kPersistMaxWidth * kPersistMaxHeight / 4, "persist"};
}""")
p.write_bytes(s.replace("\n", "\r\n").encode("utf-8"))
print("ok")
