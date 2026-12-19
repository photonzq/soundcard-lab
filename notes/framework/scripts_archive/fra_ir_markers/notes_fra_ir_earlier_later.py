"""interfaces.md, Section 13.3, after the FRA impulse plot's time axis was labelled at both ends, "← earlier" at the
left and "later →" at the right (frontend/web/fra.js, drawImpulse), and its tip was given a paragraph on how H1 to H5
are found and used: where t_1 comes from (the engine's peak_frame, the sample of the largest |h| over the impulse
kept) and that the harmonics' places are computed from it rather than searched for; the page's axis as now drawn; and
the page check's new item. Each old text must occur exactly once.

Run:  python notes_fra_ir_earlier_later.py <repository root>
"""
import sys
from pathlib import Path

NOTE = Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"

EDITS = [
    (r"another excitation or a partial one has none. With $t_1$ the impulse's peak frame, it cuts out each response "
     r"$k = 1$",
     r"another excitation or a partial one has none. With $t_1$ the impulse's peak frame (`peak_frame`, which the "
     r"engine takes at the sample of the largest $\lvert h \rvert$ over the whole impulse kept, the peak of the linear "
     r"response rather than its onset; the harmonics' places are computed from it, not searched for), it cuts out "
     r"each response $k = 1$"),
    (r"The plot's time axis is titled with its"
     "\n"
     r"direction, " + "\"Time (ms) \u2192\"" + r" (µs or s at other spans), so that the harmonics read as earlier "
     r"than the peak.",
     r"The plot's time axis says at its"
     "\n"
     r"ends which way time runs, " + "\"\u2190 earlier\" at the left and \"later \u2192\"" + r" at the right, with its "
     r"title " + "\"Time (ms)\"" + r" (µs or s at other spans) in the middle, or beside the right end as "
     + "\"Time (ms), later \u2192\"" + r" where the middle has no room, so that the harmonics read as earlier than the "
     r"peak. The plot's tip says how H1 is found and how H2 to H5 are placed and used, as above."),
    (r"`frontend/checks/fra_page_check.js`: the plot, the readout with the floor, the"
     "\n"
     r"marks and the CSV.",
     r"`frontend/checks/fra_page_check.js`: the plot, the readout with the floor, the"
     "\n"
     r"marks, the time axis's ends and the CSV."),
]


def main():
    raw = NOTE.read_bytes()
    crlf = b"\r\n" in raw
    t = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in EDITS:
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"{n} matches for {old[:60]!r}")
        t = t.replace(old, new)
    if crlf:
        t = t.replace("\n", "\r\n")
    NOTE.write_bytes(t.encode("utf-8"))
    print("edited", NOTE.name)


if __name__ == "__main__":
    main()
