"""One-off edit of gateway/src/gw_core.cpp, the user's choice after plan Section 161.6 ("just say engine seems not
started, not as an error"): until this gateway has found an engine, a look that finds no engine directory sets the
status "engine seems not started" at the level warning, with "no engine directory" as its detail, instead of "no engine
running (no engine directory)" as an error. A page shows a status of the level warning in the caution colour; one of
the level ok it would not show at all. Once an engine has been found, a missing directory means the engine has gone,
and the error stays, as do the other failures to connect.

    python edit_status_not_started.py FILE

FILE is gw_core.cpp's path (the working file, or a copy of HEAD's text for the commit). The old text must occur once.
"""
import sys

OLD = """static void connect_engine() {
    char err[160];
    EngineLink* e = engine_connect("gateway", err, sizeof(err));
    if (e == nullptr) {
        gw_set_status(std::string("no engine running (") + err + ")", "error");
        return;
    }
    gw_set_engine(std::shared_ptr<EngineLink>(e, engine_close));
"""

NEW = """// Whether this gateway has found an engine since it started.
static bool g_engine_seen = false;

static void connect_engine() {
    char err[160];
    EngineLink* e = engine_connect("gateway", err, sizeof(err));
    if (e == nullptr) {
        // Before any engine has been found, a missing directory is the start itself: the launcher starts the gateway
        // once its engine holds the instance's lock, before the engine has opened its devices and published its
        // directory, or no engine was started. Said as a warning in the user's words, not as an error
        // (framework_plan.md, Section 161.6); once an engine has been found, a missing directory means it has gone.
        if (!g_engine_seen && std::string(err) == "no engine directory")
            gw_set_status("engine seems not started", "warning", err);
        else
            gw_set_status(std::string("no engine running (") + err + ")", "error");
        return;
    }
    g_engine_seen = true;
    gw_set_engine(std::shared_ptr<EngineLink>(e, engine_close));
"""


def main():
    path = sys.argv[1]
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    if t.count(OLD) != 1:
        sys.exit(f"{path}: not once ({t.count(OLD)})")
    t = t.replace(OLD, NEW)
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("edited", path)


if __name__ == "__main__":
    main()
