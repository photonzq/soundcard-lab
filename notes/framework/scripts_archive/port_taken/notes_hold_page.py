"""Plan Section 38.10's last paragraph: the user's choice of mend (the page and the browser held off until the
launcher's own gateway holds the port), how the launcher tells, and the checks; and this folder's new rows in the
archive's README. Run from the repository's root; it refuses to run twice.
"""
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")
README = Path("notes/framework/scripts_archive/README.md")

ANCHOR = """gateway, by a request only the gateway answers (its `/theme.css`, for instance), not from a connection alone.
"""

ADDED = """
The user chose to hold the page and the browser off until the launcher's own gateway has bound the port, with the
start order kept (the engine, then the gateway), so that a taken port still starts the engine for a moment and stops
it as on Ctrl+C. The launcher now names the page and opens the browser only when the socket listening on the port
belongs to its gateway's process and a connection there succeeds (`launcher/port_owner.h`). On Windows the owner comes
from the system's table of listeners (`GetExtendedTcpTable`); on Linux the listener's inode, from `/proc/net/tcp` or
`/proc/net/tcp6`, must be one of the gateway's open files in `/proc/PID/fd`. The owner is a stricter test than a
request only the gateway answers, which another copy of this program would answer too. Each package check gained a
run with the port held by a plain listener, and its other runs check that the Page line still comes.

On Windows the package 0.1.0+b91f0f8 passed its check in full, 81 checks. With the port taken the launcher ended
after 0.5 s with exit code 1 and named no page; the engine printed `stopped`, and nothing was ended outright or left
running (`research_records/port_taken/package_check_windows_hold_page.txt` and
`launcher_port_taken_windows.txt`). On Linux the launcher compiled without a warning (g++ 13, syntax only), and
`port_owner.h` passed 8 checks against real listeners: its own process's over IPv4 and IPv6, a child's under the
child's id and not under the parent's, and none once closed or ended (`scripts_archive/port_taken/
port_owner_linux_check.cpp`). The Linux package was not built and its check's new run not run, since the instrument
was running on the Linux test computer.
"""

ROWS = """| `port_taken/port_owner_linux_check.cpp` | Check of `launcher/port_owner.h` on Linux against listeners it opens itself: its own process's over IPv4 and IPv6, a child's under the child's id and not the parent's, none once closed or ended. Compile with `-I launcher`. | Check |
| `port_taken/notes_hold_page.py` | Plan Section 38.10's last paragraph: the page and the browser held off until the launcher's gateway holds the port, how the launcher tells, the checks; these rows. | Historical |
"""


def edit(path, fn):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = fn(raw.replace("\r\n", "\n"))
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", path)


def plan(s):
    if "The user chose to hold the page and the browser off" in s:
        raise SystemExit("already done")
    assert s.count(ANCHOR) == 1
    return s.replace(ANCHOR, ANCHOR + ADDED)


def readme(s):
    anchor = next(l for l in s.splitlines(keepends=True) if l.startswith("| `port_taken/notes_port_taken.py` |"))
    assert s.count(anchor) == 1
    return s.replace(anchor, anchor + ROWS)


if __name__ == "__main__":
    edit(PLAN, plan)
    edit(README, readme)
