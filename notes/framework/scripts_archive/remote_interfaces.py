"""interfaces.md, Section 39: the REST front end for programs (framework_plan.md, Section 50.9), its references H1 to
H4, and the pointers from Section 8 (the routes, the state's remote field). Anchored edits; each anchor must occur
exactly once, and Section 39 must not exist yet. Run from the repository's root."""
import sys

PATH = "notes/framework/interfaces.md"

SECTION = r"""## 39. Programs over HTTP: the REST front end

A program controls the instrument as a page does, over three HTTP routes on the gateway's own port
(framework_plan.md, Sections 50.4 and 50.9): it sends the pages' messages of Section 8, reads the state message, and
fetches the traces and results the pages are sent. The routes take the gateway's options as the pages do: they listen
where the pages listen (Section 8.9) and ask no password. One program at a time is assumed, as an instrument serves one
controller; every request acts as one page of the gateway, the remote page, and programs that reach the gateway at
once share it. Any language with an HTTP client can use the routes; `frontend/examples/rest_example.py` is a complete
program in Python.

| Route | What it does |
|---|---|
| `POST /api/v1/message[?wait=S]` | Handles one page message as the remote page's; answers with its replies, the messages sent to the remote page meanwhile and the sequence numbers (Section 39.2) |
| `GET /api/v1/state[?field=PATH]` | The state message, as the pages get it, or one field of it (Section 39.3) |
| `GET /api/v1/traces/{name}[?after=N&wait=S]` | The newest message the remote page keeps under a name: a binary frame or a text message (Section 39.4) |
| `OPTIONS` on any of them | The answer to a browser's preflight (Section 39.6) |

Any other path under `/api/v1/` is answered 404 with the list of routes. Every answer of the routes, errors included,
carries `Access-Control-Allow-Origin: *` and `Cache-Control: no-store`; an error's body is a JSON object with `error`,
the reason.

### 39.1 The remote page

The remote page is a page of the server without a WebSocket (`remote_page` in `gateway/src/server.h`). It is made at
the first request to `/api/v1/` and kept until the gateway ends, and the gateway's console says so once ("a program
reached /api/v1/: the remote page is N"). Its number comes from the same count as the pages' (Section 8, the `page`
message), so the state's `replies` name it as they name a page (Section 8.3).

- **Views.** The remote page shows no view at first, so that the gateway does no work for a program that asks for
  nothing. It asks for views with the `views` message as a page does, with a page's rules: a field left out of the
  message keeps its default, so that `scope`, `spectrum`, `spectrogram` and `readout` are on unless the message says
  `false`. A program names every view it wants and every one of those four it does not. A part that serves only a
  page showing its view serves the remote page on the same terms: an FRA start, for one, is taken only from a page
  that shows `fra` (Section 8, the `fra` row).
- **What it keeps.** The gateway sends the remote page what it would send a page with its views, and the remote page
  keeps the newest message under each name, with the count of the messages received under that name, its sequence
  number, from 1. A binary message is kept under the name of its kind (Section 8's header): `scope` (1), `spectrum`
  (2), `spectrogram` (3), `lockin_stream` (4), `out_scope` (5), `out_spectrum` (6), `persist` (7), `histogram` (8) and
  `xy_persist` (9). A text message is kept under its `type`: `readout`, `lockin`, `meters`, `out_readout`,
  `fra_status`, `fra_result`, `fra_impulse`, `impedance_result` and the others of Section 8. The time series of
  Section 8.11 (the spectrogram's rows, the lock-in's kind-4 frames, the meters) keep only their newest message, so a
  program reads the newest rows or frames; a continuous stream reaches a program as a recording (Section 15.5) or the
  lock-in's history (Section 8.2). The state message is not kept: a program asks for it.
- **The scope's and the spectrum's input span.** With a scope trace and a spectrum the remote page keeps the engine's
  input span the result was computed from, `first_index` and `end_index` of the result (Section 10), which the
  answer's headers give (Section 39.4).
- **Messages to it alone.** The text messages sent to the remote page alone, not to a view, such as `fra_reply`,
  `sweep_reply` or a preset's `preset_report`, are numbered in a list of their own, the newest 256 kept, so that a
  request's answer can give those sent while it was handled.
- **Not counted as a page.** The gateway's count of pages leaves the remote page out: its console's "page connected
  (N open)", and the state message, which the gateway builds once a second and after a change only while a page with a
  connection is open. The scope's and the spectrum's results are read for the remote page too.

### 39.2 POST /api/v1/message

The body is one page message, a JSON object with its `type`, exactly as Section 8 gives it (the page's own number,
which a page never sends, is the remote page's); at most 65 536 bytes, as on the WebSocket. Any `Content-Type` is
taken. The gateway hands the message to the same handler as a page's, with the gateway's lock held as for a page, so a
refusal reads as it would on the page. The handler returns once the engine has answered every command the message sent
(`gw_cmd` waits for each answer).

`wait=S` (seconds, 0 or more; 0 when left out) waits, after the handler has returned, until no run that the remote page
started is still going, or for $S$ seconds, whichever comes first, asking every 50 ms with the lock released. The runs
are: an FRA run or alignment, until its status is `complete`, `cancelled` or `failed` (or a later run's status, or the
engine's FRA gone); a sweep of the Sweeps page; an impedance sweep, until its end is read; a recording's start, until the
recorder has registered or failed, and an export, until it is written; and a preset's load, until its report is sent.
A recording itself is not waited for, since it runs until it is stopped or its length ends: a program reads its
progress in the state's `record`. The program gives $S$ with each request; the gateway has no wait of its own.

The answer is a JSON object:

| Field | Content |
|---|---|
| `type` | The message's type |
| `page` | The remote page's number |
| `done` | false while a run the remote page started is still going, when the wait ended at $S$; true otherwise |
| `waited_s` | The seconds waited |
| `replies` | The replies the state tags with the remote page's number (Section 8.3), by their paths, such as `{"tone.message": "ok"}`, read from the state at the answer's time |
| `messages` | The text messages sent to the remote page alone since the request came, in their order, as JSON |
| `sequences` | Every name the remote page keeps, with its newest sequence number, so that a program can ask for what comes after its command (`after=` in Section 39.4) |

A body that is not a JSON object or has no `type`, and a `wait` that is not a number of 0 or more, are answered 400; a
method other than POST 405; a body over 65 536 bytes 413.

Every message but `views` and `display`, which only set what the remote page receives, counts as a change made by a
program: the state's `remote` field (Section 8, the `state` row) holds the last one, `address` (the program's network
address), `type` (the message's type), `time` (seconds since 1970) and `count` (the changes since the gateway started),
or null before the first. Every page's header shows "A program at ADDRESS sent TYPE" for 5 s after a change among its
messages, after Stop output's reply, with the time in its title (Section 8.3); a page opened after the change does not
show it. No page is locked: the pages and the program share every setting, as two pages do (framework_plan.md, Section
50.3), and an open page shows a setting the program changed as it shows one another page changed.

### 39.3 GET /api/v1/state

The state message of Section 8, built when it is asked for, exactly as the pages get it, `application/json`. `field=`
with a dotted path, members by name and a list's elements by their index from 0, such as `spectrum.complete`,
`sources.0.on` or `remote.type`, answers with that one value as JSON (a text as a JSON string); a path the state does
not hold is answered 404. A method other than GET is answered 405.

### 39.4 GET /api/v1/traces/{name}

The newest message the remote page keeps under the name (Section 39.1): a binary message as `application/octet-stream`,
byte for byte as the pages get it, its 32-byte header included; a text message as `application/json`. The answer's
headers give its sequence number, `Message-Sequence`, and for a scope trace or a spectrum the input span,
`Message-First-Index` and `Message-End-Index` (capture indices; the span's length over the input's rate is the time of
input the result was computed from).

`after=N` (a sequence number; 0, any, when left out) asks for a message numbered above $N$, and `wait=S` waits up to
$S$ seconds for one; a message that comes meanwhile is answered at once. When none is newer than $N$ by the end of the
wait, the answer is 204 with no body and `Message-Sequence: N`. A name under which nothing has come is answered 404 with
`error` and, where a view brings messages of that name, `view`, the view to ask for; while the remote page does not
show that view the error says so: "nothing has come under histogram; ask for the view first: {"type": "views",
"histogram": true}". A sequence number counts every message kept under the name, so a program that asks with `after=`
the number it last read misses none of the newest-only messages it could have read, and skips those that came between
two of its requests, as a page that draws at a lower rate does.

**A fresh result.** A setting's change reaches a result only after the input measured with it (framework_plan.md,
Section 50.3, Eq. 178). A program restarts the spectrum's average with `{"type": "spectrum", "action": "restart"}`,
takes `sequences.readout` from the answer, follows `readout` with `after=` and `wait=` until its `segments` reaches its
`target` (or 1 for an unbounded average), and then fetches `spectrum`. The scope's trace after a change is the next
one: a result published before a command that changed the settings is not sent (Section 8).

### 39.5 Reading a binary frame

A frame's header is the 32 bytes of Section 8's table, little-endian: `kind`, `channels`, `points` and `flags` as
32-bit unsigned integers, then `x0` and `dx` as 64-bit floats. For a scope trace (kind 1) and a spectrum (kind 2) the
header is followed by `channels` × `points` 32-bit floats, channel after channel: samples in full scale for the scope,
dB re full scale for the spectrum, value $k$ of a row at $x_0 + k\,dx$ (seconds from the trigger, or hertz). With flag
bit 0 the scope's values are minimum-maximum pairs, alternating, `points` twice the pairs and pair $k$ at
$x_0 + k\,dx$; with flag bit 1 a spectrum's last row is the cross-spectrum of the channel pair. The other kinds' layouts
are those of Section 8 (spectrogram rows and the lock-in's frames) and Sections 24.5, 29 and 33.5 (the pictures and the
histogram). In Python:

```python
import struct
import numpy as np

kind, channels, points, flags, x0, dx = struct.unpack_from("<IIIIdd", frame, 0)
values = np.frombuffer(frame, dtype="<f4", count=channels * points, offset=32).reshape(channels, points)
x = x0 + dx * np.arange(points)  # for minimum-maximum pairs: values[:, 0::2] and values[:, 1::2] at x0 + dx * k
```

The example program draws the scope's pairs as a band and the spectrum on a logarithmic frequency axis.

### 39.6 Pages of other sites, and the browsers' limits

The routes refuse no request for its origin, by the user's choice, so that plug-ins, pages served from other sites with
JSON snippets of settings, can drive the instrument from a browser (framework_plan.md, Section 50.9). A browser lets a
page of another site read an answer only when the answer allows the page's origin [H1, §3.3.3]; every answer of the
routes carries `Access-Control-Allow-Origin: *`, which serves requests sent without credentials, as `fetch()` sends
them by default [H1, §3.3.5], and `Access-Control-Expose-Headers: Message-Sequence, Message-First-Index,
Message-End-Index`, so that such a page reads the sequence numbers too. A `POST` with `Content-Type`
`application/json` is sent only after a preflight, an `OPTIONS` request with `Origin` and
`Access-Control-Request-Method` [H1, §2.2.2 and §4.8]. CivetWeb answers a preflight itself before any route runs, with
its defaults `access_control_allow_origin`, `access_control_allow_methods` and `access_control_allow_headers`, all `*`:
200, `Access-Control-Allow-Origin: *`, the method and the headers asked for, and `Access-Control-Max-Age: 60`
(`civetweb.c`, the request's step "Check for CORS preflight requests"). It does so for every path of the gateway, the
pages' routes included, as it did before the REST routes. An `OPTIONS` request without those headers reaches the route,
which answers 204 with `Access-Control-Allow-Methods: GET, POST, OPTIONS` and `Access-Control-Allow-Headers:
Content-Type`.

Two limits of the browsers remain, whatever the gateway answers. A plug-in served over HTTPS may reach the gateway at
`http://127.0.0.1` or `http://[::1]`, which count as potentially trustworthy [H2, §3.1], but its request to the
gateway's network address over plain HTTP is blocked as mixed content [H3, §4.4]. And Chrome, from version 142, asks
the user's permission before a page of a public site reaches an address on the local network or the loopback; with that
permission it exempts a request to a private address written as a number from the mixed-content block [H4].

### 39.7 Its checks

`gateway/checks/remote_check.cpp` drives the routes through the gateway's own server on a loopback port, with a
stand-in for the engine's commands: the remote page made at the first request and left out of the count of pages; the
state and a field; the preflight and a request with another site's `Origin`; a tone's reply and the program's last
change; an engine's refusal among the replies; the requests refused (not JSON, no type, a bad wait, a wrong method, a
body over 64 KiB, a path that is no route); a scope frame byte for byte with its sequence number and input span; a wait
with `after=` that ends with no content and one that ends when the next frame comes; a text message by its type; a
name under which nothing came; the FRA's reply gathered in the answer; and a wait for an impedance sweep that the remote
page started, ended by the sweep's end. `frontend/checks/remote_live_check.py` starts an engine and a gateway on ports
of their own and drives the routes over HTTP: the state, a tone set and followed by a page connection's state, a fresh
spectrum after a restart, the scope, an FRA run with `wait=`, a refused start's reply, the preflight and another site's
`Origin`, and the example program run once. `frontend/checks/remote_pages_follow_check.py` opens each page in a
headless browser, changes one of its settings over `POST /api/v1/message` and waits for the page to show it: the main
page's FFT length, the Generator diagram's tone (the tone dialog's fields follow the state while the dialog is open and
when it opens), the lock-in's history, the FRA's points, the Sweeps page's settle time, the impedance's start
frequency, the meters' interval, and the Files page's autosave and recording length, each set back afterwards; and the
header's note. `frontend/checks/header_check.js` checks the note's 5 s, and that the same change does not show it
again.

"""

REFS = r"""- [H1] WHATWG, Fetch Standard, Living Standard, last updated 17 December 2026: §2.2.2 "Headers" (a `Content-Type`
  is a CORS-safelisted request-header only as `application/x-www-form-urlencoded`, `multipart/form-data` or
  `text/plain`); §3.3.3 "HTTP responses" (`Access-Control-Allow-Origin`, `-Methods`, `-Headers`, `-Expose-Headers`; a
  preflight's answer has an ok status such as 200 or 204); §3.3.5 "CORS protocol and credentials" (`*` serves requests
  without credentials); §4.8 "CORS-preflight fetch". https://fetch.spec.whatwg.org/ (read 18 December 2026)
- [H2] W3C, Secure Contexts, Editor's Draft of 10 November 2023, §3.1 "Is origin potentially trustworthy?"
  (127.0.0.0/8 and ::1/128 are potentially trustworthy; no rule makes a private network address so).
  https://w3c.github.io/webappsec-secure-contexts/ (read 18 December 2026)
- [H3] W3C, Mixed Content Level 2, First Public Working Draft of 14 October 2020, §4.4 "Should fetching request be
  blocked as mixed content?". https://w3c.github.io/webappsec-mixed-content/level2.html (read 18 December 2026)
- [H4] Chrome for Developers, blog post on Local Network Access, 9 June 2025, updated 29 September 2025 (the
  permission prompt for a public site's requests to the local network or the loopback, launching in Chrome 142; such
  requests to a private address given as a number exempt from mixed-content checks).
  https://developer.chrome.com/blog/local-network-access (read 18 December 2026)
"""

# Section 8: the routes among what the gateway serves, and the state's remote field
INTRO_OLD = """colours at
`/theme.css` (Section 9) and the WebSocket at `/ws`."""
INTRO_NEW = """colours at
`/theme.css` (Section 9), the WebSocket at `/ws`, and the REST routes for programs under `/api/v1/` (Section 39)."""
STATE_OLD = """`devices` (`refreshes`, `inputs` and `outputs`: per endpoint `id`, `name`, `default`, `rate`, `channels`, `format`, `exclusive`, true if it accepts a format in exclusive mode, and `in_use`; Section 17.6)."""
STATE_NEW = """`devices` (`refreshes`, `inputs` and `outputs`: per endpoint `id`, `name`, `default`, `rate`, `channels`, `format`, `exclusive`, true if it accepts a format in exclusive mode, and `in_use`; Section 17.6), `remote` (a program's last change over the REST routes, `address`, `type`, `time` and `count`, or null; Section 39.2)."""


def main():
    with open(PATH, encoding="utf-8", newline="") as f:
        text = f.read()
    crlf = "\r\n" in text
    text = text.replace("\r\n", "\n")
    if "\n## 39. " in text:
        sys.exit("Section 39 exists already")
    anchors = [("\n## References\n", 1), (INTRO_OLD, 1), (STATE_OLD, 1)]
    for a, n in anchors:
        if text.count(a) != n:
            sys.exit(f"anchor found {text.count(a)} times: {a[:60]!r}")
    text = text.replace("\n## References\n", "\n" + SECTION + "## References\n")
    text = text.replace(INTRO_OLD, INTRO_NEW).replace(STATE_OLD, STATE_NEW)
    if not text.endswith("\n"):
        text += "\n"
    text += REFS
    if crlf:
        text = text.replace("\n", "\r\n")
    with open(PATH, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    print("Section 39 written")


if __name__ == "__main__":
    main()
