"""scripts_archive/README.md: the index row of packaging_readme/readme_linux_glibc.py, after the crash report's rows,
in the committed text and the working file alike. Arguments: the repository root and a folder for the committed text's
new version."""
import subprocess
import sys
from pathlib import Path

root, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
REL = "notes/framework/scripts_archive/README.md"
ROW = ("| `packaging_readme/readme_linux_glibc.py` | `packaging/README-linux.txt`: what an older glibc's message means, "
       "how to read this computer's glibc, and the two ways out (a newer distribution, or a build from the source). "
       "Arguments: the repository root and a folder for the committed text's new version. | Historical |")


def add(s):
    lines = s.split("\n")
    k = [i for i, l in enumerate(lines) if l.startswith("| `crash_report/notes_crash_report_registers_dump.py` |")]
    assert len(k) == 1 and ROW not in s
    return "\n".join(lines[:k[0] + 1] + [ROW] + lines[k[0] + 1:])


head = subprocess.run(["git", "-C", str(root), "show", f"HEAD:{REL}"], capture_output=True, check=True).stdout.decode("utf-8")
(out / "README.md").write_bytes(add(head).encode("utf-8"))
p = root / REL
work = p.read_bytes().decode("utf-8")
crlf = "\r\n" in work
w = add(work.replace("\r\n", "\n"))
p.write_bytes((w.replace("\n", "\r\n") if crlf else w).encode("utf-8"))
print("ok")
