"""interfaces.md (Section 8.3) and usability_review.md after the fixes of the review's Section 3. Argument: the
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
    ('''On the main page, a trigger level or window edge is dragged on the scope only from within 8 px of its line.''',
     '''No page shows old data as if it were live (usability review, Section 3). The main page (readouts five times a
second), the Lock-in page (snapshots ten times a second), the Meters page (meters messages and readouts) and the
generator page (its preview) note when their data last came. When the gateway connection is lost, the engine is gone
or nothing has come for a few update intervals (2 to 3 s), the plots say "no data since hh:mm:ss: reason" over their
last picture in the error colour, the readouts and tables show that line or "-" instead of their last values, and the
main page stops claiming that the tone or a source plays. On the Meters page a reading taken from the main page's
measurements says "held" while that page's spectrum average is held or complete or its scope stopped, and the trend
takes no point from a held or stale reading. A change made while the gateway is unreachable is said not to be sent.
The forms that set what the gateway stores follow its settings at every state message, keeping a field the user is
editing or has changed but not sent: on the Lock-in page the demodulator, PLL, fast-demodulator and controller forms,
which say "not applied: press Set" while such edits are pending, mark the numbers that are on ("3 (on)") and take
Enter as Set; on the generator page the open source and tone dialogs; on the Files page the snapshot format boxes.
The Lock-in page's folded Feedback summary is built from the engine's snapshot (acting, held, at a limit, no tone, not
started, off) and warns when the gateway's settings and the engine disagree. While a frequency-response sweep owns
the output, the generator's diagram says so and its On boxes wait.

On the main page, a trigger level or window edge is dragged on the scope only from within 8 px of its line.'''),
])

patch("notes/framework/usability_review.md", [
    ('''## 3. Readings that look live when they are not, and forms that drift from the engine
''',
     '''## 3. Readings that look live when they are not, and forms that drift from the engine

All six items are fixed; the rules are written in `interfaces.md` Section 8.3, and the checks are in
`page_logic_check.js`, `generator_page_check.js` and `meters_page_check.js`. What was done for each item:

- **3.1:** the main, Lock-in, Meters and generator pages note when their data last came. When the connection is
  lost, the engine is gone or nothing has come for 2 to 3 s, the plots say "no data since hh:mm:ss: reason" and the
  readouts show that line or "-". The main page's tone and sources stop claiming to play. Meter readings taken from
  the main page's measurements say "held" while its average is held, and the trend takes no frozen points. A change
  made while disconnected is said not to be sent, and a reconnect no longer reloads the forms over unsent edits.
- **3.2:** the Feedback summary is built from the engine's snapshot, in the status colours, and warns when the
  gateway and the engine disagree.
- **3.3:** the Lock-in side forms follow the gateway, keep unsent edits and say "not applied: press Set" while edits
  are pending. The selectors mark "(on)", and Enter presses Set.
- **3.4:** the generator's open dialogs and the Files page's snapshot boxes follow the gateway.
- **3.5:** a demodulator set before the gateway started shows the engine's frequency and filter.
- **3.6:** during a frequency-response sweep, the generator's diagram says the measurement uses the output, and its
  On boxes wait.

The original findings follow.
'''),
])
