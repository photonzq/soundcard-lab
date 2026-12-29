"""Adds to notes/framework/android_main_screen.md the main screen's first pass as built in MainActivity.java: what was
built of the proposal in the native theme, how the review's open points were settled, what is not built yet, and the
static checks; nothing was tried on a phone. Appends at the end of the note; refuses if the section exists. Line
endings kept. Run from the repository's root: python <this script>
"""
import sys
import textwrap
from pathlib import Path

NOTE = Path("notes/framework/android_main_screen.md")


def para(text):
    return textwrap.fill(" ".join(text.split()), width=120, break_long_words=False, break_on_hyphens=False)


def item(text):
    return textwrap.fill(" ".join(text.split()), width=120, initial_indent="- ", subsequent_indent="  ",
                         break_long_words=False, break_on_hyphens=False)


SECTION = "\n\n".join([
    "## The first pass as built",
    para("""`MainActivity.java` now builds the screen of this note in the device's own theme, in portrait. It was
    compiled and packaged on the Linux test computer and read through; it has not run on a phone, so the dimensions
    above remain starting points for the first trial. The review's open points were settled as recommended, and each
    can be changed."""),
    "\n".join([
        item("""The title is Android's own title bar, with the launcher icon beside the app's name
        (`ActionBar.setIcon`); the build has no R class, so the icon is found by name."""),
        item("""Under a small "WEB INTERFACE" label, the large block shows each address as before, white, from 34 sp
        down to 14 sp; a long IPv6 address may now take two lines, broken after its colons and never within the port
        (zero-width spaces in the shown text only). A tap on a line selects it for sharing, the others then shown
        fainter; the first address another device can open is selected at the start; a long press still copies its
        own line. While stopped the line below previews the address once started; while running it carries the
        announced name."""),
        item("""Copy URL and QR code act on the selected address with its scheme and closing slash, enabled only while
        the gateway has given an address for this run and no Stop is under way; QR code is hidden for an address of
        this phone alone. The QR code opens in Android's own dialog, black modules on white with a four-module quiet
        zone, each module a whole number of pixels within 70 % of the screen's shorter side, drawn without scaling,
        and the full link beneath it; the dialog closes when the selected address, the gateway's run or the sharing
        changes."""),
        item("""The three programs' states stand in three columns, a word after a mark: a filled dot in the palette's
        green for running or listening, in its red for recording, and a grey outline for every other state. The engine
        reads Starting from Start until its state says running, for at most 15 s, then Running; the gateway reads
        Starting until it has given the pages' address for this run, then Listening, and Ended where it has returned
        while the engine runs; the recorder reads Idle, Starting, Ready or Recording."""),
        item("""Start and Stop share the width, 48 dp high, Android's own buttons. Stop greys the sharing at once and
        shows "- Stopping -" in the large block until both programs have ended (the review's point 3)."""),
        item("""The network and the port are fields while stopped and a locked summary in the same room while running,
        so nothing below moves: the chosen network and the port the gateway actually took, with Android's lock icon,
        whose tap shows the message "To change the network or the port, stop the engine and start it again." (the
        user's request). A port outside 1024 to 65535 gets Android's error mark by the field."""),
        item("""Keep screen on and IPv6 are Android's own switches, side by side; the IPv6 rule stays as built in
        Section 159.37 of the plan."""),
        item("""The console has a 30 dp header with the words Expand and Collapse rather than a symbol, whose glyph not
        every phone's font draws; Expand gives the console the whole screen below the title bar, its lines and place
        kept (the review's point 4). Its text is 12 sp."""),
        item("""The controls above the console scroll in a view of their own, so none is out of reach where the screen
        is short; the two-pane landscape layout is not built (the review's point 5)."""),
    ]),
    para("""The checks: `javac` with every lint warning (`-Xlint:all`) gives none for the app's code and one for the
    encoder's unchanged `DataTooLongException` (no `serialVersionUID`), which the build's own lint settings do not
    report; `build_apk.sh` packaged the APK. Nothing was installed on a phone."""),
]) + "\n"

data = NOTE.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in data else "\n"
if "## The first pass as built" in data:
    sys.exit("the section exists already: nothing written")
new = data.rstrip("\r\n") + nl + nl + SECTION.replace("\n", nl)
NOTE.write_bytes(new.encode("utf-8"))
print("section written")
