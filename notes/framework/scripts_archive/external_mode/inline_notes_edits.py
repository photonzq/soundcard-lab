"""The inline edits of the notes' drafts during the build of the external mode (framework_plan.md, Section 176.11),
first run as heredocs in this order and kept here as they ran, before the drafts went into the plan and the manual.
Historical: each replacement matched exactly once in the draft as it stood then. Run from the repository's root.
"""
from pathlib import Path

D = Path("notes/framework/scripts_archive/external_mode")


def edit(name, pairs):
    p = D / name
    t = p.read_text(encoding="utf-8")
    for old, new in pairs:
        assert t.count(old) == 1, (name, old[:60])
        t = t.replace(old, new)
    p.write_text(t, encoding="utf-8")
    print("edited", name)


# 1. section176_11.md: Herlufsen gives the force's band (p. 50, Fig. 33), not pulse durations; no source was at hand
#    for a vendor's window settings; the equivalent count's check error as measured
edit("section176_11.md", [
    ("rule written down at the build. The rule follows the measured pulse rather than the Decay tail, since the tip and "
     "the\nstructure change a hammer's pulse from about 0.1 ms to over 5 ms (Herlufsen, p. 50, Fig. 33), while a Decay "
     "tail is set\nby the structure's ringing.",
     "rule written down at the build. The rule follows the measured pulse rather than the Decay tail: the pulse's "
     "length\nsets the force's band (Herlufsen, p. 50), and the tip and the hammer's mass move that band from beyond 6 "
     "kHz down to\nabout 1 kHz (Fig. 33, p. 51), a pulse several times longer, while a Decay tail is set by the "
     "structure's ringing."),
    ("taper, simple but wasteful for short pulses and short for the softest tips; a fraction of the Decay tail, as "
     "176.8\nfirst put it; or two fields, as analysers such as Brüel & Kjær's give a transient window's shift and "
     "length. The second",
     "taper, simple but wasteful for short pulses and short for the softest tips; a fraction of the Decay tail, as "
     "176.8\nfirst put it; or two fields of the page, the window's start and length, set by the user. The second"),
    ("gives to $10^{-9}$;", "gives (error $6 \\times 10^{-13}$);"),
])

# 2. manual_ch23_external.md: no Correlation chapter yet; Herlufsen's condition put as he puts it
edit("manual_ch23_external.md", [
    ("$k/f_s$ seconds is taken as exactly $k$ samples. The correlation page shows the delay as the lag of the\n"
     "cross-correlation's peak (the Correlation chapter).",
     "$k/f_s$ seconds is taken as exactly $k$ samples. The correlation page shows the delay as the lag of the\n"
     "cross-correlation's peak."),
    ("window's [@herlufsen1984, p. 53]: $\\tau_w$ long beside the mode's own decay time $1/\\sigma$. A fifth of the "
     "Decay tail",
     "window's [@herlufsen1984, p. 53]: $\\tau_w$ not short beside the mode's own decay time $1/\\sigma$. A fifth of "
     "the Decay\ntail"),
])

# 3. manual_ch09_external.md: a completed run says nothing on the message line; the longest tail; the trigger's sign
edit("manual_ch09_external.md", [
    ("less often for a table of thousands of bins. **Cancel** ends the run complete with its average, \"Averaging "
     "stopped.\".\n",
     "less often for a table of thousands of bins. **Cancel** ends the run and keeps its average as a complete\n"
     "measurement.\n"),
    ("too long to average hits.\" (a record of at most 262 144 samples, a tail of about 5.3 s at 48 kHz).",
     "too long to average hits.\" (a record of at most 262 144 samples, a tail of at most 5.36 s at 48 kHz)."),
    ("   above the force input's noise (a positive level for a pressing force), and a Decay tail long enough for the",
     "   above the force input's noise, positive or negative as the force reads, and a Decay tail long enough for the"),
])
# (The lines these edits left over 120 characters were then rewrapped with the editor.)
