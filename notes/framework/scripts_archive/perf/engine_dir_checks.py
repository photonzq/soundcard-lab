"""Checks of the directory's withdrawal: platform_checks (check_engine_directory: published under a test name, a client
holding it reads process 0 after the withdrawal, the name gone for new clients, an entry naming another engine left
as it is), engine_link_check (a directory naming process 0 is refused); shm.h's comment on the directory's name.

    python engine_dir_checks.py REPOSITORY_ROOT"""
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


edit("engine/src/shm.h", [(
"""// the directory mapping, which a client may still hold from an earlier run. On Linux shm_close leaves its name in
// place, as a client's handle keeps the mapping on Windows, so that a client holding it sees the next engine's entry.""",
"""// the directory mapping, which a client may still hold from an earlier run. On Linux shm_close leaves its name in
// place, as a client's handle keeps the mapping on Windows, so that a client holding it sees the next engine's entry;
// the engine removes the directory's name itself when it stops (engine_dir_withdraw).""")])

P = "notes/framework/scripts_archive/engine_diagnostics/platform_checks.cpp"
edit(P, [
("""// prefix, the clocks, whether a process runs, UTF-8 and wide strings, the shared memory (create, open, refuse a name
// that exists, remove the name at close) and, on Linux, the removal of stale objects and the stop signals.""",
 """// prefix, the clocks, whether a process runs, UTF-8 and wide strings, the shared memory (create, open, refuse a name
// that exists, remove the name at close), the engine's directory withdrawn at the engine's stop and, on Linux, the
// removal of stale objects and the stop signals."""),
("""#include "platform.h"
#include "shm.h"
""", """#include "engine_dir.h"
#include "platform.h"
#include "shm.h"
"""),
("""int main() {
    check_names_and_clocks();
    check_strings();
    check_shared_memory();""", """// The engine's directory (interfaces.md, Section 3) under a test name: published, then withdrawn as the engine does
// when it stops. A client still holding it reads process number 0, and once every holder has closed it the name is
// gone for new clients (on Linux the withdrawal removes it at once); an entry that names another engine is left.
static void check_engine_directory() {
    char err[160] = {};
    char name[96];
    std::snprintf(name, sizeof(name), "%s-chkengdir-%u", plat_name_prefix(), plat_pid());
    SharedMapping m{}, client{};
    const bool pub = engine_dir_publish_at(&m, name, plat_pid(), 1, "control-name", "command-name", err, sizeof(err));
    check("the directory published under a test name", pub ? 1 : 0, 1, 0);
    if (!pub) return;
    const bool held = shm_open_existing(&client, name, err, sizeof(err));
    check("a client opens it", held ? 1 : 0, 1, 0);
    if (held)
        check("the client reads this engine's process number",
              static_cast<const EngineDirectory*>(client.base)->engine_pid, plat_pid(), 0);
    engine_dir_withdraw(&m, plat_pid());
    if (held) {
        check("withdrawn: the client still holding it reads process number 0",
              static_cast<const EngineDirectory*>(client.base)->engine_pid, 0, 0);
        shm_close(&client);
    }
    SharedMapping again{};
    const bool reopened = shm_open_existing(&again, name, err, sizeof(err));
    check("withdrawn, and closed by its holders: the name is gone for new clients (1 = gone)", reopened ? 0 : 1, 1, 0);
    if (reopened) shm_close(&again);

    // An entry that names another engine is left as it is (a client holds it, so that it outlives the withdrawal).
    SharedMapping other{}, look{};
    const bool pub2 = engine_dir_publish_at(&other, name, kNoSuchPid, 2, "control-other", "command-other", err,
                                            sizeof(err));
    const bool held2 = pub2 && shm_open_existing(&look, name, err, sizeof(err));
    check("a directory naming another engine, and a client holding it", held2 ? 1 : 0, 1, 0);
    if (pub2) engine_dir_withdraw(&other, plat_pid());
    if (held2) {
        check("withdrawn by this engine: the other engine's process number stays",
              static_cast<const EngineDirectory*>(look.base)->engine_pid, kNoSuchPid, 0);
#if !defined(_WIN32)
        SharedMapping still{};
        const bool named = shm_open_existing(&still, name, err, sizeof(err));
        check("  and on Linux its name stays (1 = stays)", named ? 1 : 0, 1, 0);
        if (named) shm_close(&still);
#endif
        shm_close(&look);
    }
#if !defined(_WIN32)
    shm_unlink(name);
#endif
}

int main() {
    check_names_and_clocks();
    check_strings();
    check_shared_memory();
    check_engine_directory();"""),
])

edit("gateway/checks/engine_link_check.cpp", [
("""// (a child process stands in for it and is killed); and the link refuses an engine whose process does not run, as a
// killed engine's leftover mappings on Linux.""",
 """// (a child process stands in for it and is killed); and the link refuses an engine whose process does not run, as a
// killed engine's leftover mappings on Linux, and a directory naming process 0, which an engine writes when it stops."""),
("""    // An engine whose process does not exist, as the mappings a killed engine leaves on Linux: a pid no process has (on""",
 """    // A directory naming process 0, as an engine leaves it when it stops (engine_dir_withdraw): no engine.
    std::printf("a directory naming process 0 (an engine that stopped)\\n");
    clear_names();
    {
        StandIn s;
        if (!s.init(pid)) {
            check("stand-in engine created", 0, 1, 0);
        } else {
            s.name(s.ctl, 0);
            char err[160] = {};
            EngineLink* e = engine_connect("linkcheck", err, sizeof(err));
            check(std::string("the link refuses it (1 = refused") + (e ? ")" : std::string(": ") + err + ")"),
                  e ? 0 : 1, 1, 0);
            if (e) engine_close(e);
        }
    }

    // An engine whose process does not exist, as the mappings a killed engine leaves on Linux: a pid no process has (on"""),
])
