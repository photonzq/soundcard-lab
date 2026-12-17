"""The delay alignment's subsection of interfaces.md is 13.5 (Section 13 ended at 13.4), not 13.6 as the first edits
cited it: every such reference in the files of this change, and in this folder's scripts. Run from the repository's
root."""
import pathlib

FILES = ["engine/src/fra_run.h", "engine/src/fra_run.cpp", "engine/src/command_ring.h", "engine/apps/engine_main.cpp",
         "gateway/src/fra.cpp", "gateway/checks/fra_check.cpp", "frontend/web/fra.js",
         "frontend/checks/fra_page_check.js"]
FILES += [str(p) for p in pathlib.Path("notes/framework/scripts_archive/fra_align_delay").glob("*.py")
          if p.name != "renumber_13_5.py"]
for name in FILES:
    p = pathlib.Path(name)
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    n = s.count("Section 13.6") + s.count("(13.6)")
    if n == 0:
        continue
    s = s.replace("Section 13.6", "Section 13.5").replace("(13.6)", "(13.5)")
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{name}: {n}")
