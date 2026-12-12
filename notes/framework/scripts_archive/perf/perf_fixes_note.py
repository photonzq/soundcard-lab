"""Adds the section "After the first five fixes" to notes/framework/performance_review.md, with the numbers measured
again by frontend/tools/perf_profile.py on Windows (local) and on Linux over the cable after perf_fixes_gateway.py and
perf_fixes_pages.py, and marks the first five items of "What to do first" as done. Skips when the section is there.
Run from the repository root:

    python notes/framework/scripts_archive/perf/perf_fixes_note.py
"""
import textwrap

PATH = "notes/framework/performance_review.md"
ROWS = [
    "| | Windows, local: before | after | Linux, cable: before | after |",
    "|---|---|---|---|---|",
    "| Main page: drawn frames per second, of 60 | 43.5 | 59.9 | 58.0 | 58.0 |",
    "| Spectrogram messages: interval mean, standard deviation (ms) | 46.3, 2.7 | 33.3, 1.3 | 33.4, 4.2 | 33.3, 3.0 (30 s) |",
    "| Scope traces: interval mean (ms) | 46.5 | 33.6 | 45.4 | 38.3 (30 s) |",
    "| Lock-in page: stream messages per second, drawn frames per second | 8.1, 8.5 | 29.9, 29.9 | 29.4, 23.5 | 29.6, 29.7 (30 s) |",
    "| State messages per second, per page | 5.9 | 1.8 | 5.9 | 1.8 |",
    "| A page without traces (FRA): data received (kB/s) | 120 | 26 | 143 | 31 |",
    "| Files page: data received (kB/s) | 160 | 55 | 219 | 62 |",
    "| HTTP round trip: median, 95th percentile, largest (ms) | 4.6, 21.3, 46.1 | 2.7, 3.7, 4.0 | 4.4, 6.4, 7.3 | 4.8, 6.2, 16.5 |",
    "| Main page: browser CPU (% of one core) | 114 | 124 | 100 | 102 |",
    "| All pages at once: browser CPU (% of one core) | 149 | 147 | 182 | 83 |",
    "| Gateway with no page, after its backlog filled (% of one core) | 10.9 | 1.1 | 6.7 | not measured |",
]
PARAS = [
    ("The five fixes of the list above were made together: the gateway's loop paced by a deadline, with a "
     "high-resolution waitable timer on Windows; the state sent again by the folder scan only when the recordings "
     "changed, the calibration list kept in a cache, and the header listening on its page's connection instead of "
     "opening its own; the readout as a view that only the main page and the Meters page ask for; the spectrogram's "
     "waiting rows trimmed 500 at a time; the output preview's frequency hint and CivetWeb's `tcp_nodelay` "
     "(interfaces.md, Section 8). Measured again the same way, with the same browser flags:"),
    ("On Windows the gateway now makes its 30 passes: the main page draws every frame, the scope and the spectrogram "
     "arrive every 33 ms with half the spread, and the Lock-in page receives and draws its stream 30 times a second "
     "instead of 8. The main page's browser CPU rose with the frames it draws. On both systems a page that shows no "
     "traces receives a fifth of what it did, and the readout goes to the two pages that show it. The state still "
     "comes about 1.8 times a second instead of once: something else marks it changed about once a second, which is "
     "the next thing to find. The preview's output readout now takes its frequency from the crossings with the "
     "spectrum's peak as the hint; it agreed with the reference's FFT within 2e-5 relative in the reference's cases."),
    ("In the first Linux run after the fixes the main page and the Lock-in page each had one gap of about half a "
     "second. The gateway's log shows the cause: twice the engine's heartbeat lapsed, the gateway let the engine go "
     "and connected again, sending its settings anew. The run before the fixes had the same lapses (18 log lines), the "
     "Wi-Fi run and a later run of 30 s none; a second run of the two pages showed no gap (largest intervals 67 and "
     "68 ms). This belongs to the engine on Linux and is not changed by these fixes; why its heartbeat lapses is open."),
]


def main():
    t = open(PATH, encoding="utf-8", newline="").read()
    if "## After the first five fixes" in t:
        print("already there")
        return
    eol = "\r\n" if "\r\n" in t else "\n"
    para = lambda s: eol.join(textwrap.wrap(s, 120, break_on_hyphens=False, break_long_words=False))
    sec = ["## After the first five fixes", "", para(PARAS[0]), "", *ROWS, "", para(PARAS[1]), "", para(PARAS[2]), ""]
    t = t.replace("## Repeating the measurements", eol.join(sec) + eol + "## Repeating the measurements", 1)
    t = t.replace("Ranked by benefit for effort; each is small:",
                  "Ranked by benefit for effort; each is small. The first five are done (below, After the first five "
                  "fixes):", 1)
    open(PATH, "w", encoding="utf-8", newline="").write(t)
    print("written")


if __name__ == "__main__":
    main()
