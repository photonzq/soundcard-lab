"""Plan Section 99.11: the user's answers to the six questions of Section 99.10, and what each means for the build.

Appends the section to the end of notes/framework/framework_plan.md (after 99.10), in the file's own line endings.
Refuses to run twice.

Run:  python notes_zoom_build_answers.py REPO_ROOT
"""
import sys
from pathlib import Path

TEXT = r"""
### 99.11 The user's answers to the build's questions

The user answered the six questions of Section 99.10, the first suggestion each time but for the frequency axis.

1. **A Zoom button in the main page's spectrum heading and one beside each demodulator on the Lock-in page.** Both open
   the same window, which has a connection of its own to the gateway; the main page sends its spectrum cursor on a
   channel that every window of its origin hears, so that the cursor serves whichever page opened the window.
2. **All eight demodulators listed; a centre set in the window switches an off one on**, with the settings the
   gateway keeps for it and the window's reference, and the Lock-in page shows it on.
3. **The spectrum's list of windows, HFT144D by default**, as on the main page.
4. **Every completed record until Clear, or a count after which the average is complete and stops**, as the
   spectrum's linear average, with Clear, Stop and Continue.
5. **The offset from the centre by default, with a switch to absolute frequencies**, as a phase-noise plot reads:
   the lines are labelled by their distance from the centre, $k\,\Delta f$, and the centre itself in the window's
   heading.
6. **The zoom runs on in the engine until it is switched off in the window**, which has On and Off; a window opened
   again shows the average so far, and the tapped demodulator stays in use meanwhile.
"""


def main(root):
    plan = Path(root) / "notes" / "framework" / "framework_plan.md"
    text = plan.read_bytes().decode("utf-8")
    if "### 99.11 " in text:
        print("Section 99.11 is there already; nothing written")
        return 1
    if "### 99.10 " not in text:
        print("Section 99.10 is missing; run notes_zoom_build_questions.py first")
        return 1
    eol = "\r\n" if "\r\n" in text else "\n"
    if not text.endswith(eol):
        text += eol
    plan.write_bytes((text + TEXT.replace("\n", eol)).encode("utf-8"))
    print("appended Section 99.11")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "."))
