"""Adds the section "The scope's persistence (colour grading)" to notes/framework/performance_review.md: the main page
profiled with persistence off, at 32 traces in the channel colour, and per sample with the colour map, on Windows
(local), on the Linux machine over the cable and over Wi-Fi (frontend/tools/perf_profile.py with --set main:persist=...),
and what would reduce its cost. Skips when the section is there. Run from the repository root:

    python notes/framework/scripts_archive/perf/persistence_note.py
"""
import textwrap

PATH = "notes/framework/performance_review.md"
HEAD = "## The scope's persistence (colour grading)"
P1 = ("The scope's persistence draws the traces of the last 8 to 128 triggers, or 0.5 to 10 s, as a picture whose "
      "brightness counts how often a pixel was crossed, in the channel's colour or in the spectrogram's colour map "
      "(interfaces.md, Section 24). The engine builds the picture, one byte per pixel and channel, the gateway sends it "
      "up to 10 times a second as a binary message of kind 7, and the page colours it pixel by pixel into one new canvas "
      "per channel. It was measured on the main page with frontend/tools/perf_profile.py and its option --set "
      "(main:persist=records:32, and with main:persist-count=sample and main:persist-colour=map for the heaviest "
      "setting), with the fixed gateway, the window of 1600 x 1000 pixels and the input's noise (two channels):")
ROWS = [
    "| | Windows, local: off | on | Linux, cable: off | on | Linux, Wi-Fi: off | on |",
    "|---|---|---|---|---|---|---|",
    "| Data received (kB/s) | 891 | 5775 | 908 | 5818 | 900 | 5919 |",
    "| Persistence pictures: per second, size | - | 9.5, 512 kB | - | 9.6, 512 kB | - | 9.8, 512 kB |",
    "| Drawn frames per second, of 60 | 59.9 | 59.3 | 59.2 | 50.3 | 58.9 | 49.0 |",
    "| Spectrogram messages: interval standard deviation, largest (ms) | 0.8, 38 | 5.2, 73 | 3.9, 67 | 12.5, 65 | 6.6, 98 | 19.5, 173 |",
    "| Renderer main thread busy (%) | 13.5 | 21.4 | 13.0 | 24.1 | 12.9 | 23.4 |",
    "| Browser CPU (% of one core) | 64 | 78 | 59 | 86 | 59 | 83 |",
    "| Engine CPU (%) | 1.2 | 2.8 | 3.3 | 5.1 | 3.0 | 5.1 |",
    "| Gateway CPU (%) | 1.4 | 2.4 | 1.3 | 1.8 | 1.4 | 2.3 |",
]
P2 = ("The \"on\" columns are 32 traces in the channel colour; counting per sample with the colour map cost the same "
      "within the spread of the runs (5769, 5885 and 5919 kB/s; 59.8, 50.3 and 49.4 drawn frames a second). The picture "
      "is the scope plot's size in pixels, 1168 x 219 here, times two channels: 511,648 bytes, about 9.7 a second, so "
      "persistence adds about 5 MB/s (40 Mbit/s) to the main page's 0.9 MB/s. On the same computer the page keeps every "
      "frame; over the network it draws about 50 frames a second instead of 59, its main thread is busy a quarter of the "
      "time instead of an eighth, and the other messages arrive less evenly (over Wi-Fi the spectrogram's intervals "
      "spread three times as much, the largest 173 ms). The engine pays about 2 % of a core more, the gateway under 1 %.")
P3 = ("What would reduce it: the picture is mostly zeros (in the persistence check about a fifth of its bytes are lit), "
      "so a run-length coding of the zeros, or the browser's own compression of the WebSocket (permessage-deflate, not "
      "built into the gateway's CivetWeb), would shrink it several times; sending a picture only when it changed, or at "
      "most 5 times a second, halves it at once; the page could keep one canvas and one ImageData per channel instead of "
      "making new ones for every picture (two images of 1 MB each per picture here, and their canvases) and colour through a "
      "look-up table of 256 entries. None of these is built.")


def main():
    t = open(PATH, encoding="utf-8", newline="").read()
    if HEAD in t:
        print("already there")
        return
    eol = "\r\n" if "\r\n" in t else "\n"
    para = lambda s: eol.join(textwrap.wrap(s, 120, break_on_hyphens=False, break_long_words=False))
    sec = [HEAD, "", para(P1), "", *ROWS, "", para(P2), "", para(P3), ""]
    t = t.replace("## Repeating the measurements", eol.join(sec) + eol + "## Repeating the measurements", 1)
    open(PATH, "w", encoding="utf-8", newline="").write(t)
    print("written")


if __name__ == "__main__":
    main()
