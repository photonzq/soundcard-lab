"""The main screen shows the number of pages open, the user's suggestion: MainActivity.java reads the gateway's console
lines "page connected (N open)" and "page disconnected (N open)" (gw_page_opened and gw_page_closed in
gateway/src/gw_core.cpp), which carry the count itself, and shows it under the gateway's state while the gateway runs;
android_main_screen.md records it, and interfaces.md, Section 27.6, names the gateway's lines that the app reads, so
that their wording stays in step with the app. Every anchor must occur once, else nothing is written; line endings
kept. Run from the repository's root: python <this script>
"""
import sys
import textwrap
from pathlib import Path

ACT = "android/src/scm/app/MainActivity.java"
NOTE = "notes/framework/android_main_screen.md"
IFACE = "notes/framework/interfaces.md"


def item(text):
    return textwrap.fill(" ".join(text.split()), width=120, initial_indent="- ", subsequent_indent="  ",
                         break_long_words=False, break_on_hyphens=False)


EDITS = {
    ACT: [
        ("""    private static final Pattern RENAMED = Pattern.compile("mDNS: .*; announced as \\"(.*)\\"");
""",
         """    private static final Pattern RENAMED = Pattern.compile("mDNS: .*; announced as \\"(.*)\\"");
    /**
     * The gateway's lines when a page connects or goes, "page connected (N open)" and "page disconnected (N open)"
     * (gw_page_opened and gw_page_closed in gateway/src/gw_core.cpp; interfaces.md, Section 27.6), each with the number
     * of pages open, the pages of the REST interface not counted: the newest line gives the count.
     */
    private static final Pattern PAGES_OPEN = Pattern.compile("\\\\bpage (?:connected|disconnected) \\\\((\\\\d+) open\\\\)");
"""),
        ("""    private String announced = "";  // the name the gateway's announcement went out under, or empty
""",
         """    private String announced = "";  // the name the gateway's announcement went out under, or empty
    /** The pages open, as the gateway's newest page line gave it, for this gateway run; 0 before any. */
    private int pagesOpen;
    /** The line under the gateway's state with the pages open, while the gateway runs (the user's suggestion). */
    private TextView gatewayPages;
"""),
        ("""        row = row();
        engineState = stateCell(row, "Engine");
        gatewayState = stateCell(row, "Gateway");
        recorderState = stateCell(row, "Recorder");
        controls.addView(row, spaced(dp(4)));""",
         """        row = row();
        row.setGravity(Gravity.TOP);  // the columns aligned at the top, so the gateway's extra line moves no other
        engineState = stateCell(row, "Engine");
        gatewayState = stateCell(row, "Gateway");
        recorderState = stateCell(row, "Recorder");
        gatewayPages = smallLabel(" ");  // a line's room kept, so that nothing moves when the count comes
        ((LinearLayout) gatewayState.getParent()).addView(gatewayPages);
        controls.addView(row, spaced(dp(4)));"""),
        ("""    private void startPrograms() {
        pageAddresses.clear();
        everyNetwork = false;
        announced = "";""",
         """    private void startPrograms() {
        pageAddresses.clear();
        everyNetwork = false;
        announced = "";
        pagesOpen = 0;"""),
        ("""            gatewayLog.reset();
            pageAddresses.clear();
            everyNetwork = false;
            announced = "";
        }""",
         """            gatewayLog.reset();
            pageAddresses.clear();
            everyNetwork = false;
            announced = "";
            pagesOpen = 0;
        }"""),
        ("""        final String r = recorderText(engine.running);""",
         """        gatewayPages.setText(!gateway.running ? " "
                             : pagesOpen == 0 ? "no page open"
                             : pagesOpen == 1 ? "1 page open" : pagesOpen + " pages open");
        final String r = recorderText(engine.running);"""),
        ("""                if (a.find()) announced = a.group(1);
                else if (r.find()) announced = r.group(1);""",
         """                if (a.find()) announced = a.group(1);
                else if (r.find()) announced = r.group(1);
                final Matcher o = PAGES_OPEN.matcher(line);
                if (o.find()) pagesOpen = Integer.parseInt(o.group(1));"""),
    ],
    NOTE: [
        ("""  reads Idle, Starting, Ready or Recording.""",
         """  reads Idle, Starting, Ready or Recording. Under the gateway's state a small line gives the pages open while the
  gateway runs, "no page open", "1 page open" or "N pages open", the user's suggestion: the gateway writes "page
  connected (N open)" and "page disconnected (N open)" as a page comes or goes, each with the count itself, so the
  newest of those lines gives it and a line missed changes nothing for long. A page is a browser's tab or window of the
  pages, the phone's own browser included; programs that use the REST interface are not counted, and a page whose
  computer went away without closing it counts until the gateway's connection to it ends."""),
    ],
    IFACE: [
        ("""- The main page's Input panel speaks of Android's processing where it speaks of Windows' on Windows: "Mode: Shared,""",
         item("""The Android app reads these lines of the gateway's console to fill its main screen
         (android/src/scm/app/MainActivity.java), so their wording stays in step with it: the addresses printed at
         start (`open http://...`, `on the network: ...`, Section 8.9), the mDNS lines (`mDNS: "NAME" is announced on the
         network`, `...; announced as "NAME"`, Section 27.8), and the page lines `page connected (N open)` and `page
         disconnected (N open)`, which carry the number of pages open, the REST interface's not counted.""") + "\n" +
         """- The main page's Input panel speaks of Android's processing where it speaks of Windows' on Windows: "Mode: Shared,"""),
    ],
}

out = {}
for path, edits in EDITS.items():
    data = Path(path).read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in data else "\n"
    for old, new in edits:
        o, n = old.replace("\n", nl), new.replace("\n", nl)
        if data.count(o) != 1:
            sys.exit(f"{path}: anchor found {data.count(o)} times, nothing written: {old[:70]!r}")
        data = data.replace(o, n)
    out[path] = data
for path, data in out.items():
    Path(path).write_bytes(data.encode("utf-8"))
    print("written", path)
