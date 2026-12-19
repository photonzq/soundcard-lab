"""The compiler warnings of the Linux build (gcc 13.3), each fixed where it arises. Argument: "net" or "rec".
  net: gateway/src/net_addresses.cpp, add_ipv6 defined but not used (-Wunused-function): only the Windows branch calls
       it (Linux reads /proc/net/if_inet6 instead), so it is defined inside that branch.
  rec: gateway/checks/rec_trigger_check.cpp, "'%s' directive output may be truncated writing up to 95 bytes into a
       region of size 64" (-Wformat-truncation): the stand-in engine copied a mapping's name (up to 95 characters) into
       the state's 64-byte fields without looking whether it fitted; it now refuses to start when one does not, as the
       name would otherwise be cut and the gateway would open the wrong mapping. Using snprintf's result is also what
       gcc takes as the truncation being handled.
Run from the repository's root."""
import pathlib
import sys


def edit(path, pairs):
    p = pathlib.Path(path)
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{path}: found {s.count(old)} times:\n{old}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(path, len(pairs), "edits")


if sys.argv[1] == "net":
    edit("gateway/src/net_addresses.cpp", [
        ("""static void add_ipv6(std::vector<std::string>& out, const void* sin6_addr) {
    if (!listed_ipv6_bytes(static_cast<const unsigned char*>(sin6_addr))) return;
    char text[INET6_ADDRSTRLEN] = {};
    if (!inet_ntop(AF_INET6, sin6_addr, text, sizeof(text))) return;
    add_unique(out, text);
}
""",
         """#ifdef _WIN32
// Windows' adapters' addresses (below); Linux reads /proc/net/if_inet6 instead (if_inet6_entry).
static void add_ipv6(std::vector<std::string>& out, const void* sin6_addr) {
    if (!listed_ipv6_bytes(static_cast<const unsigned char*>(sin6_addr))) return;
    char text[INET6_ADDRSTRLEN] = {};
    if (!inet_ntop(AF_INET6, sin6_addr, text, sizeof(text))) return;
    add_unique(out, text);
}
#endif
"""),
    ])
elif sys.argv[1] == "rec":
    edit("gateway/checks/rec_trigger_check.cpp", [
        ("""            const char* nm = i ? output.map.shm.name : input.map.shm.name;
            std::snprintf(s.stream_mapping, sizeof(s.stream_mapping), "%s", nm);
        }
        std::snprintf(state.results_mapping, sizeof(state.results_mapping), "%s", results.shm.name);
""",
         """            const char* nm = i ? output.map.shm.name : input.map.shm.name;
            // a name longer than the state's field would be cut and name another mapping: refused
            if (std::snprintf(s.stream_mapping, sizeof(s.stream_mapping), "%s", nm) >=
                static_cast<int>(sizeof(s.stream_mapping)))
                return false;
        }
        if (std::snprintf(state.results_mapping, sizeof(state.results_mapping), "%s", results.shm.name) >=
            static_cast<int>(sizeof(state.results_mapping)))
            return false;
"""),
    ])
else:
    raise SystemExit("argument: net or rec")
