"""gateway/src/gw.h and gw_core.cpp: a heartbeat that lapses while the same engine process still runs (engine_same_runs)
keeps the link and the settings; the gateway says it waits and carries on when the beats come back. Only an engine
that stopped or was replaced is let go.

    python engine_wait_loop.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

root = Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if new in s:
            continue
        assert s.count(old) == 1, (rel, old[:70])
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


edit("gateway/src/gw.h", [
("""    std::shared_ptr<EngineLink> engine;  // null while no engine is found
""", """    std::shared_ptr<EngineLink> engine;  // null while no engine is found
    double engine_quiet_since = 0.0;     // when the engine's heartbeat lapsed while its process ran on; 0 while it beats
"""),
])

edit("gateway/src/gw_core.cpp", [
("""void gw_set_engine(std::shared_ptr<EngineLink> engine) {
    g_stop_engine.store(engine, std::memory_order_release);
    G->engine = std::move(engine);
}""", """void gw_set_engine(std::shared_ptr<EngineLink> engine) {
    g_stop_engine.store(engine, std::memory_order_release);
    G->engine = std::move(engine);
    G->engine_quiet_since = 0.0;
}"""),
("""        if (G->engine) {
            if (!engine_alive(G->engine.get())) {
                disconnect_engine("the engine stopped (its heartbeat stopped)");
            } else {
                if (t >= t_check) {""", """        if (G->engine) {
            if (!engine_alive(G->engine.get())) {
                // A heartbeat that lapses while the same engine process still runs and the directory still names it
                // belongs to an engine that is busy or paused, not gone: the gateway keeps the link and the settings
                // the engine holds, and waits. Only an engine that stopped or was replaced is let go; the next one
                // found gets every setting again (interfaces.md, Section 8).
                if (!engine_same_runs(G->engine.get())) {
                    disconnect_engine("the engine stopped (its heartbeat stopped)");
                } else if (G->engine_quiet_since == 0.0) {
                    G->engine_quiet_since = t;
                    gw_set_status("the engine is not answering; waiting for it, settings kept", "warning");
                }
            } else {
                if (G->engine_quiet_since != 0.0) {  // the status follows the stream again at the next check
                    gw_log("the engine answers again after %.1f s; its settings kept", t - G->engine_quiet_since);
                    G->engine_quiet_since = 0.0;
                    t_check = 0.0;
                }
                if (t >= t_check) {"""),
])
