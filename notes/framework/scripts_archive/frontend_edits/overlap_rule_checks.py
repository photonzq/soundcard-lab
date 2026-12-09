"""dsp_checks.cpp: the scope's two rules for taking triggers. Normal mode with one trigger at a time (the persistence
off) gives one trace per block of 480 frames, 100 in 1 s, as before the persistence was built; with every trace (the
persistence on) a trace at every trigger whose trace does not overlap the one before; the persistence's checks of every
trigger in one piece set every_trace, and one trigger at a time gives one trace from such a piece.

    python overlap_rule_checks.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
p = root / "notes/framework/scripts_archive/engine_diagnostics/dsp_checks.cpp"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")


def rep(old, new, count=1):
    global s
    assert s.count(old) == count, (old[:70], s.count(old))
    s = s.replace(old, new)


rep("""    // Scope modes on the clean sine, fed in blocks of 480 frames: normal mode takes a trace at every trigger whose trace
    // does not overlap the one before (holdoff 0; a span of two periods takes every other trigger); auto mode without
    // a trigger in sight (level above the signal) gives untriggered traces.
""", """    // Scope modes on the clean sine, fed in blocks of 480 frames. Normal mode with one trigger at a time (the
    // persistence off) takes the first trigger of a block and passes over the others that come while it waits, one
    // trace per block; with every trace (the persistence on) it takes every trigger whose trace does not overlap the one
    // before (holdoff 0; a span of two periods takes every other trigger). Auto mode without a trigger in sight (level
    // above the signal) gives untriggered traces.
""")
rep("""    int counts[3] = {0, 0, 0};
""", """    int counts[4] = {0, 0, 0, 0};  // normal one at a time, single, auto, normal every trace
""")
rep("""    for (int mode = 0; mode < 3; ++mode) {
        ScopeState s;
        sc.mode = mode == 0 ? TRIG_NORMAL : (mode == 1 ? TRIG_SINGLE : TRIG_AUTO);
        sc.trigger.level = mode == 2 ? 0.9 : 0.0;  // auto: the level is never reached
        scope_init(&s, &sc);
""", """    for (int mode = 0; mode < 4; ++mode) {
        ScopeState s;
        sc.mode = mode == 1 ? TRIG_SINGLE : (mode == 2 ? TRIG_AUTO : TRIG_NORMAL);
        sc.trigger.level = mode == 2 ? 0.9 : 0.0;  // auto: the level is never reached
        scope_init(&s, &sc);
        scope_every_trace(&s, mode == 3);
""")
rep("""    std::printf("  (traces in 1 s: normal %d, single %d, auto without triggers %d)\\n", counts[0], counts[1], counts[2]);
    check("scope, normal mode: a trace at every trigger whose trace does not overlap the one before", counts[0], by_rule,
          0);
""", """    std::printf("  (traces in 1 s: normal %d one trigger at a time and %d every trace, single %d, auto without triggers "
                "%d)\\n", counts[0], counts[3], counts[1], counts[2]);
    check("scope, normal mode, one trigger at a time: one trace per block of 480 frames, here 100", counts[0], 100, 0);
    check("scope, normal mode, every trace: a trace at every trigger whose trace does not overlap the one before",
          counts[3], by_rule, 0);
""")
# the persistence's checks of every trigger in one piece
rep("""    ScopeState s;
    scope_init(&s, &sc);
    double worst = 0.0;
""", """    ScopeState s;
    scope_init(&s, &sc);
    double worst = 0.0;
    check("one trigger at a time: one trace from one piece of 1 s", traces_in_one_piece(&s, sine.data(), n, &worst), 1,
          0);
    scope_init(&s, &sc);
    scope_every_trace(&s, true);
""")
rep("""    sc.trigger.ref_delta = 0.25;
    scope_init(&s, &sc);
""", """    sc.trigger.ref_delta = 0.25;
    scope_init(&s, &sc);
    scope_every_trace(&s, true);
""")
rep("""    // Every trigger in a piece becomes a trace, however many there are: 1 s of a 1 kHz sine fed as one piece has its
    // rising zero crossings at 48 m frames, m = 1 .. 999; with a span of 24 frames (half a period) no two traces
    // overlap, so all 999 are taken, although the detector reports 64 triggers per scan.
""", """    // With every trace (the persistence on), every trigger in a piece becomes a trace, however many there are: 1 s of a
    // 1 kHz sine fed as one piece has its rising zero crossings at 48 m frames, m = 1 .. 999; with a span of 24 frames
    // (half a period) no two traces overlap, so all 999 are taken, although the detector reports 64 triggers per scan.
    // With one trigger at a time the first is taken and the others in the piece are passed over.
""")
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("ok")
