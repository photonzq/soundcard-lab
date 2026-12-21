r"""The user's decision on the Speaker case's time range (framework_plan.md, Section 122.8): 9 ms kept, with the 10 ms
window, rather than an 11 ms window with the 10 ms range. Written into plan Section 122.7 (a pointer after the case as
first chosen), Section 122.8 (the decision, the case's settings and what a longer range does; the item taken off the
list left for the user), interfaces.md Section 13.10 (the case's line), and frontend/web/fra_decay.js (the cases'
comment and the pop-up's information note, which also no longer says REW draws the same slices as fact). Runs after
notes_decay_built.py; each file keeps its line endings.

Usage: python edit_decay_speaker.py <repository root>"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from md_wrap import wrap_md  # noqa: E402

root = Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


edit("notes/framework/framework_plan.md", [
    ("""**Speaker**, the cumulative spectral decay with a rise time of 1 ms, a window of 10 ms and 10 ms in 51 slices. The
pop-up saves its slices with **Save CSV**.""", wrap_md(
        "**Speaker**, the cumulative spectral decay with a rise time of 1 ms, a window of 10 ms and 10 ms in 51 slices; "
        "its time range became 9 ms, shorter than the window as the cumulative spectral decay needs, which the user "
        "kept (Section 122.8). The pop-up saves its slices with **Save CSV**.")),
    ("""**The Speaker case's time range is 9 ms.** In the CSD the right end stays at $t_0 + T_w$, so the slice at a delay $\\tau$
after the peak is $T_r + T_w - \\tau$ wide, and at $\\tau = T_w$ only its rising left side would be left; REW's help says
that in CSD mode the window should be longer than the time range [M6, graph_waterfall.html]. The gateway refuses a time
range that is not shorter than the window. The user chose the Speaker case with a window of 10 ms and a range of 10 ms;
the case starts with a range of 9 ms instead, 51 slices 0.18 ms apart, the last from 8 ms to 10 ms after the peak, 2 ms
wide, a resolution of $1/(0.002\\ \\mathrm{s}) = 500$ Hz. A window of 11 ms with the range of 10 ms is the other way,
keeping the user's range.""", wrap_md(
        "**The Speaker case's time range is 9 ms, as the user decided.** In the CSD the right end stays at "
        "$t_0 + T_w$, so the slice at a delay $\\tau$ after the peak is $T_r + T_w - \\tau$ wide, and at $\\tau = T_w$ "
        "only its rising left side would be left; REW's help says that in CSD mode the window should be longer than "
        "the time range [M6, graph_waterfall.html]. The gateway therefore refuses a time range that is not shorter "
        "than the window. The user had chosen the Speaker case with a window of 10 ms and a range of 10 ms, which "
        "breaks that rule. Of the two ways out, a range of 9 ms with the window of 10 ms, or a window of 11 ms with "
        "the range of 10 ms, the user kept the range of 9 ms. The Speaker case is so: rise time 1 ms, window 10 ms, "
        "time range 9 ms in 51 slices 0.18 ms apart, 1/48 octave smoothing at 96 points per octave, its burst decay "
        "as the Room case's. Its first slice is $1 + 10 = 11$ ms wide, a resolution of "
        "$1/(0.011\\ \\mathrm{s}) = 90.9$ Hz, and its last runs from 8 ms to 10 ms after the peak, 2 ms wide, "
        "$1/(0.002\\ \\mathrm{s}) = 500$ Hz. A time range of 10 ms or more typed with the window of 10 ms is refused, "
        "and the pop-up's message line gives the gateway's words, \"In the cumulative spectral decay the window's "
        "right end stays: make the time range shorter than the window.\"; the pop-up's information note says the "
        "same rule.")),
    ("""Left for the user:

1. **The Speaker case's time range:** 9 ms as built, or a window of 11 ms with the range of 10 ms.
2. **The Level range's starting value,** 60 dB.
3. **The thinning of the drawing** at 2 px a step, or fewer slices in the burst case than 201.
4. **A measurement in a room and the same impulse in REW,** compared slice by slice, which only the user's setup can
   give.""", """Left for the user (the Speaker case's time range is settled, above):

1. **The Level range's starting value,** 60 dB.
2. **The thinning of the drawing** at 2 px a step, or fewer slices in the burst case than 201.
3. **A measurement in a room and the same impulse in REW,** compared slice by slice, which only the user's setup can
   give."""),
])

PAGE_OLD = """**The page.** **Decay…** (`#fra-room-decay-open`), beside the Room acoustics panel's band list, opens the floating
dialog `#fra-decay-dialog` (Section 9.10) beside the panel; Close and Escape shut it, and it shuts when the panel is
hidden. It holds View and Case, then the view's fields: Rise time (ms), Window (ms), Time range (ms) and Smoothing, or
Band (1/3 or 1/6 octave) and Span (periods); then Slices, Points per octave and Level range (dB). Each field's label is
hidden with it. The cases fill the fields: **Room**, the sliding window with 100 ms, 500 ms, 300 ms, 51 slices, 1/48
octave and 96 points per octave; **Speaker**, the CSD with 1 ms, 10 ms, 9 ms, 51 slices, 1/48 octave and 96 points per
octave; both with the burst decay's 1/3 octave, 40 periods, 201 slices and 48 points per octave. The band is the room
table's picked row (Broadband the measured band, up to $0.45 f_s$). The page asks when the dialog opens and at once when
the view or the case changes, 250 ms after another field changes or a new impulse or band arrives (Level range only
draws again), and ignores a reply whose `revision` is not its last. A line under the form gives the band, its edges and
the resolution, and, when the plot cannot hold every slice, how many it draws; the message line gives the note or the
refusal in the error colour."""
PAGE_NEW = wrap_md(
    "**The page.** **Decay…** (`#fra-room-decay-open`), beside the Room acoustics panel's band list, opens the floating "
    "dialog `#fra-decay-dialog` (Section 9.10) beside the panel; Close and Escape shut it, and it shuts when the panel is "
    "hidden. It holds View and Case, then the view's fields: Rise time (ms), Window (ms), Time range (ms) and Smoothing, "
    "or Band (1/3 or 1/6 octave) and Span (periods); then Slices, Points per octave and Level range (dB). Each field's "
    "label is hidden with it. The cases fill the fields: **Room**, the sliding window with 100 ms, 500 ms, 300 ms, 51 "
    "slices, 1/48 octave and 96 points per octave; **Speaker**, the CSD with 1 ms, 10 ms, 9 ms, 51 slices, 1/48 octave "
    "and 96 points per octave, its time range of 9 ms shorter than its window of 10 ms as the CSD needs (the user's "
    "decision, framework_plan.md, Section 122.8); both with the burst decay's 1/3 octave, 40 periods, 201 slices and 48 "
    "points per octave. The band is the room table's picked row (Broadband the measured band, up to $0.45 f_s$). The "
    "page asks when the dialog opens and at once when the view or the case changes, 250 ms after another field changes "
    "or a new impulse or band arrives (Level range only draws again), and ignores a reply whose `revision` is not its "
    "last. A line under the form gives the band, its edges and the resolution, and, when the plot cannot hold every "
    "slice, how many it draws; the message line gives the note or the refusal in the error colour.")
edit("notes/framework/interfaces.md", [(PAGE_OLD, PAGE_NEW)])

edit("frontend/web/fra_decay.js", [
    ("    // The two cases (framework_plan.md, Section 122.7), each field editable after.\n",
     "    // The two cases (framework_plan.md, Sections 122.7 and 122.8), each field editable after. The Speaker case's time\n"
     "    // range is 9 ms, not the 10 ms first chosen: in the cumulative spectral decay the window's right end stays at the\n"
     "    // peak plus the window, so the range must be shorter than the window (10 ms), and the gateway refuses it\n"
     "    // otherwise; the user kept 9 ms rather than an 11 ms window (framework_plan.md, Section 122.8).\n"),
    ('"right end stays, each slice is what is left, for drive units and cabinets over a few milliseconds. " +\n',
     '"right end stays, each slice is what is left, for drive units and cabinets over a few milliseconds; " +\n'
     '                "its Time range must be shorter than its Window (the Speaker case: 9 ms with a 10 ms window). " +\n'),
    ('"resonances of equal Q decay alike. The first slice, at the back, starts at the impulse\'s peak. REW " +\n'
     '                "draws the same slices from this measurement\'s impulse WAV with the same settings. Where the plot is " +\n'
     '                "too low for every slice it draws every second, third or so and says so under the band; the cursor " +\n',
     '"resonances of equal Q decay alike. The first slice, at the back, starts at the impulse\'s peak. Given " +\n'
     '                "this measurement\'s impulse WAV and the same settings, REW should draw the same slices. Where " +\n'
     '                "the plot is too low for every slice it draws every second, third or so and says so under the " +\n'
     '                "band; the cursor " +\n'),
])
