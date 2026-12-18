"""fra_run.h declares fra_pilot_search (framework_plan.md, Section 89.8); prepare_steps' comment names it. Run from the
repository's root."""
import pathlib


def edit(path, pairs):
    p = pathlib.Path(path)
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{path}: expected one {old[:70]!r}, found {s.count(old)}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(path, "edited")


edit("engine/src/fra_run.h", [(
    "void fra_cancel(FraRun& run, GenCommandQueue* queue);\n",
    "void fra_cancel(FraRun& run, GenCommandQueue* queue);\n"
    "// The frames over which a stepped run or an alignment searches for its pilot of `pilot` frames (framework_plan.md,\n"
    "// Section 89.8): `search` widened by kFraPilotSearchExtraSeconds, shortened to what the input ring holds after the\n"
    "// pilot, and never below `search` (the caller then refuses a pilot and search that do not fit).\n"
    "uint64_t fra_pilot_search(uint64_t search, uint64_t pilot, const StreamViews& input);\n")])
edit("engine/src/fra_run.cpp", [(
    "Otherwise `search` becomes the pilot's search (pilot_search, Section 89.8).",
    "Otherwise `search` becomes the pilot's search (fra_pilot_search, Section 89.8).")])
