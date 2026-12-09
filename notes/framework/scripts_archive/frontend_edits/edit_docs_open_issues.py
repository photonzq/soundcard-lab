"""interfaces.md and usability_review.md after the open items of the review's Section 2: engine refusals that name the
setting, the y unit above the plot area, the off-screen trigger marker clear of the trigger-time line. Argument: the
repository root."""
import sys

root = sys.argv[1]


def patch(rel, reps):
    path = f"{root}/{rel}"
    s = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in reps:
        old = old.replace("\n", nl)
        new = new.replace("\n", nl)
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", rel)


patch("notes/framework/interfaces.md", [
    ('''On the main page, a trigger level or window edge is dragged on the scope only from within 8 px of its line. A level
outside the visible vertical range is drawn as a triangle at that edge of the plot with its value ("0.500 above"),
and a press within 8 px of that marker brings it to the pointer; a drag keeps the level within the visible range.''',
     '''The engine's refusals name the setting at fault, for example "the time constant must be above 0", "channel A is not
an input channel of the stream", "the amplitude limits must lie within 0 to 1 FS peak" or "overlap out of range (0 to
0.875 of a segment)". For the lock-in demodulators, the PLLs, the fast demodulators and the controller, the reason
comes from a problem function that the setter itself uses (`lockin_demod_problem`, `lockin_pll_problem`,
`fast_problem`, `ctl_problem`), so that the check and its message cannot drift apart; the scope, spectrum,
cross-spectrum and burst refusals of `engine_main.cpp` are split by cause.

On the main page, a trigger level or window edge is dragged on the scope only from within 8 px of its line. A level
outside the visible vertical range is drawn as a triangle at that edge of the plot with its value ("0.500 above"),
moved to the right of the trigger-time line when its label would cross it, and a press within 8 px of that marker
brings it to the pointer; a drag keeps the level within the visible range.

The plots of `plot.js` (main page, generator, FRA, meters) draw the y unit above the plot area at the axis, as the
lock-in page does, with a top margin of 22 px, so that a wide top tick label such as "0.010" cannot touch it.'''),
])

patch("notes/framework/usability_review.md", [
    ('''The engine's own refusals still name no field ("settings out of range"); naming it would need a change of the
engine's replies. The trigger drag was also fixed for a level outside the visible range (Section 8.3 of
`interfaces.md`).''',
     '''The engine's refusals now name the setting at fault, from problem functions that the setters themselves use, with
checks in `dsp_checks.cpp`. The trigger drag was also fixed for a level outside the visible range, its marker keeps
clear of the trigger-time line, and the y unit of the shared plots sits above the plot area, clear of the top tick
label (Section 8.3 of `interfaces.md`). A trace can still run through the marker's label, which is drawn without a
backing, as all plot text is.'''),
])
