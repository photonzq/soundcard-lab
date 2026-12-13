"""The gateway's queue by kind and by bytes (interfaces.md, Section 8.11) in the texts that still described the queue of
64 messages: Section 8's "Sending to pages", Section 24.5's picture sent again from the cache, and server.h's header
comment. Keeps line ends; refuses a text that is not as expected.

    python queue_docs.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, old, new):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    if new in s:
        print(rel, "done already")
        return
    assert s.count(old) == 1, (rel, old[:60])
    s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(rel, "edited")


edit("notes/framework/interfaces.md",
     """**Sending to pages.** The gateway never waits for a page. Each page has a queue of up to 64 messages and a task of
its own that writes them to the page's WebSocket (`PageSender` in `frontend/gateway.py`); a broadcast only puts the
message in the queues. A page whose queue is full misses the newest messages, and only that page: the next `state`
carries every setting again within a second and the next trace replaces a missed one, while missed spectrogram rows
leave a gap in that page's history. On the lock-in page a missed `lockin` snapshot is replaced within 0.1 s, and a
missed batch of kind-4 frames leaves a short gap in the strip chart: the page clears its buffer only when `x0` goes
back (a new lock-in stream), so a forward jump draws on. A page that takes more than 5 s to take one message is given up and its connection
closed (aborted if the close is not taken within a second), so a frozen tab or a stalled connection holds up neither
the gateway's loop nor the other pages. Check: `frontend/checks/gateway_send_check.py`. A frame of a view of which a
page shows only the newest (`scope`, `spectrum`, `persist`, `out_scope`, `out_spectrum`) takes the place of a frame of
the same view still waiting in that page's queue (`gateway/src/server.cpp`, `send_view_latest`), so that a slow
connection gets the newest trace or picture next instead of a backlog of old ones; spectrogram rows, lock-in frames and
text messages wait their turn.""",
     """**Sending to pages.** The gateway never waits for a page. Each page has a queue and a thread of its own that writes
it to the page's WebSocket; a broadcast only puts the message in the queues, and a slow or frozen page holds up neither
the gateway's loop nor the other pages. Section 8.11 gives the queue's rules: the messages of which a page needs only
the newest (the traces and pictures, the state, the readout, the lock-in snapshot) take the place of a waiting one; the
time series (the spectrogram's rows, the lock-in's kind-4 frames, the meters) wait in a lane of their own and are
dropped oldest first beyond a budget of bytes per page, with the gap marked; replies and results are never dropped; a
page is told what was dropped for it, can ask for its frames at most so often, and is closed when it falls behind for
5 s. A missed batch of kind-4 frames leaves a short gap in the lock-in page's strip chart: the page clears its buffer
only when `x0` goes back (a new lock-in stream), so a forward jump draws on. This replaces the queue of 64 messages of
earlier versions, which dropped the newest message of any kind when full.""")

edit("notes/framework/interfaces.md",
     """hidden reaches the page only when the tab shows again, $T$ seconds after its publication, and its fade is counted from
then: until the next picture comes or it has faded out it shows brighter than the engine's own picture of that moment,
by $e^{\\lambda T}$ in $F$. Counting that age needs the gateway's sending of its newest frame to a page to correct the
fade by the time since it read the picture, which the message does not carry. A page newly opened does not meet this:
it sends its own settings, which start the picture again under its `seq`.""",
     """hidden reaches the page only when the tab shows again, $T$ seconds after its publication: the gateway, sending it from
its cache, puts in that page's copy the fade multiplied by $e^{-\\lambda T}$ for the $T$ seconds it held the picture
(Section 8.11), so that the page's fade runs on from the engine's of that moment. A picture that waits in a page's
queue (held for the page's rate, or behind other messages on a slow link) is not aged, and shows brighter by
$e^{\\lambda T}$ in $F$ for its wait $T$ until the next picture comes. A page newly opened does not meet this: it sends
its own settings, which start the picture again under its `seq`.""")

edit("gateway/src/server.h",
     """// Each page has a queue of messages and a thread of its own that writes them, so that the gateway puts a message in
// the queue and never waits for a page that does not read (a frozen tab). A full queue drops the newest message for that
// page only, as the Python gateway's PageSender does. Pages are named by a number, never by a pointer, so that a page
// that closes leaves nothing dangling in the gateway's state.""",
     """// Each page has a queue of messages and a thread of its own that writes them, so that the gateway puts a message in
// the queue and never waits for a page that does not read (a frozen tab). The queue keeps only the newest of the
// messages a page needs no more of, drops time series oldest first beyond a budget of bytes, never drops replies and
// results, and closes a page that falls behind (interfaces.md, Section 8.11). Pages are named by a number, never by a
// pointer, so that a page that closes leaves nothing dangling in the gateway's state.""")
