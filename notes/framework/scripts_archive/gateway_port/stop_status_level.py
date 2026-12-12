"""gateway/src/gw_core.cpp: the gateway's own clean stop reported with the status level "ok" ("status (ok): gateway
stopped"), not "error"; a lost engine keeps "error". Argument: the repository root.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "gateway" / "src" / "gw_core.cpp"
b = p.read_bytes()
crlf = b"\r\n" in b
s = b.decode("utf-8").replace("\r\n", "\n")
pairs = [
    ("static void disconnect_engine(const std::string& why) {",
     "// level: \"error\" when the engine was lost, \"ok\" for the gateway's own stop, which is no fault.\n"
     "static void disconnect_engine(const std::string& why, const char* level = \"error\") {"),
    ("    incontrols_engine_lost();\n    gw_set_status(why, \"error\");\n}",
     "    incontrols_engine_lost();\n    gw_set_status(why, level);\n}"),
    ('    disconnect_engine("gateway stopped");', '    disconnect_engine("gateway stopped", "ok");'),
]
for old, new in pairs:
    if s.count(old) != 1:
        sys.exit("passage not found once: " + old[:60])
    s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("gw_core.cpp: the clean stop reported as ok")
