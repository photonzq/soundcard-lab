"""The scope's rule for taking triggers follows the persistence (the user's decision): while the persistence is on,
every trigger whose trace does not overlap the one before waits in the queue; while it is off, one trigger waits at a
time and the frames after it decide the next, as before the persistence was built, so that traces may overlap.
Edits engine/src/trigger.h, trigger.cpp, live.h and live.cpp.

    python overlap_rule_engine.py <repository root>"""
import pathlib
import sys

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


edit("engine/src/trigger.h", [
    ("""// Triggered traces do not overlap: a trigger is accepted only if its trace starts at or after the end of the trace of
// the trigger accepted before it, and outside the holdoff, so that every frame belongs to at most one trace and the
// scope's persistence (persistence.h) counts each event once. Accepted triggers wait in a queue for their
// post-trigger frames; scope_feed returns them one per call in time order, so a caller that wants every trace calls it
// again until it returns false (notes/framework/interfaces.md, Section 24.1).
constexpr uint32_t kScopeQueue = 1024;
""", """// Which triggers become traces depends on every_trace (notes/framework/interfaces.md, Section 24.1). With every_trace
// (the persistence on), a trigger is accepted when it lies outside the holdoff and its trace starts at or after the end
// of the trace of the trigger accepted before it: traces do not overlap, every frame belongs to at most one trace, and
// the persistence (persistence.h) counts each event once; accepted triggers wait in a queue for their post-trigger
// frames, and scope_feed returns them one per call in time order, so a caller that wants every trace calls it again
// until it returns false. Without it (the default, for a scope that shows the newest trace), one trigger waits at a
// time: the triggers that come while it waits are passed over, and the frames after its trace has been taken decide
// the next one, so a trace may start inside the one before it.
constexpr uint32_t kScopeQueue = 1024;
"""),
    ("""    bool stopped;               // TRIG_SINGLE after accepting its trigger
""", """    bool stopped;               // TRIG_SINGLE after accepting its trigger
    bool every_trace;           // queue every non-overlapping trigger (the persistence) rather than one at a time
"""),
    ("""// Arm again: TRIG_SINGLE takes its next trace; any queued trigger is dropped.
void scope_arm(ScopeState* s);
""", """// Arm again: TRIG_SINGLE takes its next trace; any queued trigger is dropped.
void scope_arm(ScopeState* s);
// Every non-overlapping trigger (true, for the persistence) or one trigger at a time (false, as scope_init sets it).
void scope_every_trace(ScopeState* s, bool every);
"""),
])

edit("engine/src/trigger.cpp", [
    ("""// A trigger time t, in time order: accepted when it lies outside the holdoff, has pre_frames frames before it and its
// trace starts at or after the end of the previous accepted trace; then it waits in the queue.
static void accept(ScopeState* s, double t) {
    const ScopeConfig* c = &s->cfg;
    if (s->stopped) return;
    if (s->last_accepted >= 0.0 && t < s->last_accepted + static_cast<double>(c->holdoff)) return;
    if (t + 1.0 < static_cast<double>(c->pre_frames)) return;  // not enough frames before it
    const uint64_t start = static_cast<uint64_t>(std::floor(t)) + 1 - c->pre_frames;
    if (start < s->accepted_end) return;  // its trace would overlap the one before it
""", """void scope_every_trace(ScopeState* s, bool every) { s->every_trace = every; }

// A trigger time t, in time order: accepted when it lies outside the holdoff and has pre_frames frames before it, and
// then, with every_trace, when its trace starts at or after the end of the previous accepted trace, or without it, when
// no trigger waits; then it waits in the queue.
static void accept(ScopeState* s, double t) {
    const ScopeConfig* c = &s->cfg;
    if (s->stopped) return;
    if (!s->every_trace && s->q_count > 0) return;  // one trigger waits at a time
    if (s->last_accepted >= 0.0 && t < s->last_accepted + static_cast<double>(c->holdoff)) return;
    if (t + 1.0 < static_cast<double>(c->pre_frames)) return;  // not enough frames before it
    const uint64_t start = static_cast<uint64_t>(std::floor(t)) + 1 - c->pre_frames;
    if (s->every_trace && start < s->accepted_end) return;  // its trace would overlap the one before it
"""),
])

edit("engine/src/live.h", [
    ("""// most rate_hz times a second of capture while it changes. tag is any number the client chooses; the picture carries
// it back. Taking scope settings with another span or trigger position clears the picture.
""", """// most rate_hz times a second of capture while it changes. tag is any number the client chooses; the picture carries
// it back. Taking scope settings with another span or trigger position clears the picture. While the persistence is
// on, the scope takes every trigger whose trace does not overlap the one before; while it is off, one trigger at a time
// (trigger.h, scope_every_trace).
"""),
])

edit("engine/src/live.cpp", [
    ("""    L->scope_set = *s;
    scope_init(&L->scope, &s->scope);
    L->scope_on = true;
""", """    L->scope_set = *s;
    scope_init(&L->scope, &s->scope);
    scope_every_trace(&L->scope, L->persist_on);  // every trace for the persistence, else one trigger at a time
    L->scope_on = true;
"""),
    ("""        persist_free(&L->persist);  // the buffers (up to 80 MB) go when the persistence is off
        L->persist.generation = generation + 1;
        L->persist_on = false;
""", """        persist_free(&L->persist);  // the buffers (up to 80 MB) go when the persistence is off
        L->persist.generation = generation + 1;
        L->persist_on = false;
        scope_every_trace(&L->scope, false);  // one trigger at a time again: traces may overlap
"""),
    ("""    if (!persist_set(&L->persist, cfg, L->channels)) return false;
    L->persist_on = true;
""", """    if (!persist_set(&L->persist, cfg, L->channels)) return false;
    L->persist_on = true;
    scope_every_trace(&L->scope, true);  // every trigger whose trace does not overlap the one before
"""),
])
print("ok")
