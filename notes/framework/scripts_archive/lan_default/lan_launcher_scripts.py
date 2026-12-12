"""The launcher (launcher/launcher.cpp), start.sh and start.ps1: the gateway on every network interface by default,
--local-only (start.ps1: -LocalOnly) keeps it to this computer. Run from the repository's root."""
from pathlib import Path


def patch(path, pairs):
    p = Path(path); raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for o, n in pairs:
        assert s.count(o) == 1, (path, o[:70]); s = s.replace(o, n)
    p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", path)


patch("launcher/launcher.cpp", [
("""    std::string host = "127.0.0.1";
    bool shared = false;""",
 """    std::string host = "0.0.0.0";  // every network interface; --local-only: this computer only (interfaces.md, 8.9)
    bool shared = false;"""),
("""        "usage: soundcardlab [--port 8765] [--host 127.0.0.1] [--shared] [--no-browser] [--engine-arg ARG ...]\\n\\n"
        "  --port N          the gateway's port; the page is http://127.0.0.1:N/\\n"
        "  --host H          the address the gateway listens on (0.0.0.0: other devices too)\\n\"""",
 """        "usage: soundcardlab [--port 8765] [--local-only | --host 0.0.0.0] [--shared] [--no-browser]\\n"
        "                    [--engine-arg ARG ...]\\n\\n"
        "  --port N          the gateway's port; the page is http://127.0.0.1:N/ on this computer\\n"
        "  --local-only      the page on this computer only (--host 127.0.0.1); by default every device on this\\n"
        "                    computer's networks can open it and control the instrument, without a password\\n"
        "  --host H          the address the gateway listens on (0.0.0.0, the default: every network interface)\\n\""""),
("""        } else if (a == "--host" && i + 1 < argc) {
            o->host = argv[++i];""",
 """        } else if (a == "--host" && i + 1 < argc) {
            o->host = argv[++i];
        } else if (a == "--local-only") {
            o->host = "127.0.0.1";"""),
])

patch("start.sh", [
("""#   ./start.sh [--shared] [--port 8765] [--host 127.0.0.1] [--no-browser] [--preset linux-release]
#              [--engine-arg ARG ...]""",
 """#   ./start.sh [--shared] [--port 8765] [--local-only | --host 0.0.0.0] [--no-browser] [--preset linux-release]
#              [--engine-arg ARG ...]
#
# The gateway listens on every network interface by default; --local-only keeps the page to this computer."""),
("""host=127.0.0.1
shared=0""", """host=0.0.0.0
shared=0"""),
("""usage: ./start.sh [--shared] [--port 8765] [--host 127.0.0.1] [--no-browser] [--preset linux-release]
                  [--engine-arg ARG ...]""",
 """usage: ./start.sh [--shared] [--port 8765] [--local-only | --host 0.0.0.0] [--no-browser]
                  [--preset linux-release] [--engine-arg ARG ...]"""),
("""  --host H          the address the gateway listens on; 0.0.0.0 lets every device on the network open the page and
                    control the instrument, and the gateway asks for no password""",
 """  --local-only      the page on this computer only (--host 127.0.0.1); by default the gateway listens on every
                    network interface, so every device on those networks can open the page and control the
                    instrument, and it asks for no password
  --host H          the address the gateway listens on (0.0.0.0 by default)"""),
("""        --shared) shared=1 ;;""", """        --shared) shared=1 ;;
        --local-only) host=127.0.0.1 ;;"""),
])
