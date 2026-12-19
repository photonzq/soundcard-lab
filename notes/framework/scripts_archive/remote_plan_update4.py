"""framework_plan.md, Section 50: one program at a time, as an instrument serves one controller (the user's choice): one
remote page instead of sessions apart; a request complete when `handle` returns except for the runs a part leaves
going; the REST front end's weight, three routes over the page protocol or a resource per tool (Table 94 redrawn as
the three routes and the resources that may come over them; Table 96's rows); Figure 131's caption. No number of an
equation, table or figure changes. Run from the repository's root."""
from pathlib import Path


def patch(path, pairs):
    p = Path(path); raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for o, n in pairs:
        assert s.count(o) == 1, (s.count(o), o[:90]); s = s.replace(o, n)
    p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", path)


patch("notes/framework/framework_plan.md", [
# ---- 50.2 ----
("""REST interface on the HTTP server the gateway already runs, and an SCPI interface on a TCP socket. A program's session
is a page to the gateway, so its commands go through the same handlers, with the same refusals and replies, and the
pages show what the program set.""",
 """REST interface on the HTTP server the gateway already runs, and an SCPI interface on a TCP socket. The program that
controls is a page to the gateway, so its commands go through the same handlers, with the same refusals and replies,
and the pages show what the program set."""),
# ---- Figure 131's caption ----
("""listener; the remote layer makes each session a page, waits for completion and for fresh results, and hands the
commands to the same handlers as the pages'; the pages see the same state, and that a program rules.*""",
 """listener; the remote layer makes the program one page, waits for completion and for fresh results, and hands the
commands to the same handlers as the pages'; the pages see the same state, and that a program rules.*"""),
# ---- 50.3: one program, one remote page ----
("""**A session is a page without a connection.** Each REST client or SCPI connection gets a number from the same
counter as the page connections. It asks for views as a page does, so that the parts that work only for a shown view
work for it; its replies are tagged with its number (`reply.h`), so it reads its own answers and no page shows them; and
it has no WebSocket queue, since a program asks for results rather than being sent them. The server cannot hold such a
page today. Its `Page` is a WebSocket connection, with the connection, a writer thread and the send queue
(`gateway/src/server.cpp`), `handle` drops a `views` message from a page that is not open (`page_open`), and every
HTTP route's reply carries the one tag `kGwRouteOrigin`, so that two programs would read each other's answers. The
remote layer therefore adds a second kind of page to the server's list: a number from `g_next_page`, its views, no
connection and no writer, and, in place of the queue, the newest frame of each view it shows, kept for the session to
fetch.""",
 """**One program at a time, as one page without a connection.** An instrument serves one controller: the programs that
reach it share its one state and are not kept apart. The remote layer does the same, by the user's choice: every REST
request and the SCPI connection act as one remote page, which the gateway keeps from its start. The remote page asks
for views as a page does, so that the parts that work only for a shown view work for it; its replies are tagged with
its number (`reply.h`), so that the program reads them and no page shows them; and it has no WebSocket queue, since a
program asks for results rather than being sent them. A second program that connects acts through the same remote
page, as a second controller would on a bench instrument; nothing tells them apart, and none is needed. The server
cannot hold such a page today. Its `Page` is a WebSocket connection, with the connection, a writer thread and the send
queue (`gateway/src/server.cpp`), and `handle` drops a `views` message from a page that is not open (`page_open`).
The remote layer therefore adds one page of a second kind to the server's list: a number from `g_next_page`, its
views, no connection and no writer, and, in place of the queue, the newest frame of each view it shows, kept for the
program to fetch. The HTTP routes' common tag `kGwRouteOrigin` stays for the routes that are not the remote layer's."""),
# ---- 50.3: completion as handle gives it ----
("""**Completion is what instruments call operation complete.** A command is complete when every engine command it caused
has been answered, and, for the parts that run something""",
 """**Completion is what instruments call operation complete.** Most of it is there already: `handle` returns only after
the engine has answered every command the message sent, since `gw_cmd` waits for the answer with the gateway's lock
released (`gw_core.cpp`), so a request answered when `handle` returns is complete, except for what a part starts as a
task and leaves running (`gw_spawn`): the FRA's run, a sweep, a recording's start and its export, a preset's load, and
the impedance service's run. A command is complete when every engine command it caused has been answered, and, for the
parts that run something"""),
# ---- 50.4: how heavy the REST front end is ----
("""The REST front end here takes REW's shape: resources with JSON bodies under `/api/v1/` on the gateway's own port (the
`/api/files` routes stay as they are), a description in OpenAPI at `/api/v1/openapi.json`, a choice per request to wait
for completion, and subscriptions through the WebSocket the pages already use. Table 94 drafts the resources.""",
 """The REST front end can be light or heavy. At its lightest it is three routes over the page protocol that exists:
`POST /api/v1/message`, whose body is a page message as interfaces.md, Section 8 defines it and which answers with the
remote page's replies once `handle` returns, or, with `wait=true`, once the run it started has ended; `GET
/api/v1/state`, the state message, whole or one field of it; and `GET /api/v1/traces/{view}`, the newest frame of a
view, or with `after=INDEX` the first whose `first_index` is later, as JSON or as the binary frame the pages get. With
the routes for files, presets and the data folder that exist (Table 93), that covers everything a page does, and its
cost is the remote page, the three routes and the wait on the runs. Its limit is that a program speaks the pages'
messages, which change with the pages; they are documented and versioned only as interfaces.md is. At its heaviest
it is a resource per tool in REW's shape: JSON bodies under `/api/v1/` that name what they set, each turned into the
page messages by code of its own, with an OpenAPI description at `/api/v1/openapi.json`. It reads better and stays
stable while the pages change, at the cost of that code, kept in step with every part by hand. The two do not
exclude each other: the three routes first, and resources over them later for the operations programs use most, each
a fixed translation into page messages, as the SCPI front end's commands are. Table 94 lists both."""),
# ---- Table 94: the three routes, then the resources over them ----
("""| `/api/v1/identity` | GET | The program, its version, the engine and its devices |
| `/api/v1/sessions` | POST, DELETE | Opens a session (its number, the views it asks for) and closes it; takes or releases the lock |
| `/api/v1/state` | GET | The state message, as the pages get it |""",
 """| `/api/v1/message` | POST | A page message, handled as the remote page's (`wait=true`: after the run it started); the remote page's replies |
| `/api/v1/state` | GET | The state message, as the pages get it, whole or one field |
| `/api/v1/traces/{view}` | GET | The newest frame of a view, or with `after=INDEX` the first whose `first_index` is later; JSON or the binary frame |
| `/api/v1/identity` | GET | Over the three routes, later: the program, its version, the engine and its devices |
| `/api/v1/lock` | PUT | The pages read-only while the program holds the lock, or not (Section 50.3) |"""),
("""| `/api/v1/traces/{view}` | GET | The newest trace of a view, or with `after=INDEX` the first whose `first_index` is later; JSON or 32-bit floats |
""", ""),
# ---- Table 95: the lock row ----
("""| `SYSTem:ERRor?`, `SYSTem:LOCK ON\\|OFF` | The error queue; the lock of Section 50.3 | The refusals of the session's requests; `POST /api/v1/sessions` with the lock |""",
 """| `SYSTem:ERRor?`, `SYSTem:LOCK ON\\|OFF` | The error queue; the lock of Section 50.3 | The refusals among the remote page's replies; `PUT /api/v1/lock` |"""),
# ---- Table 96: the REST front end's weight ----
("""| The REST shape | Resources with JSON bodies, as REW; values in the path, as the QA40x | JSON bodies version and describe well in OpenAPI; path values are quick to type in a browser |""",
 """| The REST front end's weight | The three routes over the page protocol; resources per tool; the routes first and resources over them later | The routes cover every page's operation at little code, in the pages' messages; resources read better and stay stable, at code kept in step with the parts |
| The REST shape of resources | Resources with JSON bodies, as REW; values in the path, as the QA40x | JSON bodies version and describe well in OpenAPI; path values are quick to type in a browser |"""),
# ---- 50.7 ----
("""1. **The remote layer and the REST front end.** It serves every language with an HTTP client, needs no new server,
   since the gateway already runs one, and makes the remote layer's sessions, completion and fresh results concrete.""",
 """1. **The remote page and the three REST routes.** They serve every language with an HTTP client, need no new
   server, since the gateway already runs one, and make the remote page, completion and fresh results concrete."""),
("""The first piece of work is the server's page without a connection (Section 50.3);""",
 """The first piece of work is the server's one page without a connection (Section 50.3);"""),
])

f = Path("notes/framework/scripts_archive/fig_remote_control.py")
s = f.read_text(encoding="utf-8")
o = """    d.block("rl", 2, 0, "Remote layer", ["a session as", "a page; waits", "for completion"], role="gw")"""
assert s.count(o) == 1
s = s.replace(o, """    d.block("rl", 2, 0, "Remote layer", ["the program as", "one page; waits", "for completion"], role="gw")""")
s = s.replace("end on a TCP socket: sessions as pages, commands as page messages, completion and fresh results (chosen).",
              "end on a TCP socket: the program as one page, commands as page messages, completion and fresh results\n      (chosen).")
f.write_text(s, encoding="utf-8"); print("patched", f)
