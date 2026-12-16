"""Plan Section 38.10: what a port already taken does to the gateway and the launcher, from the code and from
port_taken_check.py's run on Windows; and this folder's rows in the archive's README. Run from the repository's root;
it refuses to run twice.
"""
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")
README = Path("notes/framework/scripts_archive/README.md")

SECTION = """### 38.10 A taken port ends both programs as on Ctrl+C, after a Page line that points at the other program

The gateway's port is a fixed default, 8765, written in the gateway, the launcher and both start scripts, and changed
only with `--port`; nothing looks for a free one. The user asked whether a port that is already taken leads to a
peaceful end. It does, read from the code and seen on Windows (`scripts_archive/port_taken/port_taken_check.py`, the
Windows package 0.1.0+f2e5416-dirty of Section 38.9 unpacked, a plain listening socket on 127.0.0.1:8933 standing
for the other program; `research_records/port_taken/port_taken_windows.txt`):

- The gateway alone ended by itself after 0.3 s with exit code 1 and the line "the server could not listen on
  127.0.0.1:8933: cannot bind to 127.0.0.1:8933: 10048 (Only one usage of each socket address
  (protocol/network address/port) is normally permitted)". Before it listens it starts no thread but, on Linux, the
  detached thread that takes the stop signals, so it leaves nothing behind.
- The launcher, with the engine on the default input in shared mode and nothing played, ended after 0.5 s with the
  gateway's exit code, 1. It said "The gateway has stopped (exit code 1); stopping the other program too." and sent
  the engine Ctrl+C; the engine printed `stopped`, nothing was ended outright, and nothing of the package was left
  running. On Linux the launcher's loop reaps the gateway in the same way and sends the engine SIGINT (read from the
  code, not run). An engine that the launcher did not start, such as another copy's, is used and left running, since
  the launcher stops only what it started (read from the code, not run, so as not to touch the instrument running on
  the Linux test computer).
- Before all of that the launcher printed "Page: http://127.0.0.1:8933/", and without `--no-browser` it would have
  opened the browser there. It takes the page as answering as soon as a TCP connection to the port succeeds, and the
  program that holds the port completes that connection: the page it names is the other program's, another copy of
  this one or an unrelated server.

So the end is peaceful, but its first line says the opposite of what happened. Two changes would mend it, for the user
to choose: the launcher could try the port itself before it starts anything and, when the port is taken, say so with
the `--port` way out and start nothing; and it could take the page as answering only when the answer comes from this
gateway, by a request only the gateway answers (its `/theme.css`, for instance), not from a connection alone.
"""

ROWS = """| `port_taken/port_taken_check.py` | What a taken port does (Windows): the package unpacked, a plain listener on 127.0.0.1:PORT, then the gateway alone (message, exit code) and the launcher with the engine on the default input in shared mode in a hidden console of its own (lines, exit code, time, a Page line, the engine's Ctrl+C stop, nothing left running). Arguments: the package's zip, `--port`. Gave plan Section 38.10. | Check |
| `port_taken/notes_port_taken.py` | Plan Section 38.10 from that run and the code, and these rows. | Historical |
"""


def edit(path, fn):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = fn(raw.replace("\r\n", "\n"))
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", path)


def plan(s):
    if "### 38.10 A taken port" in s:
        raise SystemExit("already done")
    anchor = "\n## 39. Radio reception below about 100 kHz, an idea for later"
    assert s.count(anchor) == 1
    return s.replace(anchor, "\n" + SECTION + anchor)


def readme(s):
    anchor = next(l for l in s.splitlines(keepends=True) if l.startswith("| `settings_dialog/rewrap_interfaces.py` |"))
    assert s.count(anchor) == 1
    return s.replace(anchor, anchor + ROWS)


if __name__ == "__main__":
    edit(PLAN, plan)
    edit(README, readme)
