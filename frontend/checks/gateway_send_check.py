"""Checks of the gateway's sending to pages (PageSender in frontend/gateway.py), without the engine, a browser or a
network: a page that stops reading must hold up neither the gateway's loop nor the other pages, misses only its own
messages, and is given up after the send timeout. The pages are stand-ins for aiohttp's WebSocketResponse. Each check
prints its value, the reference, the error and the tolerance.

    python frontend/checks/gateway_send_check.py"""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gateway  # noqa: E402

FAILED = []


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


class ReadingPage:
    """Takes every message at once."""

    def __init__(self):
        self.got = []
        self.closed = False

    async def send_str(self, m):
        self.got.append(m)

    async def send_bytes(self, m):
        self.got.append(m)

    async def close(self):
        self.closed = True


class StalledPage(ReadingPage):
    """Takes nothing: every send and the close wait for ever, as on a connection whose window stays full."""

    def __init__(self):
        super().__init__()
        self.never = asyncio.Event()

    async def send_str(self, m):
        await self.never.wait()

    async def send_bytes(self, m):
        await self.never.wait()

    async def close(self):
        await self.never.wait()


class Transport:
    def __init__(self):
        self.aborted = False

    def abort(self):
        self.aborted = True


async def run():
    print("sending to pages")
    gateway.SEND_TIMEOUT_S = 0.5  # shorter than in use, so that the check is quick
    gw = gateway.Gateway(30.0)
    good, stalled = ReadingPage(), StalledPage()
    t_good, t_stalled = Transport(), Transport()
    gw._add_socket(good, t_good)
    gw._add_socket(stalled, t_stalled)
    n = 100
    t0 = time.monotonic()
    longest = 0.0
    for i in range(n):
        t1 = time.monotonic()
        await gw._broadcast(f"message {i}" if i % 2 else bytes([i]))
        longest = max(longest, time.monotonic() - t1)
        await asyncio.sleep(0)  # the gateway's loop yields between its sends
    elapsed = time.monotonic() - t0
    await asyncio.sleep(0.05)
    check("the longest broadcast with a stalled page among the targets (s)", longest, 0.0, 0.01)
    check("all broadcasts together (s)", elapsed, 0.0, 0.1)
    check("the reading page got every message", len(good.got), n, 0)
    check("in order (1 = yes)", float(good.got == [f"message {i}" if i % 2 else bytes([i]) for i in range(n)]), 1.0, 0)
    s = gw.senders[stalled]
    # The stalled page's task holds one message in its send; the queue holds SEND_QUEUE; the rest are dropped.
    check("the stalled page's dropped messages", s.dropped, n - 1 - gateway.SEND_QUEUE, 0)
    await asyncio.sleep(gateway.SEND_TIMEOUT_S + 1.0 + 0.3)  # the send timeout, then the second the close may take
    check("after the send timeout the stalled page is given up (1 = gone from the pages)",
          float(stalled not in gw.sockets and stalled not in gw.senders and stalled not in gw.views), 1.0, 0)
    check("its close was not taken, so its connection was aborted (1 = yes)", float(t_stalled.aborted), 1.0, 0)
    check("the reading page is still served (1 = yes)", float(good in gw.sockets and not t_good.aborted), 1.0, 0)
    await gw._broadcast("after")
    await asyncio.sleep(0.05)
    check("a broadcast after that reaches the reading page (1 = yes)", float(good.got[-1] == "after"), 1.0, 0)
    sender = gw._drop_socket(good)  # what the WebSocket handler does when a page leaves
    sender.stop()
    await asyncio.sleep(0.05)
    check("a page that left: its sender's task ended (1 = yes)", float(sender.task.done()), 1.0, 0)
    check("a page that left: forgotten (1 = yes)", float(good not in gw.sockets and good not in gw.senders), 1.0, 0)


def main():
    asyncio.run(run())
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
