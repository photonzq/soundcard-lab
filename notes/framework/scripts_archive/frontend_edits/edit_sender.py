"""gateway.py: a send queue and a writer task per page (PageSender), so that a page that stops reading holds up neither
the gateway's loop nor the other pages."""
import pathlib

P = pathlib.Path(r"frontend\gateway.py")
s = P.read_text(encoding="utf-8")


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:80]
    s = s.replace(old, new)


rep('''RMS_KINDS = ("white", "pink", "periodic")  # their level is an rms value; the others' a peak value
''', '''RMS_KINDS = ("white", "pink", "periodic")  # their level is an rms value; the others' a peak value
SEND_QUEUE = 64  # messages waiting for one page, about two seconds of its traces; beyond that it misses messages
SEND_TIMEOUT_S = 5.0  # a page that takes longer than this to take one message is closed


class PageSender:
    """The messages waiting for one page and the task that writes them to its WebSocket.

    A send waits while the page's connection does not take data (the TCP window is full), so a page that stops
    reading, such as a frozen tab, would hold up whoever sends to it. Here the gateway only puts messages in the
    page's queue and never waits; this page's own task waits. A full queue drops the newest message for this page
    only (the next state message, at most a second later, carries every setting again; the next trace replaces the
    missed one; spectrogram rows that are dropped leave a gap in that page's history). A page that takes longer than
    SEND_TIMEOUT_S to take one message is dropped from the gateway and its connection is closed, or aborted if the
    close is not taken within a second."""

    def __init__(self, ws, on_close, transport=None):
        self.ws = ws
        self.queue = asyncio.Queue(maxsize=SEND_QUEUE)
        self.dropped = 0
        self.on_close = on_close  # called with the socket when it is given up
        self.transport = transport
        self.task = asyncio.ensure_future(self._write())

    def put(self, data):
        try:
            self.queue.put_nowait(data)
        except asyncio.QueueFull:
            self.dropped += 1

    async def _write(self):
        ws = self.ws
        try:
            while True:
                data = await self.queue.get()
                send = ws.send_bytes(data) if isinstance(data, bytes) else ws.send_str(data)
                await asyncio.wait_for(send, SEND_TIMEOUT_S)
        except (TimeoutError, ConnectionError, RuntimeError):
            self.on_close(ws)
            try:
                await asyncio.wait_for(ws.close(), 1.0)
            except (TimeoutError, ConnectionError, RuntimeError):
                if self.transport is not None:
                    self.transport.abort()

    def stop(self):
        self.task.cancel()
''')
rep('''        self.views = {}  # socket -> the views it shows
''', '''        self.views = {}  # socket -> the views it shows
        self.senders = {}  # socket -> its PageSender
''')
rep('''    async def _broadcast(self, data, view=None, sockets=None):
        dead = []
        targets = sockets if sockets is not None else (list(self.sockets) if view is None else self._wanted(view))
        for ws in targets:
            try:
                if isinstance(data, bytes):
                    await ws.send_bytes(data)
                else:
                    await ws.send_str(data)
            except (ConnectionError, RuntimeError):
                dead.append(ws)
        for ws in dead:
            self.sockets.discard(ws)
''', '''    async def _broadcast(self, data, view=None, sockets=None):
        """Put a message in the queue of every page (of those that show `view`, or of the given sockets); each page's
        PageSender writes it, so that this never waits for a page."""
        targets = sockets if sockets is not None else (list(self.sockets) if view is None else self._wanted(view))
        for ws in targets:
            sender = self.senders.get(ws)
            if sender is not None:
                sender.put(data)

    def _add_socket(self, ws, transport=None):
        self.sockets.add(ws)
        self.views[ws] = set(DEFAULT_VIEWS)  # the lock-in and generator pages ask for their views
        self.senders[ws] = PageSender(ws, self._drop_socket, transport)

    def _drop_socket(self, ws):
        """Forget a page; returns its PageSender (None if it was dropped already)."""
        self.sockets.discard(ws)
        self.views.pop(ws, None)
        return self.senders.pop(ws, None)
''')
rep('''        await ws.prepare(request)
        gw.sockets.add(ws)
        gw.views[ws] = set(DEFAULT_VIEWS)  # the lock-in and generator pages ask for their views
        gw.state_dirty = True''', '''        await ws.prepare(request)
        gw._add_socket(ws, request.transport)
        gw.state_dirty = True''')
rep('''        finally:
            gw.sockets.discard(ws)
            gw.views.pop(ws, None)
        return ws''', '''        finally:
            sender = gw._drop_socket(ws)
            if sender is not None:
                sender.stop()
        return ws''')
P.write_text(s, encoding="utf-8")
print("gateway.py: PageSender in place")
