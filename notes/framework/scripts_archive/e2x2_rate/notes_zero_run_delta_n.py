"""Makes clearer in plan Section 77.5 why the length of a run of zeros does not give the frames lost: with Z zeros in
the record and M frames of the signal missing, the signal after the zeros comes Z - M frames late, the step that the
slip test measures from the tone's phase, and the frames lost net are M - Z; written-over zeros (M = Z), added zeros
(M = 0, the playback slips) and the capture event of Section 75.16 (Z = 24, step -24, so M = 48) as the three cases;
the step known only modulo the tone's period. Adds the archive row of this script.

    python notes_zero_run_delta_n.py REPO_ROOT

The anchor must occur exactly once; the script stops without writing anything otherwise."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
archive = root / "notes/framework/scripts_archive/README.md"

OLD = r"""45°, for the rest of the stream. A hold only moves the moment at which that step shows. The run's length does not give
$\Delta n$ (here 24 zeros against a step of $-24$ frames), so only a new measurement of the delay between output and
input after the run (the bank's $\Delta$, `lockin_set_delta`) could undo the step. A demodulator on a PLL reference
"""

NEW = r"""45°, for the rest of the stream. A hold only moves the moment at which that step shows. The zeros do not tell
$\Delta n$, because they need not stand one for one in the place of the frames lost. With $Z$ zeros in the record and
$M$ frames of the signal missing, the signal after the zeros comes $Z - M$ frames late, which is the step that the slip
test measures from the tone's phase, and $\Delta n = M - Z$. Zeros written over frames leave the timing as it was
($M = Z$, no step). Zeros added while no frame is lost, as in the playback slips, delay the signal by their own length
($M = 0$: 48 zeros and a step of $+48$ frames in the sixth opening of the control, Section 75.12). In the event of
Section 75.16, 24 zeros stood in for 48 frames: $Z = 24$ and a step of $-24$ frames give $M = 24 - (-24) = 48$ and
$\Delta n = 48 - 24 = 24$. The phase gives the step only modulo the tone's period, 192 frames at 1 kHz and 192 kHz;
$-24$ is the reading nearest zero, and $+168$ would need 144 frames more delay than the zeros give. The check counts
$Z$ only, so only a new measurement of the delay between output and input after the run (the bank's $\Delta$,
`lockin_set_delta`) could undo the step. A demodulator on a PLL reference
"""

ANCHOR_ROW = "| `e2x2_rate/notes_zero_run_lockin_hold.py` |"
ROW = ("| `e2x2_rate/notes_zero_run_delta_n.py` | Makes clearer in plan Section 77.5 why a run's length does not give the "
       "frames lost: Z zeros and M frames missing give a step of Z - M frames and Delta n = M - Z; written-over zeros, "
       "added zeros (the playback slips) and the capture event (Z = 24, step -24, M = 48); the step known modulo the "
       "tone's period; and this row. Argument: the repository's root. | Historical |\n")


def eol(path):
    return "\r\n" if b"\r\n" in path.read_bytes() else "\n"


def main():
    p = plan.read_text(encoding="utf-8")
    a = archive.read_text(encoding="utf-8")
    p_eol, a_eol = eol(plan), eol(archive)
    if p.count(OLD) != 1:
        sys.exit(f"the sentence of Section 77.5: found {p.count(OLD)} times")
    if a.count(ANCHOR_ROW) != 1:
        sys.exit("the archive row of notes_zero_run_lockin_hold.py not found once")
    longest = max(len(ln) for ln in NEW.splitlines())
    if longest > 120:
        sys.exit(f"a line of the new text has {longest} characters")
    p = p.replace(OLD, NEW)
    j = a.index("\n", a.index(ANCHOR_ROW)) + 1
    a = a[:j] + ROW + a[j:]
    plan.write_text(p, encoding="utf-8", newline=p_eol)
    archive.write_text(a, encoding="utf-8", newline=a_eol)
    print(f"Section 77.5 clarified (longest line {longest}); archive row added")


if __name__ == "__main__":
    main()
