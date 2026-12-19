"""Plan Section 50.9 as built: the REST front end's first build, its details settled in the build, the finding on
CivetWeb's own preflight answers, the pages that follow a program, the checks and their results, and what is open;
Section 50's heading. Anchored edits; each anchor must occur exactly once. Run from the repository's root."""
import sys

PLAN = "notes/framework/framework_plan.md"

POINT_OLD = """contains, what it leaves out and how it is checked; the routes' contract goes into interfaces.md as a section of its
own once they are built.
"""
POINT_NEW = """contains, what it leaves out and how it is checked; the routes' contract is interfaces.md, Section 39, and Section
50.10 records the build.
"""

HEAD_OLD = "## 50. Control by programs, as an instrument is controlled (planned)\n"
HEAD_NEW = "## 50. Control by programs, as an instrument is controlled (the REST front end built, Section 50.9)\n"

NEXT = "## 51. Eight additions on what the program already computes\n"

ASBUILT = r"""### 50.10 The first build as built

The first build follows Section 50.9 with the user's three choices, and interfaces.md, Section 39 gives its contract.
The remote page is in `gateway/src/server.cpp` (`remote_page`, `remote_latest`, `remote_sequences`,
`remote_direct_since`), the routes in `gateway/src/remote.cpp`, the question whether a run the remote page started is
still going in each part that runs one (`fra_run_going`, `sweep_run_going`, `impedance_run_going`,
`record_run_going`, `preset_run_going`), the state's `remote` field in `remote_state`, and the header's note in
`frontend/web/header.js`. The scope's and the spectrum's input span reach the remote page with their frames
(`gw_send_frame`'s two new arguments, from the engine's result header), and the core reads the engine's scope and
spectrum also when the remote page is the only page.

**Details the build settled within the scope.** The headers of a traces' answer are `Message-Sequence`,
`Message-First-Index` and `Message-End-Index`. A wait with `after=` that ends with nothing newer is answered 204, and
a name under which nothing has come 404, with the view to ask for. A `views` message from a program has a page's
defaults, so a program names the four views a new page shows (scope, spectrum, spectrogram, readout) when it does not
want them; an FRA start is taken only while the remote page shows `fra`, as from a page. Every message but `views` and
`display` counts as a program's change, which every page's header shows for 5 s as "A program at ADDRESS sent TYPE".
A request's wait asks the parts every 50 ms with the gateway's lock released, and the gateway's stop ends every wait.
The text messages to the remote page alone are kept to the newest 256, and a message body to 65 536 bytes, as on the
WebSocket. Any `Content-Type` is taken.

**CivetWeb answers every preflight itself.** A browser's preflight, an `OPTIONS` request with `Origin` and
`Access-Control-Request-Method`, never reaches a route: CivetWeb answers it before any handler runs, with its defaults
`access_control_allow_origin`, `access_control_allow_methods` and `access_control_allow_headers`, all `*`, so with 200,
any origin, and the method and the headers asked for (`gateway/third_party/civetweb/civetweb.c`, the request's step
"Check for CORS preflight requests"). This is what plug-ins need, and the routes' own answer to `OPTIONS` serves only
a request without those headers. It holds for every path of the gateway and held before this build: a page of another
site could already send a JSON `POST` to `/stop` or `/api/snapshot`, the preflight approved, though without reading
the answer. Section 79.6's check of the `Origin`, if it is built for the pages' routes, must therefore refuse the
request itself, or set CivetWeb's `access_control_allow_methods` empty, which makes CivetWeb leave the preflight to the
routes.

**The pages follow a program.** Each page was opened in a headless browser, one of its settings changed over
`POST /api/v1/message`, and the page's control read until it showed the new value, then set back the same way: the
main page's FFT length, the Generator diagram's tone 1, the Lock-in page's history, the FRA page's points, the Sweeps
page's settle time, the Impedance page's start frequency, the Meters page's interval, and the Files page's autosave
and recording length all followed, and the header showed the program's note. No page needed a change. The Generator
page's tone dialog fills its fields from the state while it is open and when it opens, so a closed dialog's field is
not what the page shows; the diagram's block is. The Filters page and the Calibration page were not changed by the
check, since that would replace the user's filter or calibration; the Filters page takes a filter applied elsewhere
into its form (Section 86.14), and the Calibration page writes its file's fields from every state.

**Checks and their results.** Each line gives the check, where it ran and what it found.

- The Windows build, MSVC at warning level 4, in a fresh build folder: no warning.
- The Linux build of the gateway and three checks, gcc with `-Wall -Wextra`: one warning, `add_ipv6` unused in
  `gateway/src/net_addresses.cpp`, which is older than this build.
- `gateway/checks/remote_check.cpp`: 76 of 76 on Windows and on Linux.
- Every check program that needs no sound card on Windows (`build.ps1 -RunChecks`: the engine's diagnostics, the
  gateway's check programs and the pages' Node checks): all passed but `header_check.js`, which matched the old text of
  the messages' rule in `style.css`; brought to the new rule, it passes and checks the note too. `replies_check` 260 of
  260 and `queue_check` 127 of 127 also on Linux.
- `frontend/checks/remote_live_check.py` on the Windows computer, whose built-in microphones hear its speakers (no
  loopback): all passed. A fresh spectrum came after the restart, with its input span later than the one before; the
  example program found the tone through the room at the bin
  nearest 1 kHz, 1001.95 Hz at −42.8 dBFS; an FRA run of 5 points took 1.7 s. In one run of three the FRA's
  alignment through the room failed, an end state that ended the wait as it should; the check accepts any end state
  and reads the result only after a complete run.
- `frontend/checks/remote_pages_follow_check.py`: all passed, as above.
- The live checks were not run on the Linux machine, where the user's own instance of the program was running.

**Open.** The example program's tone message names no outputs and no bin lock, so the tone plays where the gateway's
stored settings say, outputs 1 and 2 by default; whether it should name them is the user's choice. Everything Section
50.9 leaves out stays open.

"""


def main():
    with open(PLAN, encoding="utf-8", newline="") as f:
        text = f.read()
    crlf = "\r\n" in text
    text = text.replace("\r\n", "\n")
    if "### 50.10 " in text:
        sys.exit("Section 50.10 exists already")
    for a in (HEAD_OLD, NEXT, POINT_OLD):
        if text.count(a) != 1:
            sys.exit(f"anchor found {text.count(a)} times: {a[:60]!r}")
    text = text.replace(HEAD_OLD, HEAD_NEW).replace(NEXT, ASBUILT + NEXT).replace(POINT_OLD, POINT_NEW)
    if crlf:
        text = text.replace("\n", "\r\n")
    with open(PLAN, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    print("Section 50.10 written")


if __name__ == "__main__":
    main()
