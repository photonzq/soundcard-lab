"""Plan Section 50: the user's choices for the first build (no guards, so that plug-ins on other sites can use the
routes, with CORS; no lock, the pages follow the program and show a short note; binary frames, documented with an
example program; built in a clone). Anchored edits; each anchor must occur exactly once."""
import sys

PLAN = "notes/framework/framework_plan.md"

EDITS = [
    # 50.3: the lock
    (
        """**A program can take the instrument.** An instrument under remote control shows it and can lock its front panel. Here
every page's header would show that a program holds the instrument, and from where, and the program may take an
exclusive lock that makes the pages read-only until it ends (HiSLIP's exclusive lock maps onto the same lock,
Section 50.6). Whether a lock is offered, and whether pages may break it, are choices (Section 50.8).
""",
        """**A program does not lock the pages out.** Many instruments under remote control lock their front panel. Here, by the
user's choice, a program takes no lock: the pages and the program share every setting, as two pages do, since many
users dislike a front panel locked by remote control. The pages follow what a program sets through the state message,
as they follow another page, and their header shows for a few seconds that a program changed something, and from
where (Section 50.9). HiSLIP's locks would have nothing to map onto, so a HiSLIP server would grant them without
effect on the pages (Section 50.6).
""",
    ),
    # 50.4: the front server's checks
    (
        """Since it shares the pages' port, a web server in front of the gateway (Section 79) gives it the pages' encryption and
password, and Section 79.6's checks apply to it as they would to the pages: a page of another site, whose request
carries that site's `Origin`, is refused at `/api/v1/` as at the WebSocket, while a program, which sends no `Origin`,
passes. A program cannot fill in a sign-in page, so with Section 79.6's password it sends the password, or a token it
was given, in the request's `Authorization` header.
""",
        """Since it shares the pages' port, a web server in front of the gateway (Section 79) gives it the pages' encryption and
password. A program cannot fill in a sign-in page, so with Section 79.6's password it sends the password, or a token
it was given, in the request's `Authorization` header. Section 79.6's check of the `Origin` is for the pages'
WebSocket; the routes of `/api/v1/` take requests from pages of other sites, by the user's choice (below).
""",
    ),
    # 50.4: open to other sites' pages, with CORS
    (
        """**Without a password the REST front end is as open as the pages.** Every device on the network can then drive the
instrument through `/api/v1/` as it can through the pages today (interfaces.md, Section 8.9), and nothing more needs
setting up. What still needs a guard is a page of another site in a browser on the network, which can send requests to
the gateway's address. Two rules stop it without a password. Section 79.6's check of the `Origin` against the `Host`
refuses such a request. And every request that changes something takes a JSON body: a browser sends another site's
request without first asking the server only when its `Content-Type` is `application/x-www-form-urlencoded`,
`multipart/form-data` or `text/plain` [RC11, §2.2.2], and for `application/json` it first sends a preflight request
[RC11, §4.4 and §4.8], which the gateway does not approve. No `GET` changes anything. The pages' WebSocket has no such
guard today (Section 79.6), so these rules cost the REST front end nothing the pages already give away.
""",
        """**Without a password the REST front end is as open as the pages, and pages of other sites may use it.** Every device
on the network can then drive the instrument through `/api/v1/` as it can through the pages today (interfaces.md,
Section 8.9), and nothing more needs setting up. A page of another site, opened in a browser on the network, can reach
the routes too, and by the user's choice this is kept on purpose: plug-ins, pages served from elsewhere that hold JSON
snippets of settings, may drive the instrument through `POST /api/v1/message`. Such a page's request carries its
site's `Origin`. A browser sends it a `POST` with `Content-Type` `application/json` only after a preflight request,
since only `application/x-www-form-urlencoded`, `multipart/form-data` and `text/plain` are sent without one
[RC11, §2.2.2 and §4.8], and lets the page read an answer only when the answer allows the page's origin
[RC11, §3.3.3]. The routes therefore answer every request with `Access-Control-Allow-Origin: *`, which serves requests
without credentials [RC11, §3.3.5], and approve the preflight `OPTIONS` request with an ok status and
`Access-Control-Allow-Methods` and `Access-Control-Allow-Headers` that name the routes' methods and `Content-Type`
[RC11, §3.3.3 and §4.8]. No `GET` changes anything. The pages' WebSocket checks no `Origin` either (Section 79.6), so
the routes give away nothing the pages do not already give.

Two limits of the browsers remain, whatever the gateway answers. A plug-in served over HTTPS may reach the gateway at
`http://127.0.0.1`, which counts as potentially trustworthy [RC14, §3.1], but its request to the gateway's network
address over plain HTTP is blocked as mixed content [RC15, §4.4]; the gateway would need HTTPS (Section 79) for such a
plug-in to reach it on the network. And Chrome, from version 142, asks the user's permission before a page of a public
site reaches an address on the local network or the loopback, and then exempts requests to a private address given as
a number from the mixed-content block [RC16].
""",
    ),
    # Table 94: the lock row goes
    (
        """| `/api/v1/lock` | PUT | The pages read-only while the program holds the lock, or not (Section 50.3) |
""",
        "",
    ),
    # Table 95: SYSTem:LOCK goes
    (
        """| `SYSTem:ERRor?`, `SYSTem:LOCK ON\\|OFF` | The error queue; the lock of Section 50.3 | The refusals among the remote page's replies; `PUT /api/v1/lock` |
""",
        """| `SYSTem:ERRor?` | The error queue | The refusals among the remote page's replies |
""",
    ),
    # Table 96: title and the decided rows
    (
        "*Table 96. The open choices of remote control.*\n",
        "*Table 96. The choices of remote control, open and decided.*\n",
    ),
    (
        """| The guards against other sites' pages | The `Origin` check and JSON-only changes for REST, the refusal of an HTTP request line on the SCPI socket, always on; the same, switched by an option | Always on costs a program nothing, since a program sends no `Origin`, posts JSON and speaks SCPI; an option exists only for a client that cannot |
""",
        """| The guards against other sites' pages | The `Origin` check and JSON-only changes for REST, the refusal of an HTTP request line on the SCPI socket, always on; the same, switched by an option; none | Decided for REST by the user: none, so that plug-ins on other sites' pages can use the routes, which answer CORS (Sections 50.4 and 50.9); the SCPI socket's refusal stays open |
""",
    ),
    (
        """| The lock | None; the program may lock the pages; the pages may break a lock | Without one, a page and a program can change the same setting; with one, a test run is safe from a hand at the pages |
""",
        """| The lock | None; the program may lock the pages; the pages may break a lock | Decided by the user: none, since many users dislike a locked front panel; the pages follow the program's settings and show a short note (Sections 50.3 and 50.9) |
""",
    ),
    (
        """| Arrays over REST | 32-bit floats as `application/octet-stream`; base64 in JSON, as REW; both, chosen per request | Raw is the smallest and fastest; base64 fits clients that read JSON only |
""",
        """| Arrays over REST | 32-bit floats as `application/octet-stream`; base64 in JSON, as REW; both, chosen per request | Decided by the user: the binary frames as the pages get them, documented with an example program that reads and plots them (Section 50.9) |
""",
    ),
    (
        """| The REST front end's weight | The three routes over the page protocol; resources per tool; the routes first and resources over them later | The routes cover every page's operation at little code, in the pages' messages; resources read better and stay stable, at code kept in step with the parts |
""",
        """| The REST front end's weight | The three routes over the page protocol; resources per tool; the routes first and resources over them later | Decided by the user: the three routes, built first (Section 50.9); resources over them stay open |
""",
    ),
    # 50.9: the choices made
    (
        """**Three choices are open before the build.**

1. *The guards against other sites' pages.* The `Origin` check refuses a request whose `Origin` names a host other than
   its `Host`, and JSON-only changes refuse a `POST` whose `Content-Type` is not `application/json` (Section 50.4).
   They can be always on, switched by an option, or left out of the first build. Always on costs a program nothing,
   since a program sends no `Origin` and posts JSON. An option serves a client that cannot post JSON. Left out, a page
   of any site that a browser on the network opens can set the instrument through `/api/v1/message` with a form's
   request, as it can through the pages' WebSocket today, which checks no `Origin` either (Section 79.6).
2. *What the pages show of a program.* The pages can show nothing of it in the first build; a note in the header while
   the remote page has had a request in the last few seconds, with the program's address; or that note and the lock of
   Section 50.3. With nothing, the build stays in the gateway and the pages are as they are. The note tells a user at
   the pages that a program is acting, at a change to every page's header (interfaces.md, Section 8.3). The lock also
   keeps a hand at the pages from changing a test run, at a read-only mode of every page besides.
3. *The form of the arrays.* The traces can go as binary frames only, exactly as the pages get them; also as JSON with
   the values as numbers; or also as JSON with the values in base64. Binary frames need a program to read the 32-byte
   header, a few lines with Python's `struct` module or NumPy. The JSON forms suit clients that read JSON alone, at a
   decoder in the gateway for each of the nine binary kinds and, for numbers in text, answers several times the size.
""",
        """**The user made three choices for the build.** The cases were weighed in this subsection before they were asked.

1. *No guard against other sites' pages, by design.* The routes refuse no `Origin` and take any `Content-Type`, so that
   plug-ins, pages on other sites that hold JSON snippets of settings, can drive the instrument. They answer CORS, so
   that such a page can send JSON and read the answers: `Access-Control-Allow-Origin: *` on every answer, and an
   `OPTIONS` preflight approved for the routes' methods and `Content-Type` (Section 50.4). The cases weighed were the
   `Origin` check and JSON-only changes always on, the same behind an option, and none.
2. *No lock; the pages follow the program and show a short note.* A program and the pages share every setting, as
   two pages do. A program's change reaches the pages through the state message, as another page's does, and each
   page shows the changed setting in its controls; the build checks this page by page and makes a page that does not
   follow do so where that is easy. The state carries the program's last change, its address, the message's `type`
   and the time, and every page's header shows for 5 s that a program at that address changed something, as one of
   the header's messages, which move only among one another (interfaces.md, Section 8.3), as Stop output's reply does.
   The cases weighed were nothing at all, the note alone, and the note with the lock of Section 50.3.
3. *Binary frames, documented, with an example program.* The traces go only as the binary frames the pages get. The
   routes' section in interfaces.md documents them for a program, the 32-byte header and each kind's layout as
   interfaces.md, Section 8 gives them, and an example program, `frontend/examples/rest_example.py`, in Python with
   NumPy and Matplotlib, connects to the gateway, sets a tone, restarts the spectrum, waits for a fresh one, reads the
   scope and the spectrum as frames and plots them. The cases weighed were binary frames alone, JSON with the values as
   numbers besides, and JSON with the values in base64 besides, the last two at a decoder in the gateway for each of
   the nine binary kinds.
""",
    ),
    # 50.9: the checks
    (
        """HTTP: a tone set and read back from the state, a spectrum fetched after a restart, an FRA run with `wait`, a refused
message's reply, and the choices above as they are made. Both builds, with MSVC at warning level 4 on Windows and with
gcc's `-Wall -Wextra` on Linux, stay free of warnings.
""",
        """HTTP: a tone set and read back from the state, a spectrum fetched after a restart, an FRA run with `wait`, a refused
message's reply, a preflight answered with the CORS headers and a request with another site's `Origin` taken, and the
program's last change in the state. The example program is run once against a gateway with a loopback. Both builds,
with MSVC at warning level 4 on Windows and with gcc's `-Wall -Wextra` on Linux, stay free of warnings. The build is
made in a clone of its own on the local disk with its own build folder, as the user chose, merged into main when done,
and the clone and its build folder are then removed.
""",
    ),
    # references
    (
        """  §2.9 "Port blocking" (the bad ports, which include 111 and not 4880, 5025 or 8765); §4.4 "HTTP fetch", step 4.1,
  and §4.8 "CORS-preflight fetch" (a request with a header that is not safelisted is preceded by a preflight).
  https://fetch.spec.whatwg.org/ (read 18 December 2026)
""",
        """  §2.9 "Port blocking" (the bad ports, which include 111 and not 4880, 5025 or 8765); §3.3.3 "HTTP responses"
  (`Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`; a preflight's answer
  has an ok status such as 200 or 204); §3.3.5 "CORS protocol and credentials" (`*` serves requests without
  credentials, not those with); §4.4 "HTTP fetch", step 4.1, and §4.8 "CORS-preflight fetch" (a request with a header
  that is not safelisted is preceded by a preflight). https://fetch.spec.whatwg.org/ (read 18 December 2026)
- [RC14] W3C, Secure Contexts, Editor's Draft of 10 November 2023, §3.1 "Is origin potentially trustworthy?" (127.0.0.0/8
  and ::1/128 are potentially trustworthy; no rule makes a private network address so).
  https://w3c.github.io/webappsec-secure-contexts/ (read 18 December 2026)
- [RC15] W3C, Mixed Content Level 2, First Public Working Draft of 14 October 2020, §2 (a potentially trustworthy URL
  is a priori authenticated) and §4.4 "Should fetching request be blocked as mixed content?" (a request from a secure
  page to any other plain-HTTP URL is blocked). https://w3c.github.io/webappsec-mixed-content/level2.html
  (read 18 December 2026)
- [RC16] Chrome for Developers, blog post on Local Network Access, 9 June 2025, updated 29 September 2025 (a public
  site's requests to the local network or the loopback need the user's permission, the prompt launching
  in Chrome 142; such requests to a private address given as a number are exempt from mixed-content checks; it
  replaces Private Network Access). https://developer.chrome.com/blog/local-network-access (read 18 December 2026)
""",
    ),
]


def main():
    with open(PLAN, encoding="utf-8", newline="") as f:
        text = f.read()
    for old, new in EDITS:
        n = text.count(old)
        if n != 1:
            sys.exit(f"anchor found {n} times: {old[:70]!r}")
    for old, new in EDITS:
        text = text.replace(old, new)
    with open(PLAN, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    print(f"{len(EDITS)} edits applied")


if __name__ == "__main__":
    main()
