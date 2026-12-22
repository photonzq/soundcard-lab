"""Plan Section 37.5: the fourth full run on the Linux test computer, at b2fe5cc8 (the user: "run a e2e test on the
linux for this build, if all good, push"), its one failure explained (fra_periodic_live_check.py's floor locked to the
stimulus through the louder loop, shown at two levels by periodic_floor_levels.sh) and the cases for the user; and the
archive README's rows. Each edit of a shared file is a function of its text, which commit_full_test_b2fe5cc8.py applies
to the committed versions; the working files get the same edits right before the commit.

Run:  python notes_full_test_b2fe5cc8.py --preview OUT.md   (the paragraphs alone, for the checks)
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pz_fit"))
from notes_pzfit_auto import bullets, wrap  # noqa: E402

P1 = (
    "**A fourth run, after the launcher's browser rule.** At b2fe5cc8 (Section 141.5) the same run compiled without a "
    "compiler warning, and all the build's checks passed: the engine diagnostics, the gateway's check programs and "
    "the page checks. The end-to-end suite, now 67 checks, passed 65, and `options_check.py` passed with the "
    "programs' paths. The package was built without a compiler warning and passed `packaging/package_check_linux.py` "
    "in full, 114 checks with the three runs of Section 141.5. Every check that the third run failed passes, "
    "`retune_live_check.py` and `lockin_end_to_end_check.py` among them, with the interface's gains raised. One check "
    "failed: in `fra_periodic_live_check.py`, averaging 8 periods of periodic white noise lowered the impulse's floor "
    "by 0.24 dB, where the check asks 3 dB ($-119.5$ dB with 1 period, $-119.7$ dB with 8)."
)

P2 = (
    "Averaging $P$ periods lowers what is not locked to the stimulus, the noise, by $10 \\log_{10} P$, 9.0 dB for 8, "
    "and leaves what repeats with every period, such as the loop's distortion of the broadband noise. With the gains "
    "raised, the impulse's peak stands at $-38.8$ dB, where it stood at $-69.3$ dB in the third run, and the floor "
    "half a period after it, 80.7 dB under the peak, rose with it: $-119.5$ dB here, against $-143.1$ dB with 1 "
    "period then. "
    "That floor repeats with the stimulus and the noise lies under it, so averaging cannot lower it. At 20 dB less, "
    "$-42$ dBFS rms (`scripts_archive/linux_port/periodic_floor_levels.sh`), the noise sets the floor again: it fell "
    "from $-110.6$ dB with 1 period to $-116.9$ dB with 8, by 6.3 dB, and the check passed in full; at its own "
    "$-22$ dBFS rms it failed again, by 0.22 dB. The check's premise, a floor that noise sets, holds through the air "
    "of a laptop and through a weak loop, but not through this loop at $-22$ dBFS rms. Nothing in b2fe5cc8 touches the "
    "measurement: it changed the launcher alone, and the check starts the engine and the gateway without it."
)

P3 = "The cases for the user:"

ITEMS = [
    "**Push as it is.** The check keeps failing on this loop at its own level, for the reason above.",
    "**Compare the floors where noise sets them.** The check would run its comparison of 1 and 8 periods 20 dB under "
    "its level (two more runs, about 3 s), so that noise sets the floor through a cable as through the air, and the "
    "check still finds an average that does not lower the noise; it then runs again on the loop before the push.",
    "**Turn the interface's input gain down** until noise sets the floor at $-22$ dBFS rms. `retune_live_check.py`, "
    "which asks for the tone above $10^{-4}$ FS rms through the shared device, then needs checking again.",
]

P4 = (
    "Recommendation: the second case. It keeps the check able to find an average that does not average, on any loop, "
    "and needs no change to the hardware."
)


def block():
    return "\n\n".join([wrap(P1), wrap(P2), wrap(P3), bullets(ITEMS), wrap(P4)])


END_OF_THIRD = re.compile(r"No failure\s+of\s+the\s+third\s+run\s+remains,\s+though\s+the\s+suite\s+has\s+not"
                          r"\s+been\s+run\s+again\s+as\s+a\s+whole\.\n")


def edit_plan(text):
    assert "**A fourth run, after the launcher's browser rule.**" not in text
    found = list(END_OF_THIRD.finditer(text))
    assert len(found) == 1, f"{len(found)} ends of the third run's record"
    j = found[0].end()
    return text[:j] + "\n" + block() + "\n" + text[j:]


ROWS = [
    "| `linux_port/periodic_floor_levels.sh` | `../framework_plan.md`, Section 37.5, the fourth run: "
    "`fra_periodic_live_check.py` at $-22$ and $-42$ dBFS rms on the USB interface's loop, PipeWire's defaults "
    "switched to it and put back, to tell a floor set by noise from one locked to the stimulus. Argument: the log "
    "folder. | The log folder |",
    "| `linux_port/notes_full_test_b2fe5cc8.py` | Section 37.5's record of the fourth run, its one failure and the "
    "cases, and these rows; each edit a function of the text. | Historical |",
    "| `linux_port/commit_full_test_b2fe5cc8.py` | The commit of that record and these scripts through a temporary "
    "index: the plan and this README as main's versions with these edits alone. | Historical |",
]


def edit_readme(text):
    assert "linux_port/periodic_floor_levels.sh" not in text
    lines = text.split("\n")
    last = max(i for i, line in enumerate(lines) if line.startswith("| `linux_port/"))
    return "\n".join(lines[:last + 1] + ROWS + lines[last + 1:])


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--preview":
        Path(sys.argv[2]).write_text(block() + "\n", encoding="utf-8", newline="\n")
        print("preview written")
    else:
        print(__doc__)
