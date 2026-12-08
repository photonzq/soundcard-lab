"""Compares the structures of frontend/scm_client/layout.py with the sizes, offsets and constants that
the layout_dump diagnostic prints from the compiled headers. Each comparison is printed with the engine's value; the
script ends with the number of mismatches and exits with 1 if there are any.

    python frontend/checks/layout_check.py [path to layout_dump.exe]"""
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scm_client import layout as L  # noqa: E402


def find_dump():
    if len(sys.argv) > 1:
        return Path(sys.argv[1])
    env = os.environ.get("SCM_ENGINE_BIN")
    if env:
        return Path(env) / "layout_dump.exe"
    root = Path(os.environ.get("LOCALAPPDATA", "")) / "soundcard-engine-build"
    for name in ("msvc-release", "msvc-debug", "msvc-asan"):
        p = root / name / "layout_dump.exe"
        if p.is_file():
            return p
    raise FileNotFoundError("layout_dump.exe not found; build the engine or pass its path")


def main():
    exe = find_dump()
    dump = json.loads(subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout)
    print(f"layout_dump: {exe}")
    bad = 0
    checked = 0

    def compare(what, ours, engine):
        nonlocal bad, checked
        checked += 1
        ok = ours == engine
        bad += not ok
        print(f"  {'ok      ' if ok else 'MISMATCH'} {what}: Python {ours}, engine {engine}")

    for name, dt in L.CHECKED.items():
        if name not in dump:
            print(f"  MISSING  {name} is not in the dump")
            bad += 1
            continue
        compare(f"{name} size", dt.itemsize, dump[name]["size"])
        fields = dump[name]["fields"]
        for f, off in fields.items():
            if f in dt.fields:
                compare(f"{name}.{f}", dt.fields[f][1], off)
            elif (name, f) in L.EXTRA_OFFSETS:
                compare(f"{name}.{f}", L.EXTRA_OFFSETS[(name, f)], off)
            else:
                print(f"  MISSING  {name}.{f} is in the engine but not in layout.py")
                bad += 1
        for f in dt.fields:
            if f not in fields:
                print(f"  EXTRA    {name}.{f} is in layout.py but not in the dump")
                bad += 1
    for (name, f), off in L.EXTRA_OFFSETS.items():
        if name not in L.CHECKED:
            compare(f"{name}.{f}", off, dump[name]["fields"][f])
    for name, size in L.SIZES.items():
        compare(f"{name} size", size, dump[name]["size"])
    for k, v in L.CONSTANTS.items():
        compare(f"constant {k}", v, dump["constants"][k])
    print(f"{checked} comparisons, {bad} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
