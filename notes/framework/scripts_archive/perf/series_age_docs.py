"""interfaces.md Section 8.11 with the time series' age limit (--series-age, 2 s by default, the user's choice): the
budget's paragraph no longer ends in the drain time, a paragraph of its own for the age limit, and the report's
`dropped` counting both causes. Run once from the repository's root:

    python notes/framework/scripts_archive/perf/series_age_docs.py"""
from pathlib import Path

p = Path.cwd() / "notes/framework/interfaces.md"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")


def rep(a, b):
    global s
    if s.count(a) != 1:
        raise SystemExit(f"{s.count(a)} matches for: {a[:100]}")
    s = s.replace(a, b)


rep("""board's memory (eight pages, 16 MiB). On a slow link the time series reach the page as late as the budget takes to
drain: 2 MiB at half of 3 Mbit/s (the lanes' turns) is 11 s, and the rows beyond that are dropped. Measured with a
page that reads at a fixed rate (performance_review.md, The server end and slow links): the spectrogram's rows 14 to
15 s late at 2 Mbit/s, and 48 s late and still rising after a minute at 0.5 Mbit/s. The memory a page
holds is therefore its newest-only frames, the budget, and must-deliver messages beyond the budget for at most 5 s
(stalls, below); a backlog past 8 budgets (16 MiB) with more than one message waiting gives the page up at once.
""", """board's memory (eight pages, 16 MiB). The memory a page holds is therefore its newest-only frames, the budget, and
must-deliver messages beyond the budget for at most 5 s (stalls, below); a backlog past 8 budgets (16 MiB) with more
than one message waiting gives the page up at once.

**The age limit.** The budget alone lets time series reach a slow page as late as the budget takes to drain: 2 MiB at
half of the link's rate (the lanes' turns), 11 s at 3 Mbit/s. Measured with a page that reads at a fixed rate
(performance_review.md, The server end and slow links), the spectrogram's rows came 14 to 15 s late at 2 Mbit/s, and
48 s late and still falling behind after a minute at 0.5 Mbit/s. A time-series message therefore also goes once it has
waited longer than the age limit, 2 s by default (the user's choice), set with the gateway's option `--series-age`
(seconds, 0 for no limit, at most 3600). Its age counts from when it entered the page's queue; spectrogram rows joined
at the page's rate are as old as their oldest row. The gateway drops what is too old when the page's writer takes its
next message, and when the queue's service runs; such drops are reported and marked as those beyond the budget (the
report, below; the break flag of the next rows). A page on a slow link then sees gaps instead of a growing delay, while
on a LAN a pause of the link shorter than the limit loses nothing. Newest-only and must-deliver messages are never
dropped for their age.
""")

rep("""| `dropped` | the time-series messages dropped for this connection since the previous report (since the connection opened, for the first); a spectrogram message may hold several rows |""",
    """| `dropped` | the time-series messages dropped for this connection since the previous report (since the connection opened, for the first), beyond the budget or for their age; a spectrogram message may hold several rows |""")

p.write_bytes(s.replace("\n", nl).encode("utf-8"))
print("edited", p)
