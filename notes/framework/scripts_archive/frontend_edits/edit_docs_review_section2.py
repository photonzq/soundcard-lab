"""interfaces.md and usability_review.md after the off-screen trigger fix and the fixes of the review's Section 2.
Argument: the repository root."""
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
    ('''`message` (the gateway's text for the last reply: ENBW, settling time and output rate after a `set`, otherwise the engine's reply) |''',
     '''`message` (the gateway's text for the last reply: ENBW, settling time and output rate after a `set`, otherwise the engine's reply), `messages` (the last reply per panel: `demod`, `pll`, `fast`, `ctl` and `stats`, which the page shows each in its own panel) and, in each demodulator record, `enbw` and `settle_s` of its last accepted `set`. The gateway stores a setting only when the engine accepts it; a refused one leaves the settings in force and its reply says so |'''),
    ('''| `meters` | `interval_s` (the update interval in s, 0.001 or more; 0 switches the meters off): code 80; or `action` `reset`: code 81. The gateway keeps the interval and sends it again to an engine it finds later. Section 19 |''',
     '''| `meters` | `interval_s` (the update interval in s, 0.001 or more; 0 switches the meters off): code 80; or `action` `reset`: code 81. The gateway keeps the interval only when the engine accepts it and sends it again to an engine it finds later; the state's `meters_interval` is the interval in force and `meters_message` the reply to a refused interval or to a reset. Section 19 |'''),
    ('''`counters_message` (the last reset of the streams' counters, with its time, or the engine's refusal),''',
     '''`counters_message` (the last reset of the streams' counters, with its time, or the engine's refusal), `request_message` (the last page request the gateway could not understand, with its time; the shared header shows it on every page), `meters_message` and `meters_interval` (the `meters` row),'''),
    ('''Checks: `frontend/checks/header_check.js` (header.js in Node with stand-ins: the marked link, the indicators,''',
     '''Every page answers the user where the user acted (usability review, Section 2). An engine's or the gateway's reply is
shown under the panel whose button or field caused it: a refusal in the error colour, a reply taken with a reservation
(a tone held at the level limit, a trigger tone that does not play, bursts kept for a source's start) in the caution
colour; plain confirmations such as "scope set" are not shown. Before sending, a page checks its number fields and
names an empty field or one outside its min and max next to the button instead of sending nothing or a default. The
fields that the gateway also stores (the scope's, the spectrum's, the band's, the tone's and the sources' settings on
the main page) follow the gateway's values whenever they are not being edited, so that a value the gateway clamped or
another window changed shows, and a click never sends an old value back.

On the main page, a trigger level or window edge is dragged on the scope only from within 8 px of its line. A level
outside the visible vertical range is drawn as a triangle at that edge of the plot with its value ("0.500 above"),
and a press within 8 px of that marker brings it to the pointer; a drag keeps the level within the visible range.

Checks: `frontend/checks/header_check.js` (header.js in Node with stand-ins: the marked link, the indicators,'''),
])

patch("notes/framework/usability_review.md", [
    ('''## 2. Replies and refusals that never reach the user

When the engine or the gateway refuses a setting, the page usually keeps showing the value the user typed. Each item
below hides a refusal or an important state.
''',
     '''## 2. Replies and refusals that never reach the user

When the engine or the gateway refused a setting, the page usually kept showing the value the user typed. All nine
items are fixed; the rule they now follow is written in `interfaces.md` Section 8.3, and the checks are in
`page_logic_check.js`, `generator_page_check.js`, `meters_page_check.js` and `gateway_actions_check.py`. What was
done for each item:

- **2.1:** the scope's and the spectrum's replies show under their panels, and their fields and the band follow the
  gateway's values.
- **2.2 and 2.3:** the lock-in keeps one reply per panel, and the selected demodulator's ENBW and settling time stay
  beside its time constant. A refused setting is no longer stored.
- **2.4:** the meters' refused interval or reset shows in the toolbar, and the interval select shows the interval in
  force.
- **2.5:** a panel's Add to trend opens the folded trend box.
- **2.6:** under the generator's diagram, only refusals (in the error colour) and warnings (in the caution colour)
  are shown.
- **2.7:** the FRA header shows the gateway's status, and the setup panel names the missing stream.
- **2.8:** the pages name empty or invalid fields before sending, the generator dialog notes multitone tones beyond
  four, and the gateway reports a request it cannot understand in the shared header.
- **2.9:** the tone needs an output ticked, as sources do, and a playing tone keeps its last one. Cancelling an output
  change resets the dropdowns. Refresh says what it found. Stop output names the gateway. The consent text for
  Windows' enhancements reads as one sentence.

The engine's own refusals still name no field ("settings out of range"); naming it would need a change of the
engine's replies. The trigger drag was also fixed for a level outside the visible range (Section 8.3 of
`interfaces.md`).
'''),
])
