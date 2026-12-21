"""framework_plan.md Section 20 and parity_data.py brought up to the program as committed with the zoom spectrum
(Section 99), the generator's modulation (Sections 100, 105 and 119), the stepped sine's automatic resolution (Section
108), the curve fit of poles and zeros with its scripts for MATLAB and Python (Sections 111, 116 and 121), the averaged
reading's standard error (Section 95.11) and the lock-in's statistics in blocks (Section 103): the stepped sine with
automatic resolution counted as built in part (B), Table 29's rows on the zoom FFT, modulation, the stepped sine's
automatic resolution, export, recording and uncertainty, Figure 17's caption, and the counts and lists of "Where the
program stands" and "The next items". Figure 17 itself is drawn again by fig_parity_distortion.parity_matrix().

A replaced text is matched with any run of spaces and line breaks between its words, and each paragraph changed is
wrapped again at 120 columns. Each anchor must occur once; each file keeps its line endings.

Usage: python parity_refresh_zoom_mod_fit.py <repository root>"""
import re
import sys
import textwrap
from pathlib import Path

ROOT = Path(sys.argv[1])


def load(rel):
    raw = (ROOT / rel).read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def save(rel, s, crlf):
    (ROOT / rel).write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel} written ({'CRLF' if crlf else 'LF'})")


def ws(text):
    """A pattern for `text` with any whitespace between its words."""
    return r"\s+".join(re.escape(w) for w in text.split())


def once(s, old, new, flexible=False):
    if flexible:
        found = list(re.finditer(ws(old), s))
        if len(found) != 1:
            raise SystemExit(f"anchor found {len(found)} times: {old[:80]!r}")
        m = found[0]
        return s[:m.start()] + new + s[m.end():]
    if s.count(old) != 1:
        raise SystemExit(f"anchor found {s.count(old)} times: {old[:80]!r}")
    return s.replace(old, new)


def rewrap(s, start):
    """Wraps the paragraph that begins with `start` (no list, no table) at 120 columns."""
    i = s.index(start)
    j = s.find("\n\n", i)
    para = " ".join(s[i:j].split())
    return s[:i] + "\n".join(textwrap.wrap(para, 120, break_long_words=False, break_on_hyphens=False)) + s[j:]


# ---- parity_data.py ----------------------------------------------------------------------------------------------
REL = "notes/framework/scripts_archive/parity_data.py"
s, crlf = load(REL)
s = once(s, '("Stepped sine, automatic resolution",   "N P N P  N N P N N  N N P  N N N P  Y", "T"),',
         '("Stepped sine, automatic resolution",   "N P N P  N N P N N  N N P  N N N P  Y", "B"),')
s = once(s, "the Meters page's speed in RPM (Section 93.10) and the speech transmission index on the FRA page "
            "(Section 106). A feature built in part counts as built, with what is left named in Table 29 of the plan, "
            "as for minimum phase, the logs' alarms, the fit of a model to a measured response, an equaliser designed "
            "for a device under test, order tracking and automated test runs.",
         "the Meters page's speed in RPM (Section 93.10), the\n"
         "speech transmission index on the FRA page (Section 106), the zoom spectrum (Section 99), the generator's\n"
         "amplitude, phase and frequency modulation (Sections 100, 105 and 119), the stepped sine's automatic resolution\n"
         "(Section 108) and the curve fit of poles and zeros on the FRA page with its scripts for MATLAB and Python\n"
         "(Sections 111 and 116). A feature built in part counts as built, with what is left named in Table 29 of the\n"
         "plan, as for minimum phase, the logs' alarms, the stepped sine's automatic level, an equaliser designed for a\n"
         "device under test, order tracking and automated test runs.", flexible=True)
save(REL, s, crlf)

# ---- framework_plan.md, Section 20 -------------------------------------------------------------------------------
REL = "notes/framework/framework_plan.md"
s, crlf = load(REL)
sec = s.index("## 20. Feature parity with the established programs")
end = s.index("\n## 21.", sec)
head, body, tail = s[:sec], s[sec:end], s[end:]

# Table 29's rows: whole cells, each on one line
body = once(body, "| Built, at chosen frequencies | The lock-in's demodulators (Section 22) and the meters' harmonic readings "
                  "(Section 26); a zoom FFT to add |",
            "| Built: a zoom spectrum of a narrow band around a chosen frequency, in up to 12 800 lines, in a window of "
            "its own (Section 99), and analysis at chosen frequencies | The zoom spectrum, `engine/src/zoom.cpp` on a "
            "demodulator of the lock-in's bank (Section 99; interface note, Section 40); the lock-in's demodulators "
            "(Section 22) and the meters' harmonic readings (Section 26) |")
body = once(body, "| Built, bursts | The generator page's bursts (interface note, `source` with `burst`); AM and FM to "
                  "build (Section 100) |",
            "| Built: bursts, and AM (also with the carrier suppressed), PM and FM | The generator page's bursts "
            "(interface note, `source` with `burst`); each row but the FRA's stimulus modulated (AM on every kind but DC, "
            "PM and FM on a row with a carrier) by its own oscillator, "
            "by another row, which can play on no output (Section 119), or by an input, `engine/src/gen_mod.cpp` "
            "(Sections 100 and 105; interface note, Section 42) |")
body = once(body, "| Resolution built; level to build |",
            "| Built in part: the resolution, refined where the response changes fast as the HP 3563A's auto "
            "resolution did (Section 108); the level to build |")
body = once(body, "CSV of the lock-in's history and of the Meters trend (Sections 54 and 55); the import of results "
                  "(FRD, ZMA) to add |",
            "CSV of the lock-in's history and of the Meters trend (Sections 54 and 55), and a curve fit with its "
            "measurement as scripts for MATLAB and Python, with examples in the release package (Sections 116 and 121); "
            "the import of results (FRD, ZMA) to add |")
body = once(body, "recording.md, Section 7); the analysis of a recording to add |",
            "recording.md, Section 7); the STI's speech and noise levels analysed from a recording (Section 106); the "
            "analysis of a recording through the other measurements to add |")
body = once(body, "| To build | The lock-in's mean and standard deviation over a window (Section 22), the FRA's "
                  "signal-to-noise ratio at each point (Section 45) and the statistics of the histogram (Section 42); ",
            "| To build | The lock-in's mean and standard deviation over a window (Section 22), kept in blocks (Section "
            "103), the FRA's signal-to-noise ratio at each point (Section 45), the statistics of the histogram (Section "
            "42) and the standard error of the Calibration page's averaged reading (Section 95.11); ")

# Figure 17's caption
body = once(body, "the Meters page's speed in RPM (Section 93.10) and the speech transmission index on the FRA page "
                  "(Section 106): built and offered to the user",
            "the Meters page's speed in RPM (Section 93.10), the speech transmission index on the FRA page (Section "
            "106), the zoom spectrum (Section 99), the generator's modulation (Sections 100, 105 and 119), the stepped "
            "sine's automatic resolution (Section 108) and the curve fit of poles and zeros with its scripts for MATLAB "
            "and Python (Sections 111 and 116): built and offered to the user", flexible=True)
body = rewrap(body, "*Figure 17. The 67 features")

# Where the program stands
body = once(body, "Of the 67 features, 61 are built and offered to the user.",
            "Of the 67 features, 62 are built and offered to the user.", flexible=True)
body = once(body, "with logarithmic or linear axes and ranges set by the user (Section 80.7).",
            "with logarithmic or linear axes and ranges set by the user (Section 80.7); a zoom spectrum resolves a "
            "narrow band around a chosen frequency in up to 12 800 lines, in a window of its own (Section 99).",
            flexible=True)
body = once(body, "each source with a filter of its own that offers parametric and graphic equalisers (Section 31).",
            "each source with a filter of its own that offers parametric and graphic equalisers (Section 31); every "
            "row but the FRA's stimulus can be modulated in amplitude, unless it plays DC, and, where it has a carrier, in "
            "phase and frequency, by its own oscillator, another row (which can play on no output, Section 119) or an input "
            "(Section 105).", flexible=True)
body = once(body, "The frequency-response page measures stepped-sine responses with distortion against frequency,",
            "The frequency-response page measures stepped-sine responses, refined automatically where the response "
            "changes fast (Section 108), with distortion against frequency,", flexible=True)
body = once(body, "and sweeps the test tone's level for distortion against level (Section 28).",
            "and sweeps the test tone's level for distortion against level (Section 28). It fits a model of poles and "
            "zeros to a measured response, kept in tables and synthesized as on the 35670A, and saves the fit with "
            "its measurement as scripts for MATLAB and Python (Sections 111 and 116).", flexible=True)
body = once(body, "The remaining 6 are still to build.", "The remaining 5 are still to build.", flexible=True)
body = rewrap(body, "**Where the program stands.**")

# The next items
body = once(body, "the features still to build lead with the decay views of a response (6.5 of 16), and the stepped "
                  "sine with automatic resolution and clock-drift correction (2.5 each); speech intelligibility (3.5) "
                  "is built (Section 106).",
            "the features still to build lead with the decay views of a response (6.5 of 16), then clock-drift "
            "correction (2.5), which the user set aside (Section 44.6); the stepped sine with automatic resolution "
            "(2.5) is built (Section 108), and so is speech intelligibility (3.5, Section 106).", flexible=True)
body = once(body, "The remaining parts of rows counted as built are a zoom FFT, AM and FM in the generator (Section "
                  "100), dither on the output,",
            "The remaining parts of rows counted as built are the stepped sine's automatic level, dither on the output,",
            flexible=True)
body = once(body, "alarms on the logs, the fit of a model to a measured response, an equaliser designed",
            "alarms on the logs, an equaliser designed", flexible=True)
body = rewrap(body, "**The next items.**")
s = head + body + tail

# Section 25's comparison with HP's analysers
sec = s.index("## 25. HP's dynamic signal analysers compared")
end = s.index("\n## 26.", sec)
head, body, tail = s[:sec], s[sec:end], s[end:]
body = once(body, "Of the 61 that the program offers, they offer 45 at least in part.",
            "Of the 62 that the program offers, they offer 46 at least in part.", flexible=True)
body = once(body, "In turn, the analysers fully offer one feature that the program does not offer yet, the stepped "
                  "sine with automatic resolution and level, and two that it offers only in part: order tracking",
            "In turn, the program now offers every feature that the analysers fully offer, three of them only in "
            "part: the stepped sine with automatic resolution and level, of which it has the resolution (Section 108), "
            "order tracking", flexible=True)
body = once(body, "it has three only in part: math on traces and limit lines with pass/fail, on the frequency-response "
                  "page alone (Section 51.7), and pole-zero synthesis without the fit of a model to a measured response "
                  "(Sections 32.6 and 64). The zoom FFT is also still to add, the program analysing chosen frequencies "
                  "with the lock-in's demodulators and the harmonic meters instead (Section 20).",
            "it has two only in part, math on traces and limit lines with pass/fail, on the frequency-response page "
            "alone (Section 51.7). Pole-zero synthesis now comes with the fit of a model to a measured response, kept "
            "in tables as on the 35670A (Section 111), and the zoom FFT with the zoom spectrum (Section 99).",
            flexible=True)
body = rewrap(body, "**The analysers lead in network analysis, the program in audio tests.**")

save(REL, head + body + tail, crlf)
