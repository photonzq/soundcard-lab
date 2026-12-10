"""Scaffolding of the compiled gateway (gateway/src): one file per part declared in gateway/src/modules.h, each with
stub functions that do nothing but put the part's fields of the Python gateway's default state into the state message
(defaults.h). Porting a part replaces its file. A file that exists is left alone.
Run from the repository root:  python notes/framework/scripts_archive/gateway_port/make_stubs.py .
"""
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
SRC = ROOT / "gateway" / "src"

# part prefix -> (file, the default state's keys it puts in the state message)
PARTS = {
    "main": ("main_page.cpp", ["scope", "spectrum", "spectrogram", "measure", "persist"]),
    "gen": ("generator.cpp", ["tone", "tones", "sources", "passthrough", "fra_out"]),
    "preview": ("preview.cpp", ["preview"]),
    "lockin": ("lockin.cpp", ["lockin", "delta"]),
    "fra": ("fra.cpp", ["fra_available", "fra_phase"]),
    "meters": ("meters.cpp", ["meters_message", "meters_interval", "meters_harmonics"]),
    "filter": ("input_filter.cpp", ["filter"]),
    "genfilter": ("genfilter.cpp", ["generator"]),
    "sweep": ("sweeper.cpp", ["sweep"]),
    "impedance": ("impedance.cpp", ["impedance"]),
    "calibration": ("calibration.cpp", ["calibration"]),
    "files": ("files.cpp", ["files"]),
    "record": ("record.cpp", ["record"]),
}

decls = re.findall(r"^([\w:<>]+(?: [\w:<>]+)*?)\s+(\w+)\(([^)]*)\);", (SRC / "modules.h").read_text(encoding="utf-8"),
                   re.M)
by_part = {}
for ret, name, args in decls:
    part = name.split("_")[0]
    by_part.setdefault(part, []).append((ret, name, args))

for part, (fname, keys) in PARTS.items():
    path = SRC / fname
    if path.exists():
        print(f"kept {fname}")
        continue
    lines = [f"// Stub of the part \"{part}\" (modules.h): its fields of the default state, nothing else, until it is ported.",
             '#include "defaults.h"', '#include "gw.h"', '#include "modules.h"', ""]
    for ret, name, args in by_part.get(part, []):
        params = ", ".join(a.strip() + ("" if a.strip().endswith("*") or not a.strip() else "") for a in args.split(",")) \
            if args.strip() else ""
        if name.endswith("_state"):
            body = "\n".join(f'    jset_val(d, m, "{k}", default_copy(d, "{k}"));' for k in keys)
            lines.append(f"{ret} {name}({args}) {{\n{body}\n}}\n")
            continue
        named = [a.strip() for a in args.split(",") if a.strip()]
        unused = " ".join(f"(void){a.split()[-1].lstrip('*')};" for a in named)
        if ret == "bool":
            ret_stmt = "    return false;"
        elif ret == "double":
            ret_stmt = "    return 0.0;"
        elif ret == "int":
            ret_stmt = "    return 0;"
        elif ret == "std::string":
            ret_stmt = '    return "";'
        else:
            ret_stmt = ""
        body = "\n".join(x for x in ("    " + unused if unused else "", ret_stmt) if x)
        lines.append(f"{ret} {name}({args}) {{\n{body}\n}}\n" if body else f"{ret} {name}({args}) {{}}\n")
    path.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"wrote {fname}: {len(by_part.get(part, []))} functions")
