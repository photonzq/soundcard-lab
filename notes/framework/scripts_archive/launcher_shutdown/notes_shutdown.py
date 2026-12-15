"""The launcher's hang-up and the main page's Shut down (framework_plan.md, Section 38.8): interfaces.md (the Engine
panel's Shut down and the gateway's POST /shutdown), plan Section 38.2's Linux stopping rule and the new Section 38.8,
packaging/README-linux.txt and README-windows.txt (stopping, and running over SSH), and the archive's rows. Run from the
repository's root; it refuses to run twice.
"""
from pathlib import Path


def edit(path, pairs):
    p = Path(path)
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for a, b in pairs:
        assert s.count(a) == 1, (path, a[:70])
        s = s.replace(a, b)
    if crlf:
        s = s.replace("\n", "\r\n")
    p.write_bytes(s.encode("utf-8"))


INTERFACES = [
("""  summaries read "unknown" in the plain colour. The Input and Output panels stay without a stream, saying "No input
  stream." / "No output stream."; the input's line gives the rate, channels and format; the Engine panel's information
  icon holds the accent colour's source.""",
"""  summaries read "unknown" in the plain colour. The Input and Output panels stay without a stream, saying "No input
  stream." / "No output stream."; the input's line gives the rate, channels and format; the Engine panel's information
  icon holds the accent colour's source.
- The Engine panel's Shut down, beside Reset counters, stops the engine and the gateway, each as on its own Ctrl+C, so
  that a program started on a computer reached over the network can be ended from the page (plan Section 38.8). It asks
  first ("Shut down the instrument? The engine and the gateway stop, every page loses its connection, and the program
  has to be started again on its computer.", with "The recording that is running ends." while one runs), then posts an
  empty JSON body (`Content-Type: application/json`) to `/shutdown`. The gateway turns tones, sources and the meters'
  bank off as at its own stop, sends the engine `SHUTDOWN` (code 99) and waits up to 2 s for its reply, closes its link
  to the engine, answers 200 with `engine` (true when the engine accepted) and `message` ("The engine and the gateway
  stop.", "The engine did not answer; the gateway stops." or, without an engine, "No engine was attached; the gateway
  stops."), and ends its loop; a launcher that started both ends with them. Another method than POST is answered 404,
  another content type 415. The reply stands on the panel's own line under the buttons (`#shutdown-msg`, one line), a
  failure as "Not shut down: …" in the error colour. Once the gateway has answered, the page no longer connects, and
  the header's status line reads "the engine and the gateway were shut down from this page; start them again on their
  computer" whatever comes after. Like every control of the pages it needs no password: anyone who can open the page
  can shut the instrument down (Section 8.9). Checks: `frontend/checks/page_logic_check.js` (the question, its
  recording sentence, the request, a refusal and the reply, no reconnection), `header_check.js` (the status line) and
  the package checks (`packaging/package_check_*.py`, the route end to end)."""),
]

PLAN = [
("""   - Linux: the engine and the gateway run in process groups of their own, so that the terminal's signals (Ctrl+C's
     SIGINT, SIGHUP when the terminal closes, SIGQUIT) reach the launcher alone, which sends each program SIGINT,
     the signal both stop on. The kernel sends each SIGTERM if the launcher ends without stopping them.""",
"""   - Linux: the engine and the gateway run in process groups of their own, so that the terminal's signals (Ctrl+C's
     SIGINT, SIGQUIT) reach the launcher alone, which sends each program SIGINT, the signal both stop on. The kernel
     sends each SIGTERM if the launcher ends without stopping them. A hang-up (SIGHUP, from a closing terminal or an
     ending SSH session) stopped both at first; it now leaves them running, and the main page's Shut down stops them
     (Section 38.8)."""),
("""## 39. Radio reception below about 100 kHz, an idea for later
""",
"""### 38.8 The launcher keeps running after a hang-up, and the main page shuts it down

On Linux the instrument is often started over SSH on a computer without a screen. The launcher stopped both programs
on SIGHUP, which an ending SSH session sends, and it took SIGHUP with `sigtimedwait` from a blocked set, so that even
`nohup`, which sets SIGHUP to be ignored, did not keep it running: Linux still delivers a blocked signal whose action
is to ignore it. The user decided that a hang-up should not stop the instrument, and asked for a button on the main
page, behind a question, that shuts it down peacefully.

- **The launcher** (`launcher/launcher.cpp`) ignores SIGHUP on Linux and no longer waits for it; the engine and the
  gateway inherit that. Closing the terminal or ending the SSH session therefore leaves the launcher and both programs
  running, their lines lost with the terminal unless the launcher's output goes to a file
  (`packaging/README-linux.txt`, "Running over SSH"). Ctrl+C, SIGINT or SIGTERM to the launcher, and the page's Shut
  down, stop both as before. On Windows nothing changed: closing the console window stops both.
- **The gateway** answers `POST /shutdown` (interfaces.md, Section 8, the Engine panel): tones, sources and the
  meters' bank off as at its own stop, the engine's `SHUTDOWN` (code 99, which existed already), the link to the engine
  closed, the reply, and then its own stop as on Ctrl+C. The launcher sees both programs end and ends.
- **The main page** has Shut down beside Reset counters in its Engine panel. It asks first, naming a recording that
  would end, shows the gateway's reply on a line of its own, and from then on neither connects again nor lets the
  header say "retrying": the header reads that the engine and the gateway were shut down from this page.

The package checks changed with it: on Linux the case of the closed terminal now sends SIGHUP and checks that the
launcher and the same engine and gateway still run and the page still answers 3 s later, and then stops them with
`POST /shutdown`, expecting the engine's `stopped` and the gateway's `gateway stopped`; on Windows a fifth case stops
the package with `POST /shutdown`. `page_logic_check.js` and `header_check.js` check the page's side.

## 39. Radio reception below about 100 kHz, an idea for later
"""),
]

README_LINUX = [
("""Stopping
  Press Ctrl+C in the terminal, or close it. The engine ramps its output down and the gateway closes its pages. If
  either program stops by itself, the other is stopped too.""",
"""Stopping
  Press Ctrl+C in the terminal, or click Shut down in the main page's Engine panel, which asks first. The engine ramps
  its output down and the gateway closes its pages. If either program stops by itself, the other is stopped too.
  Closing the terminal does not stop them: they keep running, as they do when an SSH session ends.

Running over SSH
  Start the launcher with its output in a file, so that the programs' messages are kept after you log out:

    cd soundcardlab-<version>-linux-x86_64
    ./soundcardlab --no-browser > ~/soundcardlab.log 2>&1 &

  Then end the SSH session: the instrument keeps running. Open the page from another computer at
  http://<this computer's address>:8765/ (the gateway prints the addresses at start, in the log), and stop it with
  Shut down on the main page, or with `pkill -INT -x soundcardlab` on this computer."""),
]

README_WINDOWS = [
("""Stopping
  Press Ctrl+C in the window, or close it. The engine ramps its output down and puts back any audio setting it changed,
  and the gateway closes its pages. If either program stops by itself, the other is stopped too.""",
"""Stopping
  Press Ctrl+C in the window, close it, or click Shut down in the main page's Engine panel, which asks first. The
  engine ramps its output down and puts back any audio setting it changed, and the gateway closes its pages. If either
  program stops by itself, the other is stopped too."""),
]

ROWS = """
## The launcher's hang-up and the main page's Shut down (`launcher_shutdown/`, plan Section 38.8)

| Script | What it did | Status |
|---|---|---|
| `launcher_shutdown/notes_shutdown.py` | interfaces.md (the Engine panel's Shut down and `POST /shutdown`), plan Sections 38.2 and 38.8, the Linux and Windows READMEs (stopping, running over SSH), these rows. | Historical |
"""


def main():
    if "### 38.8 The launcher keeps running" in Path("notes/framework/framework_plan.md").read_text(encoding="utf-8"):
        raise SystemExit("already done")
    edit("notes/framework/interfaces.md", INTERFACES)
    edit("notes/framework/framework_plan.md", PLAN)
    edit("packaging/README-linux.txt", README_LINUX)
    edit("packaging/README-windows.txt", README_WINDOWS)
    readme = Path("notes/framework/scripts_archive/README.md")
    raw = readme.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n").rstrip("\n") + "\n" + ROWS
    if crlf:
        s = s.replace("\n", "\r\n")
    readme.write_bytes(s.encode("utf-8"))
    print("notes updated")


if __name__ == "__main__":
    main()
