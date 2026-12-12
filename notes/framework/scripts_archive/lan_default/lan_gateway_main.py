"""The gateway listens on every network interface by default, --local-only keeps it to this computer, and it prints
the page's addresses at start (gateway/src/main.cpp). Run from the repository's root."""
from pathlib import Path


def patch(path, pairs):
    p = Path(path); raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for o, n in pairs:
        assert s.count(o) == 1, (path, o[:70]); s = s.replace(o, n)
    p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", path)


patch("gateway/src/main.cpp", [
("""#include "gw.h"
#include "modules.h"
""", """#include "gw.h"
#include "modules.h"
#include "net_addresses.h"
"""),
("""    std::string host = "127.0.0.1", web;""",
 """    // Every network interface by default, so that other computers and phones open the page; --local-only (or --host
    // 127.0.0.1) keeps it to this computer (interfaces.md, Section 8.9).
    std::string host = "0.0.0.0", web;"""),
("""        if (a == "--host" && i + 1 < argc) host = argv[++i];""",
 """        if (a == "--host" && i + 1 < argc) host = argv[++i];
        else if (a == "--local-only") host = "127.0.0.1";"""),
("""                        "Section 8).\\n\\nusage: gateway [--host 127.0.0.1] [--port 8765] [--fps 30] [--persist-rate 10] "
                        "[--web DIR]\\n"
                        "Without --web the pages are taken from web/ beside the program or one folder up.\\n");""",
 """                        "Section 8).\\n\\nusage: gateway [--local-only | --host 0.0.0.0] [--port 8765] [--fps 30] "
                        "[--persist-rate 10] [--web DIR]\\n"
                        "The gateway listens on every network interface (--host 0.0.0.0) and asks no password, so every "
                        "device on\\nthose networks can open the page and control the instrument; --local-only "
                        "(--host 127.0.0.1) keeps it\\nto this computer. Without --web the pages are taken from web/ "
                        "beside the program or one folder up.\\n");"""),
("""    gw_log("accent %s (%s); open http://%s:%d/", G->accent_dark1.c_str(), G->accent_source.c_str(), host.c_str(), port);""",
 """    gw_log("accent %s (%s)", G->accent_dark1.c_str(), G->accent_source.c_str());
    for (const std::string& line : page_address_lines(host, port, host_is_any(host) ? lan_ipv4_addresses()
                                                                                    : std::vector<std::string>()))
        gw_log("%s", line.c_str());"""),
])
patch("gateway/CMakeLists.txt", [(
"""    target_link_libraries(gateway_lib PUBLIC ws2_32)""",
"""    target_link_libraries(gateway_lib PUBLIC ws2_32 iphlpapi)  # iphlpapi: the network addresses (net_addresses.cpp)""")])
