"""Plan Section 50.9: the first build's scope (the remote page and the three REST routes), with the open choices as
cases. Anchored edits; each anchor must occur exactly once, and Section 50.9 must not exist yet."""
import sys

PLAN = "notes/framework/framework_plan.md"

SCOPE = r"""### 50.9 The first build: the remote page and three routes

The light REST front end of Section 50.4 is built first, by the user's choice, and nothing else of this section. It
makes the remote page, completion and the routes concrete at little code, and the SCPI front end, the resources per
tool and HiSLIP can be added on top of it later without changing it. This subsection fixes what the first build
contains, what it leaves out and how it is checked; the routes' contract goes into interfaces.md as a section of its
own once they are built.

**The remote page is a page of the server without a connection.** The server (`gateway/src/server.cpp`) gains one
page of a second kind. It is made at the first request to `/api/v1/` and kept until the gateway ends, so that a gateway
no program uses works as it does today. Its number comes from `g_next_page`, as a page's does. It has views as a page
has, none at first, which the program sets with the `views` message, so that the gateway does no work for a program
that asks for nothing. It has no connection, no writer thread and no send queue. Where `deliver` would put a message in
a page's queue, the remote page keeps instead the newest message of each name, with the count of the messages of that
name it has received, its sequence number: a binary frame under its view's name (`scope`, `spectrum`, `persist`,
`histogram` and the others of interfaces.md, Section 8), the lock-in stream's frames under `lockin_stream`, and a text
message under its `type` (`readout`, `lockin`, `meters`, `fra_status`, `fra_result`, `impedance_result` and the
others). The time series keep only their newest message, so that a program reads the newest rows or frames, while the
continuous streams stay with the pages and the recorder (Section 50.6). The state message is not kept, since a program
asks for it when it wants it, and the gateway's once-a-second sending of the state leaves the remote page out, so that
no state message is built for it. The text messages sent to the remote page alone while one of its requests is handled,
such as a `fra_reply` or a preset's report, are also gathered for that request's answer.

**Three routes reach the remote page.**

1. `POST /api/v1/message` takes one page message as its body, a JSON object with its `type`, exactly as a page sends
   it (interfaces.md, Section 8), and hands it to `handle` as the remote page's, through `gw_handle` with the remote
   page's number and with the gateway's lock held as `gw_page_message` holds it. It answers with a JSON object: the
   replies stored for the remote page (the paths that the state's `replies` tags with its number, with their text),
   the text messages sent to it while the message was handled, and the sequence number of every name it keeps, so
   that the program can ask for what comes after its command. With `wait=S` it answers once no run that the message
   started is still going, or after $S$ seconds, and says which of the two ended the wait. The runs are the FRA's run,
   a sweep, an impedance sweep, a recording's start and its export, and a preset's load (Section 50.3); each of these
   parts answers whether a run that the remote page started is still going. The program gives $S$ with each request,
   so the gateway has no wait of its own to set.
2. `GET /api/v1/state` answers with the state message as the pages get it, built when it is asked for. With `field=`
   and a dotted path, such as `spectrum.complete` or `sources.0.on`, it answers with that one field.
3. `GET /api/v1/traces/{name}` answers with the newest message that the remote page keeps under the name: a binary
   frame as `application/octet-stream`, byte for byte as the pages get it, its 32-byte header included
   (interfaces.md, Section 8), or a text message as `application/json`. A header of the answer carries the message's
   sequence number and, for the scope and the spectrum, the engine's input span the result was computed from,
   `first_index` and `end_index` (Section 50.3). With `after=N` and `wait=S` it answers with the first message after
   number $N$, waiting up to $S$ seconds, and with no content when none came in that time. A name under which nothing
   has come is answered as not found, with the view to ask for where a view brings it.

The routes for files, presets and the data folder that exist (Table 93) stay as they are, so that with the three
routes a program can do what a page does. Every request that changes something goes through `POST /api/v1/message`,
and no `GET` changes anything.

**What the first build leaves out.** It leaves out the resources per tool and their OpenAPI description, the identity
route, the SCPI front end, HiSLIP and discovery (Sections 50.4 to 50.6), and Section 79.6's password, which is not
built for the pages either. It also leaves out the gateway's own wait for the $K$-th segment of a restarted average
(Eq. 178): a program gets the same with the spectrum's `action` `restart`, the sequence numbers and the state's
`spectrum.complete`, and the gateway's wait comes with the SCPI front end, whose `INITiate` needs it.

**Three choices are open before the build.**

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

**The build is checked twice.** A check program of the gateway, `gateway/checks/remote_check.cpp`, drives the three
routes' handlers without an engine, through the command hook, as the other check programs there do. A live check,
`frontend/checks/remote_live_check.py`, starts an engine and a gateway on ports of their own and drives the routes over
HTTP: a tone set and read back from the state, a spectrum fetched after a restart, an FRA run with `wait`, a refused
message's reply, and the choices above as they are made. Both builds, with MSVC at warning level 4 on Windows and with
gcc's `-Wall -Wextra` on Linux, stay free of warnings.

"""

ORDER_OLD = """way only: each part that runs something answers whether a run the remote page started is still going. The pages gain the
header's note that a program holds the instrument.
"""
ORDER_NEW = """way only: each part that runs something answers whether a run the remote page started is still going. The pages may
gain the header's note that a program holds the instrument. Section 50.9 gives the scope of the first build.
"""

NEXT = "## 51. Eight additions on what the program already computes\n"


def main():
    with open(PLAN, encoding="utf-8", newline="") as f:
        text = f.read()
    if "### 50.9 " in text:
        sys.exit("Section 50.9 exists already")
    for anchor in (ORDER_OLD, NEXT):
        n = text.count(anchor)
        if n != 1:
            sys.exit(f"anchor found {n} times: {anchor[:60]!r}")
    text = text.replace(ORDER_OLD, ORDER_NEW)
    text = text.replace(NEXT, SCOPE + NEXT)
    with open(PLAN, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    print("Section 50.9 written")


if __name__ == "__main__":
    main()
