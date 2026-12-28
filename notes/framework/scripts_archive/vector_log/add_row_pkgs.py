"""Adds the scripts index's rows for vector_log/linux_all_packages.sh and this script after the vector_log rows.
Argument: the repository's root."""
import sys
from pathlib import Path
p = Path(sys.argv[1]) / "notes/framework/scripts_archive/README.md"
raw = p.read_bytes()
if b"\0" in raw:
    raise SystemExit("a NUL byte (a stale read)")
t = raw.decode("utf-8")
lines = t.split("\n")
idx = max(i for i, l in enumerate(lines) if l.startswith("| `vector_log/"))
row = ("| `vector_log/linux_all_packages.sh` | Every package the Linux test computer builds at one commit, one after "
       "another, in an export of the commit: the GCC package by linux_package_run.sh (built, checked, installed as "
       "current), the LLVM package by packaging/build_llvm_linux.sh --fresh with its checks and package check, and "
       "the debuggable APK by android/build_apk.sh signed with the phone's debug key; the steps' exits in "
       "<work>/logs/status. Arguments: the work folder, the short hash, the Android home, the keystore. | Historical |")
assert "linux_all_packages.sh" not in t
lines.insert(idx + 1, row)
lines.insert(idx + 2, "| `vector_log/add_row_pkgs.py` | Adds the row above and this one after the vector_log "
              "rows. Argument: the repository's root. | Historical |")
p.write_bytes("\n".join(lines).encode("utf-8"))
print("row added after line", idx + 1)
