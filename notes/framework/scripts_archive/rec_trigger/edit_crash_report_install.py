"""The crash report (engine/src/crash_report.h/.cpp; the user's choice, recording.md Section 7.10) installed at the
start of main in the engine, the gateway and the recorder. Argument: the repository root."""
import sys
from pathlib import Path
root = Path(sys.argv[1])
def edit(rel, pairs):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, a[:60])
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8", newline="\n")
edit("engine/apps/engine_main.cpp", [
    ('#include "audio.h"\n#include "command_ring.h"\n', '#include "audio.h"\n#include "command_ring.h"\n#include "crash_report.h"\n'),
    ("""int main(int argc, char** argv) {
    // The options of SCM_ENGINE_ARGS""", """int main(int argc, char** argv) {
    crash_report_install();  // a crash's exception and stack on the error output, best effort (crash_report.h)
    // The options of SCM_ENGINE_ARGS"""),
])
edit("gateway/src/main.cpp", [
    ('#include "gw.h"\n', '#include "gw.h"\n#include "crash_report.h"\n'),
    ("""int main(int argc, char** argv) {
    // Every network interface by default""", """int main(int argc, char** argv) {
    crash_report_install();  // a crash's exception and stack on the error output, best effort (crash_report.h)
    // Every network interface by default"""),
])
edit("gateway/recorder/recorder_main.cpp", [
    ('#include "trigger_events.h"\n', '#include "trigger_events.h"\n#include "crash_report.h"\n'),
    ("""int main(int argc, char** argv) {
    std::vector<std::string> args;""", """int main(int argc, char** argv) {
    crash_report_install();  // a crash's exception and stack in the log, best effort (crash_report.h)
    std::vector<std::string> args;"""),
])
print("ok")
