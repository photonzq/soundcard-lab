"""The gateway's option --persist-rate (the persistence pictures per second at most, 0.5 to 100 as the engine's code 39
allows, 10 by default): main.cpp parses it, main_page.cpp sends it with code 39 instead of the fixed 10, modules.h
declares the setter, the README lists it with --fps.

    python persist_rate_option.py REPOSITORY_ROOT"""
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


edit("gateway/src/main.cpp", [
("""    double fps = 30.0;
    for (int i = 1; i < argc; ++i) {""", """    double fps = 30.0, persist_rate = 10.0;
    for (int i = 1; i < argc; ++i) {"""),
("""        else if (a == "--fps" && i + 1 < argc) fps = std::atof(argv[++i]);
        else if (a == "--web" && i + 1 < argc) web = argv[++i];""",
 """        else if (a == "--fps" && i + 1 < argc) fps = std::atof(argv[++i]);
        else if (a == "--persist-rate" && i + 1 < argc) persist_rate = std::atof(argv[++i]);
        else if (a == "--web" && i + 1 < argc) web = argv[++i];"""),
("""                        "Section 8).\\n\\nusage: gateway [--host 127.0.0.1] [--port 8765] [--fps 30] [--web DIR]\\n"
                        "Without --web the pages are taken from web/ beside the program or one folder up.\\n");
            return a == "--help" || a == "-h" ? 0 : 2;
        }
    }""", """                        "Section 8).\\n\\nusage: gateway [--host 127.0.0.1] [--port 8765] [--fps 30] [--persist-rate 10] "
                        "[--web DIR]\\n"
                        "Without --web the pages are taken from web/ beside the program or one folder up.\\n");
            return a == "--help" || a == "-h" ? 0 : 2;
        }
    }
    // The engine takes 0.5 to 100 persistence pictures a second (code 39); the pages get at most one per pass, --fps.
    if (!(persist_rate >= 0.5 && persist_rate <= 100.0)) {
        std::printf("--persist-rate %g: the persistence pictures per second must lie from 0.5 to 100\\n", persist_rate);
        return 2;
    }
    main_set_persist_rate(persist_rate);"""),
])

edit("gateway/src/modules.h", [
("""void main_engine_setup();""", """void main_set_persist_rate(double rate);  // --persist-rate: pictures per second at most, 0.5 to 100 (code 39)
void main_engine_setup();"""),
])

edit("gateway/src/main_page.cpp", [
("""static const double kPersistRateHz = 10.0;           // pictures per second of capture, at most""",
 """static double g_persist_rate = 10.0;  // persistence pictures per second of capture, at most (--persist-rate)"""),
("""        out.push_back({CMD_PERSIST_SET, {0.0, kPersistRateHz, 0.0, 0.0, tag}, {0, 0, 0, 0}});""",
 """        out.push_back({CMD_PERSIST_SET, {0.0, g_persist_rate, 0.0, 0.0, tag}, {0, 0, 0, 0}});"""),
("""        out.push_back({CMD_PERSIST_SET, {length, kPersistRateHz, keys[i].lo, keys[i].hi, last ? tag : 0.0},""",
 """        out.push_back({CMD_PERSIST_SET, {length, g_persist_rate, keys[i].lo, keys[i].hi, last ? tag : 0.0},"""),
("""std::vector<MainCmd> main_persist_commands(yyjson_mut_val* c, const std::vector<PersistRange>& ranges, double tag) {""",
 """void main_set_persist_rate(double rate) { g_persist_rate = rate; }

std::vector<MainCmd> main_persist_commands(yyjson_mut_val* c, const std::vector<PersistRange>& ranges, double tag) {"""),
])

edit("gateway/README.md", [
("""gateway [--host 127.0.0.1] [--port 8765] [--fps 30] [--web DIR]
```""", """gateway [--host 127.0.0.1] [--port 8765] [--fps 30] [--persist-rate 10] [--web DIR]
```"""),
("""- `--fps`: the rate at which traces are sent to the pages.""",
 """- `--fps`: the rate at which traces are sent to the pages: the gateway's passes per second, each sending the newest
  scope trace, spectrum and persistence picture that came since the pass before.
- `--persist-rate`: the scope's persistence pictures per second at most, 0.5 to 100, 10 by default (the engine makes
  them; interfaces.md, Section 24.3). A page gets at most one picture per pass, so a rate above `--fps` sends no more
  pictures than `--fps` does."""),
])
