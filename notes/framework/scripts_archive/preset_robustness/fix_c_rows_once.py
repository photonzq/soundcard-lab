"""Plan Section 147.5, fix C, in gateway/src/preset.cpp: a row named twice in the Generator's signals, filters or
modulation, or in the paths' tables or played files, is loaded once, the first entry for it, with one report line for
the others (Loader::twice_note). Each anchor must be found exactly once. Run from the repository's root."""
import sys
from pathlib import Path

P = Path("gateway/src/preset.cpp")

EDITS = [
    # the signals
    ("""                if (slot.empty() || slot == "fra" || !yyjson_is_obj(rec)) {
                    skip("generator", "no tone or source \\"" + str(k) + "\\"");
                    continue;
                }
""",
     """                if (slot.empty() || slot == "fra" || !yyjson_is_obj(rec)) {
                    skip("generator", "no tone or source \\"" + str(k) + "\\"");
                    continue;
                }
                if (!named.insert(slot).second) {
                    ++twice;
                    continue;
                }
"""),
    ("""        if (sigs && yyjson_is_obj(sigs)) {
            size_t idx, mx;
""",
     """        if (sigs && yyjson_is_obj(sigs)) {
            std::set<std::string> named;
            size_t twice = 0;
            size_t idx, mx;
"""),
    ("""                sig.push_back(s);
                ++set;
            }
        }
""",
     """                sig.push_back(s);
                ++set;
            }
            twice_note("generator", twice, "a tone or source");
        }
"""),
    # the filters
    ("""        if (yyjson_val* filters = get(g, "filters"); filters && yyjson_is_obj(filters)) {
            size_t idx, mx;
""",
     """        if (yyjson_val* filters = get(g, "filters"); filters && yyjson_is_obj(filters)) {
            std::set<std::string> named;
            size_t twice = 0;
            size_t idx, mx;
"""),
    ("""                    skip("generator", "no row \\"" + str(k) + "\\" for a filter");
                    continue;
                }
""",
     """                    skip("generator", "no row \\"" + str(k) + "\\" for a filter");
                    continue;
                }
                if (!named.insert(slot).second) {
                    ++twice;
                    continue;
                }
"""),
    ("""                if (msg.find("refused") != std::string::npos) skip("generator", str(k) + "'s filter: " + msg);
                else ++set;
            }
        }
""",
     """                if (msg.find("refused") != std::string::npos) skip("generator", str(k) + "'s filter: " + msg);
                else ++set;
            }
            twice_note("generator", twice, "a row's filter");
        }
"""),
    # the modulation
    ("""        if (yyjson_val* mods = get(g, "modulation"); mods && yyjson_is_obj(mods)) {  // after the rows and signals
            size_t idx, mx;
""",
     """        if (yyjson_val* mods = get(g, "modulation"); mods && yyjson_is_obj(mods)) {  // after the rows and signals
            std::set<std::string> named;
            size_t twice = 0;
            size_t idx, mx;
"""),
    ("""                    skip("generator", "no row \\"" + str(k) + "\\" for a modulation");
                    continue;
                }
""",
     """                    skip("generator", "no row \\"" + str(k) + "\\" for a modulation");
                    continue;
                }
                if (!named.insert(slot).second) {
                    ++twice;
                    continue;
                }
"""),
    ("""                if (msg.find("refused") != std::string::npos) skip("generator", str(k) + "'s modulation: " + msg);
                else ++set;
            }
        }
""",
     """                if (msg.find("refused") != std::string::npos) skip("generator", str(k) + "'s modulation: " + msg);
                else ++set;
            }
            twice_note("generator", twice, "a row's modulation");
        }
"""),
    # the paths' tables
    ("""        if (yyjson_val* tables = get(paths_, "tables"); tables && yyjson_is_obj(tables)) {
            size_t idx, mx;
""",
     """        if (yyjson_val* tables = get(paths_, "tables"); tables && yyjson_is_obj(tables)) {
            std::set<std::string> named;
            size_t twice = 0;
            size_t idx, mx;
"""),
    ("""                    skip("paths", "no source \\"" + str(k) + "\\" for a table");
                    continue;
                }
""",
     """                    skip("paths", "no source \\"" + str(k) + "\\" for a table");
                    continue;
                }
                if (!named.insert(slot).second) {
                    ++twice;
                    continue;
                }
"""),
    ("""                if (!warn.empty()) note("paths", str(k) + ": " + warn);
            }
        }
""",
     """                if (!warn.empty()) note("paths", str(k) + ": " + warn);
            }
            twice_note("paths", twice, "a source's table");
        }
"""),
    # the paths' played files
    ("""        if (yyjson_val* play = get(paths_, "playback"); play && yyjson_is_obj(play)) {
            size_t idx, mx;
""",
     """        if (yyjson_val* play = get(paths_, "playback"); play && yyjson_is_obj(play)) {
            std::set<std::string> named;
            size_t twice = 0;
            size_t idx, mx;
"""),
    ("""                    skip("paths", "no source \\"" + str(k) + "\\" for a file played from disk");
                    continue;
                }
""",
     """                    skip("paths", "no source \\"" + str(k) + "\\" for a file played from disk");
                    continue;
                }
                if (!named.insert(slot).second) {
                    ++twice;
                    continue;
                }
"""),
    ("""                jset_bool(o.d, o.o, "stream_pair", false);
                send(o.d, o.o);
                ++*set;
            }
        }
""",
     """                jset_bool(o.d, o.o, "stream_pair", false);
                send(o.d, o.o);
                ++*set;
            }
            twice_note("paths", twice, "a source's played file");
        }
"""),
]


def main():
    raw = P.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in EDITS:
        n = s.count(old)
        if n != 1:
            sys.exit(f"anchor found {n} times: {old.splitlines()[0].strip()[:70]}")
        s = s.replace(old, new)
    P.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{P}: {len(EDITS)} edits")


if __name__ == "__main__":
    main()
