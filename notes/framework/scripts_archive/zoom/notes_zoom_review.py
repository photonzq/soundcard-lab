"""Plan Section 99.13: a static performance review's four remarks on the zoom spectrum (performance_review.md, claim
C26), each set against the build of Section 99.12, and the corrections they call for.

1. Section 99.4 said that the half-band's taps at odd distances from the centre are zero. It is the other way round:
   H(z) = (z^-(2K-1) + G(z^2)) / 2 has its centre 1/2 at the odd index 2K - 1 and G's taps at the even indices, so
   the zeros lie at even, nonzero distances from the centre. The sentence in Section 99.4 and the same sentence in
   zoom_design_numbers.py's description are corrected (that script's description reflowed, its code unchanged).
2. The Section 99 opening names 99.13.
3. Section 99.13 is added after 99.12: the zero taps, the record in progress transformed again at every update even
   when no output arrived (the change that would stop it, left to the user), the complex spectrum from two real
   transforms with its centre line kept, and no sliding transform.

The functions take and return the files' text with LF line endings; run as a script, it edits the plan and
zoom_design_numbers.py in place (keeping their line endings) and refuses if a passage is not there exactly once.

Run:  python notes_zoom_review.py
"""
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent            # notes/framework/scripts_archive/zoom
PLAN = HERE.parents[1] / "framework_plan.md"      # notes/framework/framework_plan.md
NUMBERS = HERE / "zoom_design_numbers.py"
WIDTH = 120

OLD_HALFBAND = (
    "input rate, so the stage is a half-band filter: its taps at odd distances from the centre are zero and its centre tap\n"
    "is 1/2. Far from the end the band to keep is narrow and the stage short; the last stage carries the sharp edge.\n")
NEW_HALFBAND = (
    "input rate, so the stage is a half-band filter: its taps at even, nonzero distances from the centre are zero and its\n"
    "centre tap is 1/2. Far from the end the band to keep is narrow and the stage short; the last stage carries the sharp\n"
    "edge.\n")

OLD_OPENING = ("as decided, 99.10 and 99.11 the questions the build raised and their answers, and 99.12 the zoom spectrum as "
               "built.\n")
NEW_OPENING = ("as decided, 99.10 and 99.11 the questions the build raised and their answers, 99.12 the zoom spectrum as built, "
               "and\n99.13 a performance review's remarks set against the build.\n")

HEADING = "### 99.13 The performance review's remarks on the zoom: one correction, one repeated transform, two already met"

PARAGRAPHS = [
    "A static review of the program's performance, triaged in `performance_review.md` (claim C26), made four remarks "
    "on the zoom spectrum. Each is set here against the build of Section 99.12: one corrects a sentence of Section "
    "99.4, one finds work that the worker repeats, and the build already meets the other two.",

    "**The half-band's zero taps lie at even distances from the centre, not odd.** Section 99.4 said the opposite, and "
    "the sentence there is corrected. A stage is $H(z) = \\tfrac12\\left(z^{-(2K-1)} + G(z^2)\\right)$ with $G$ of "
    "length $2K$, so $G(z^2)$ places the taps of $G$ at the even indices $0, 2, \\ldots, 4K-2$, and the centre tap "
    "$h_{2K-1} = 1/2$ sits at an odd index. The taps besides the centre therefore lie at odd distances from it, and the "
    "taps at even, nonzero distances are zero: the seven-tap stage ($K = 2$) reads "
    "$h_0, 0, h_2, \\tfrac12, h_2, 0, h_0$. The engine was built on this layout (`zoom_coeffs.h` holds "
    "$c_i = h_{2i}$, and `stage_run` in `zoom.cpp` multiplies only these and the centre), and the multiplies that "
    "Section 99.4 counts are those of these taps, so only the sentence was wrong. The description in "
    "`zoom_design_numbers.py` said the same and is corrected too.",

    "**Completed records are transformed once each; the record in progress is transformed at every update, also when "
    "no output arrived.** The worker (`worker_pass` in `zoom.cpp`) transforms each completed record once, under the "
    "window over a whole record that it computes once, when the zoom is set. The record in progress it transforms at "
    "every update, as Section 99.9 decided, but it also computes that record's window over its $n$ outputs anew each "
    "time, and it does both whether or not an output arrived since the last update. An output arrives every "
    "$T_\\mathrm{out} = 2^m/f_s$, so at an update rate $r$ above $1/T_\\mathrm{out}$ the same transform is repeated "
    "about $r\\,T_\\mathrm{out}$ times. At $m = 20$ and $f_s = 48$ kHz, "
    "$T_\\mathrm{out} = 2^{20}/48\\,000\\ \\mathrm{Hz} = 21.8$ s: the same record in progress is transformed about 66 "
    "times per output at the 3 Hz that the window sets by default when the lines lie 1 Hz apart or closer, and about "
    "218 times at 10 Hz, each time a window over up to $N$ points and two real transforms of $N$ points. At the "
    "default rates the repeats begin at $m = 14$, where $1/T_\\mathrm{out} = 48\\,000/2^{14} = 2.93$ Hz falls below "
    "3 Hz, and at the 30 Hz maximum they begin at $m = 11$, where $1/T_\\mathrm{out} = 23.4$ Hz.",

    "**The review's remedy for the repeats applies, and the user decides on it.** The worker would keep the record in "
    "progress's line powers while their key holds, the key being the reset count, the record's first output and its "
    "number of outputs $n$, and would compute the window and the two transforms only when the key changes; the "
    "clipping mark would still be read at every update. A change of window starts a new zoom (`zoom_same_record`), so "
    "the key need not hold the window. Results would go out at the update rate as before, with the same traces and "
    "the same progress, so nothing the window shows would change; what would go is the repeated window and transforms "
    "at large $m$. A check of the whole zoom with a carrier on the centre line would come with it (the next remark). "
    "Left as built, the zoom shows the same results and repeats that work. The change is to the engine and needs a "
    "build and the checks of Section 99.12 in a clone of its own, so it is not made here.",

    "**The complex spectrum comes from two real transforms, and nothing removes its centre line.** A record's outputs "
    "are complex, $z_i = u_i + i\\,v_i$. The worker transforms the real parts and the imaginary parts as two real "
    "sequences, $A_k$ and $B_k$, with the real transform that each back end offers (FFTW, oneMKL or pocketfft; with "
    "FFTW, the plans from the wisdom of Section 98), and forms $Z_k = A_k + i\\,B_k$ for $k = 0, \\ldots, N/2$. Since "
    "$u$ and $v$ are real, $A_{N-k} = \\overline{A_k}$ and $B_{N-k} = \\overline{B_k}$, and the other half is "
    "$Z_{N-k} = \\overline{A_k} + i\\,\\overline{B_k}$ (`transform` in `zoom.cpp`). That is the complex transform "
    "exactly, at about the cost of one complex transform of $N$ points, since a real transform of $N$ points costs "
    "about half of one. A complex-to-complex transform of its own, as the review proposed, would therefore save "
    "nothing, and in FFTW builds it would need wisdom of its own for every size, so it is not taken. Nothing removes "
    "the mean: the centre line is $Z_0 = A_0 + i\\,B_0$ and holds a carrier at the centre frequency at its level. The "
    "chain's own check feeds a tone at the centre and reads it at the response's gain (Section 99.12), but the whole "
    "zoom's check puts its tone 7 lines above the centre, so a carrier on the centre line itself would be checked "
    "only with the change above.",

    "**A sliding transform is not used, and the rest of the review's list is how the zoom is built.** The review "
    "advised against a sliding DFT, at least at first, for its stability over hours at 140 to 160 dB, and advised a "
    "plain transform of each record, a window cached once a record is full, I and Q in double precision, symmetric "
    "half-band stages in polyphase form and delay lines allocated in advance. The zoom is built so (Sections 99.9 and "
    "99.12): each completed record is transformed whole, once; the window over a whole record is computed once, when "
    "the zoom is set; the chain, the ring and the transforms work in double precision; the stages are symmetric "
    "half-bands in polyphase form with their zero taps skipped; and every buffer is allocated when the zoom is set. "
    "Only the window of the record in progress is computed during a run, because its length $n$ grows, and with the "
    "change above it would be computed only when $n$ changes.",
]


def wrap_md(paragraph, width=WIDTH):
    """Greedy wrap at spaces outside $...$, so that no inline formula is split across lines."""
    words, cur, in_math = [], "", False
    for ch in paragraph:
        if ch == "$":
            in_math = not in_math
        if ch == " " and not in_math:
            words.append(cur)
            cur = ""
        else:
            cur += ch
    words.append(cur)
    lines, line = [], ""
    for w in words:
        if line and len(line) + 1 + len(w) > width:
            lines.append(line)
            line = w
        else:
            line = f"{line} {w}" if line else w
    lines.append(line)
    return "\n".join(lines)


def section_text():
    parts = [HEADING] + [wrap_md(p) for p in PARAGRAPHS]
    text = "\n\n".join(parts)
    longest = max(len(s) for s in text.split("\n"))
    if longest > WIDTH:
        raise SystemExit(f"a line of Section 99.13 is {longest} characters long")
    return text


def replace_once(text, old, new, what):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"{what}: found {n} times, expected once")
    return text.replace(old, new)


def edit_plan(plan):
    plan = replace_once(plan, OLD_HALFBAND, NEW_HALFBAND, "Section 99.4's sentence on the zero taps")
    plan = replace_once(plan, OLD_OPENING, NEW_OPENING, "Section 99's opening")
    if "\n### 99.13 " in plan:
        raise SystemExit("Section 99.13 is there already")
    return replace_once(plan, "\n\n## 100. ", "\n\n" + section_text() + "\n\n## 100. ", "the start of Section 100")


def edit_numbers(src):
    """zoom_design_numbers.py's description of method 2b: the sentence corrected and the paragraph reflowed."""
    lines = src.split("\n")
    first = next(i for i, s in enumerate(lines) if s.startswith("2b. "))
    last = next(i for i in range(first + 1, len(lines)) if lines[i].startswith("3. "))
    body = " ".join(s.strip() for s in lines[first:last])
    body = replace_once(body, "its taps at odd distances from the centre zero;",
                        "its taps at even, nonzero distances from the centre zero;", "the description's sentence")
    new = textwrap.wrap(body, width=WIDTH, subsequent_indent="   ", break_long_words=False, break_on_hyphens=False)
    return "\n".join(lines[:first] + new + lines[last:])


def main():
    for path, edit in ((PLAN, edit_plan), (NUMBERS, edit_numbers)):
        raw = path.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        new = edit(raw.replace("\r\n", "\n"))
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(new.replace("\n", "\r\n") if crlf else new)
        print(f"{path.name}: edited")


if __name__ == "__main__":
    main()
