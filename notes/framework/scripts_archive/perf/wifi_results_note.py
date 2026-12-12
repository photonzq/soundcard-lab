"""Adds the Wi-Fi measurements with the Linux machine's Wi-Fi power saving off to notes/framework/performance_review.md
(section "Wi-Fi", after its sentence that ends "and they did."): the idle pings, and the profile over Wi-Fi with the fixed gateway. Skips when present.
Run from the repository root:

    python notes/framework/scripts_archive/perf/wifi_results_note.py
"""
import textwrap

PATH = "notes/framework/performance_review.md"
ANCHOR = "closer to the cable's, and they did."
TEXT = ("With power saving switched off on the Linux machine (NetworkManager, `wifi.powersave = 2`; the installation "
        "notes say how), the idle ping over Wi-Fi averaged 7 ms with a largest of 71 ms (60 pings, none lost), against "
        "69 ms and 303 ms before; the cable gave 2 ms and 8 ms. Profiled again over Wi-Fi with the fixed gateway, the "
        "main page drew 58.7 frames a second (55.6 before), the spectrogram messages' intervals had a standard deviation "
        "of 6.1 ms (8.5 ms) and a largest of 76 ms (83 ms), and the Lock-in stream came 29.5 times a second with a "
        "largest interval of 73 ms. The HTTP round trip, timed before any page was open, was 10.8 ms (median), 114 ms "
        "(95th percentile) and 140 ms (largest), against 11.6, 19.9 and 43.2 ms before: with nothing streaming, the "
        "link's own delays remain, from the laptop's adapter or the shared air, which a run of 50 requests cannot tell "
        "apart. Over Wi-Fi, a click on a page then waits about 10 ms in most cases and up to a few tens of milliseconds, "
        "a tenth of a second at worst.")


def main():
    t = open(PATH, encoding="utf-8", newline="").read()
    if "(NetworkManager, `wifi.powersave = 2`;" in t:
        print("already there")
        return
    eol = "\r\n" if "\r\n" in t else "\n"
    start = t.index(ANCHOR) + len(ANCHOR)
    block = eol + eol + eol.join(textwrap.wrap(TEXT, 120, break_on_hyphens=False, break_long_words=False))
    t = t[:start] + block + t[start:]
    open(PATH, "w", encoding="utf-8", newline="").write(t)
    print("written")


if __name__ == "__main__":
    main()
