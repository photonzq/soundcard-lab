"""The render checks' browser on Linux: Chrome started with --password-store=basic (scm_client/programs.py,
BROWSER_FLAGS). Without it, Chrome asks the desktop's keyring over D-Bus for the key of its cookie store; in an SSH
session the keyring is locked, every network request waits, and Page.navigate to the gateway timed out after 30 s in
all nine render checks (framework plan, Section 37.5). Argument: the repository root."""
import pathlib
import re
import sys

root = pathlib.Path(sys.argv[1])
p = root / "frontend" / "scm_client" / "programs.py"
s = p.read_text(encoding="utf-8")
old = "# The names a browser's processes run under, for ending those of a check's temporary profile.\n"
new = ("# Flags the render checks add on this system. On Linux Chrome otherwise asks the desktop's keyring (over D-Bus) for the\n"
       "# key of its cookie store; in an SSH session the keyring is locked and every request of the page waits for it. The\n"
       "# check's profile is temporary, so its own store is enough.\n"
       "BROWSER_FLAGS = [] if WINDOWS else [\"--password-store=basic\"]\n\n" + old)
assert s.count(old) == 1
p.write_text(s.replace(old, new), encoding="utf-8", newline="\n")

IMPORT = "from scm_client import programs  # noqa: E402\n"
pat = re.compile(r"Popen\(\[str\(([A-Za-z_.]*EDGE)\), \"--headless=new\"")
for f in sorted((root / "frontend" / "checks").glob("*.py")):
    t = f.read_text(encoding="utf-8")
    u, n = pat.subn(r'Popen([str(\1), *programs.BROWSER_FLAGS, "--headless=new"', t)
    if not n:
        continue
    if IMPORT not in u:
        m = re.search(r"^(?:import page_render_check[^\n]*|from page_render_check import[^\n]*)\n", u, re.M)
        u = u[:m.end()] + IMPORT + u[m.end():]
    f.write_text(u, encoding="utf-8", newline="\n")
    print(f.name, n)
