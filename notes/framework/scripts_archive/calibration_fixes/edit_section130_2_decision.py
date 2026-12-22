"""Plan Section 130.2 after the user accepted the refusal: when the defect arises (the justification the user asked
for), the microphone case found while writing it (a microphone file on the unity input was handled rightly before the
fix, and the refusal blocks it), Table 324 by the kind of curve, and the decision's state. An edit of the plan's text
(edit_plan), applied by commit_section130_2.py to HEAD's text and by this script, run from the repository's root, to the
working file. It refuses text that already holds it. No equation, table or figure number changes.
"""
import pathlib

PLAN = "notes/framework/framework_plan.md"

OLD_DEFECT = """clear that curve before importing a ratio"). The opposite order was open. When input 2 then took a curve $C_2'$ of
its own (a microphone file, a CSV file or a single-channel loopback), $H_2 \\approx 1/C_2'$ while $H_1$ stayed, and
the two inputs differed by

$$
\\frac{C_1 H_1}{C_2 H_2} = \\frac{C_2}{C_2 / C_2'} = C_2' ,
\\tag{501}
$$

the whole of input 2's new curve. Input 1 went on being made equal to input 2's uncorrected response, while input 2
was corrected by its own curve. Clearing the unity curve opened the same way, since nothing then marked input 2 as
bound to the ratio. `clear_ratio_partner` removed only the unity curves that belonged to the input being changed,
never the ratio that a changed unity input belonged to. In the gateway's check the old code took a microphone curve
onto input 2, and a clear of input 2, without a word (Table 326)."""

NEW_DEFECT = """clear that curve before importing a ratio"). The opposite order was open: input 2 could take a curve $C_2'$ of its
own while input 1 kept $R$. Then $H_2 \\approx 1/C_2'$ while $H_1$ stayed, and for the same signal on both inputs the
corrected readings differed by

$$
\\frac{C_1 H_1}{C_2 H_2} = \\frac{C_2}{C_2 / C_2'} = C_2' ,
\\tag{501}
$$

the whole of input 2's new curve. Whether that is wrong depends on what $C_2'$ describes. Where it includes input 2's
own response, as a single-channel FRA or loopback of input 2 does ($C_2' = S\\,C_2$), or a CSV file of input 2's
measured response, input 2 is corrected for its own response while input 1 goes on being made equal to input 2's
uncorrected one, and the two inputs no longer match: that is the defect. A microphone file is a different case, worked
out after Table 324's introduction below. Clearing the unity curve opened the way to the defect, since nothing then
marked input 2 as bound to the ratio. `clear_ratio_partner` removed only the unity curves that belonged to the input
being changed, never the ratio that a changed unity input belonged to. In the gateway's check the old code took a
microphone curve onto input 2, and a clear of input 2, without a word (Table 326); the microphone curve is the case
that, as worked out below, the old code handled rightly."""

OLD_AFTER_BUILT = """together, as before, and input 2 is then free for a curve of its own (Figure 392). Taking the ratio again onto input 1
stays allowed.

Table 324 sets the refusal beside two other ways to treat a new curve on the unity input. The third way, composing
the curves, is the one that keeps both inputs corrected. With $C_2'$ a measurement of input 2 on its own, input 1's
curve becomes $R\\,C_2'$ and its correction $1/(R\\,C_2')$, so that"""

NEW_AFTER_BUILT = """together, as before, and input 2 is then free for a curve of its own (Figure 392). Taking the ratio again onto input 1
stays allowed.

The defect needs two steps in this order: a ratio imported onto one input, which puts the unity curve on the other,
and then a calibration of the unity input on its own while the ratio stays. Every way of giving the unity input a curve
counted as the second step: a CSV or microphone file, From FRA with a single-channel run or a loopback, a ratio of the
unity input over a third input (which replaces the unity curve too), and a clear of the unity curve followed by any of
these. The clear alone corrects nothing differently in Gain only, since the unity curve is 0 dB and 0°, but it removed
the label that binds input 2 to the ratio. The mirror case is the same: with $1/R$ stored on input 2, input 1 is the
unity input; and the pair can be any two inputs. Never affected were the opposite order, which was refused before; a
new curve on the ratio's input, which already removed its unity partner; the same ratio taken again onto the ratio's
input; a new calibration, a loaded file or a clear of the ratio's input first; and every input outside the pair.

Table 324 sets the refusal beside the other ways to treat a new curve on the unity input, by what the curve describes.
Composing the curves is the way that keeps both inputs corrected when the curve includes input 2's own response. With
$C_2'$ a measurement of input 2 on its own, input 1's curve becomes $R\\,C_2'$ and its correction $1/(R\\,C_2')$, so
that"""

OLD_TABLE = """the same for both inputs, and flat where $C_2' = C_2$. It needs the two curves on one frequency grid, over the band
both cover, and it changes input 1's curve on a request about input 2. The refusal is built because it changes
nothing the user did not ask for, and either of the other ways can replace it later; which one, if any, is the
user's choice.

*Table 324. Three ways to treat a new curve, or a clear, on the unity input of an FRA ratio.*

| Way | Mechanism | Input 1 after a curve $C_2'$ on input 2 | What can go wrong | Status |
|---|---|---|---|---|
| Refuse | `unity_holder` finds the ratio's input; the request is refused and names it | Unchanged; the user clears input 1 first, or starts a new calibration | One more step for the user | Built |
| Replace and drop the ratio | The unity curve is replaced and input 1's ratio removed with it | No curve: input 1 uncorrected | Removes a curve the request did not name | Not built |
| Replace and compose | Input 1's curve becomes $R\\,C_2'$, Eq. (502) | Corrected to the same response as input 2 | Joins two grids and bands; changes input 1 on a request about input 2 | Not built; the user's choice |
"""

NEW_TABLE = """the same for both inputs, and flat where $C_2' = C_2$. It needs the two curves on one frequency grid, over the band
both cover, and it changes input 1's curve on a request about input 2.

A microphone on the unity input is not the defect. A microphone file holds the microphone's response $M$, not input
2's: the program keeps one curve per input, and a microphone file corrects the sensor in front of the input. With an
electrical signal $v$ on input 1 and a sound pressure $p$ at a microphone into input 2, input 2 reads $p\\,M\\,C_2$ and,
corrected by $H_2 = 1/M$, $p\\,C_2$, while input 1 reads $v\\,C_1 H_1 = v\\,C_2$ by Eq. (500). Both corrected readings
keep the same factor $C_2$, so the two inputs stay matched to each other and the microphone is corrected: the
difference $C_2' = M$ of Eq. (501) is the correction of a sensor that only input 2 has. For a microphone file the code
before the fix therefore did what the user would want, and the refusal as built blocks a legitimate step. After two
inputs are matched by the splitter's ratio, a measurement microphone with its own file cannot go onto the unity input
without clearing input 1, which gives up the match. Composing would be wrong for it: input 1's correction
$1/(R\\,M)$ would make input 1 read $v\\,C_2/M$, a microphone's correction on an input with no microphone. The gateway
tells the kinds apart only by the page's label. The page sends `mic` for a `.cal` file or a file with a sensitivity
line (`micFile` in `calibration.js`), `loopback` for FRA and loopback curves, and `csv` for any other file, which may
hold a sensor's response or an input's own. The check of the refusal uses a microphone file (Table 326), so it holds
the refusal as built and will change with the user's decision.

The user accepted the refusal as built, on the account of this section before the microphone case was worked out.
That case was found while writing this justification; whether a microphone file may go onto the unity input, the
third or fourth row of Table 324, is the user's decision.

*Table 324. Ways to treat a new curve on the unity input of an FRA ratio, by what the curve describes.*

| Way | With a microphone file, $C_2' = M$ | With input 2's own response: an FRA or loopback of input 2, or such a CSV file | What can go wrong | Status |
|---|---|---|---|---|
| Replace, as before the fix | Right: the inputs stay matched and the microphone is corrected | Wrong: the inputs differ by $C_2'$, Eq. (501) | A curve of input 2's own breaks the match without a word | Removed by the fix |
| Refuse every curve | Refused: the user clears input 1 first, which gives up the match | Refused: the user clears input 1 first, or starts a new calibration | Blocks a microphone on the unity input | Built; accepted by the user before the microphone case was found |
| Allow a microphone, refuse the rest | Allowed, as before the fix | Refused, as built | A `csv` file is refused even when it holds a sensor's response | Not built; the user's choice |
| Allow a microphone, compose the rest | Allowed, as before the fix | Input 1's curve becomes $R\\,C_2'$, Eq. (502): both inputs read $C_2/C_2'$ | Joins two grids and bands; changes input 1 on a request about input 2; a `csv` file must be taken as one kind or the other | Not built; the user's choice |
| Replace and drop the ratio | Input 1 uncorrected | Input 1 uncorrected | Removes a curve the request did not name | Not built |
"""

EDITS_130_2 = [(OLD_DEFECT, NEW_DEFECT), (OLD_AFTER_BUILT, NEW_AFTER_BUILT), (OLD_TABLE, NEW_TABLE)]


def edit_plan(text):
    if "A microphone on the unity input is not the defect." in text:
        raise SystemExit("the plan already holds this edit")
    for old, new in EDITS_130_2:
        if text.count(old) != 1:
            raise SystemExit(f"not found once: {old[:70]!r}")
        text = text.replace(old, new)
    return text


def main():
    p = pathlib.Path(PLAN)
    raw = p.read_bytes()
    if b"\0" in raw:
        raise SystemExit("a NUL byte: the file was read stale")
    crlf = b"\r\n" in raw
    text = edit_plan(raw.decode("utf-8").replace("\r\n", "\n"))
    if crlf:
        text = text.replace("\n", "\r\n")
    p.write_bytes(text.encode("utf-8"))
    print("edited", PLAN)


if __name__ == "__main__":
    main()
