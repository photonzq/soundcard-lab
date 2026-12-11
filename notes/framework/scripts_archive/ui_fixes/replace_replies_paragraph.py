"""interfaces.md Section 8.3: the paragraph "Replies by origin" replaced as a whole, after the user's rule that a reply
the gateway makes on its own is shown on every page that shows its panel (only a reply to a page's request is limited
to that page) and that a reply stored by an HTTP route is tagged -2 and shown on none. Wrapped at 120 characters.
Argument: the repository root.
"""
import sys
import textwrap

PARAGRAPH = "**Replies by origin** (the user's decision on the UI audit, `ui_audit.md`, decision 4, and the user's rule for the gateway's own replies). A reply to a page's request is shown only on the page that sent the request, under the panel that sent it; a reply the gateway makes on its own is shown on every page that shows its panel; and either only when it is a refusal or a warning. The gateway knows the connection each request comes from: it sends each page connection its number once, in a `page` message, as the connection opens, and it tags every reply it stores in the state with the number of the connection whose request it answers, in the state's `replies`: an object whose keys are the replies' paths and whose values are those numbers. A path names a field from the state's root by its keys joined by dots, an element of a list by its index from 0: `tone.message`, `sources.2.message`, `tones.0.message`, `lockin.messages.demod`, `generator.filter_messages.source3`, `request_message`. The tag is set where the reply is made: while the gateway handles a page's request, every reply it stores takes that page's number, also a reply that repeats the text already stored; a reply that continues a run a page started (an FRA, impedance or sweep run, a recording, a calibration step) takes the number of the page that started it; a reply to a request that came over an HTTP route (the Snapshot button's POST `/api/snapshot`) is tagged -2 (`kGwRouteOrigin`), a number that names no page, since the route's own answer carries it; a reply the gateway makes on its own (a source that ended, a filter, equaliser or generator filter that could not be loaded again at a new rate, a stream that reopened, an engine that restarted) has no tag. A reply cleared to empty loses its tag. Replies the gateway sends in a message of their own (`fra_reply` and `fra_gate`, `sweep_reply`, the impedance service's `impedance_result` to `hello`, the generator filters' `generator_rows_reply` and `genfilter_view`, the input filter's `filter_view` of a preview) go to the requesting connection alone, and a request that no page sent goes to no page. The calibration answers in the state (`calibration.message`); its `calibration_view` is the view's data and goes to every page that shows the view. A snapshot keeps the state without `replies`, whose page numbers mean nothing in a saved file. A page shows a stored reply when `replies` names its own number for that path, when `replies` has no key for the path (the gateway's own reply), or when the state has no `replies` or has `replies` null (a gateway that does not tag); it does not show a reply that `replies` tags with another number, -2 among them. So a page that was just opened, reloaded or opened in a second window shows none of the replies to requests made before, and every page shows the gateway's own. The pages share the rule through `ScmReplies` (`replies.js`, loaded before the page's scripts): `ScmReplies.hello(m)` takes the `page` message of the page's own connection, `ScmReplies.mine(state, path)` says whether a stored reply is shown on the page, and `ScmReplies.page` is the page's number, null before its `page` message. A panel that keeps a connection of its own (the Record panel, `record.js`) takes a tracker of its own from `ScmReplies.connection()`, with the same members, and gives it that connection's `page` message. The shared header keeps a connection of its own too; it takes no `page` message and shows no stored reply. In particular it no longer shows `request_message`: the page that sent the request shows it under the panel that sent it, in the error colour (the Generator page on the refusals line under the diagram, the Filters page on its reply line; the main page's requests cannot fail to be understood)."


def main():
    path = sys.argv[1] + "/notes/framework/interfaces.md"
    with open(path, encoding="utf-8", newline="") as f:
        src = f.read()
    eol = "\r\n" if "\r\n" in src else "\n"
    lines = src.split(eol)
    k = [i for i, l in enumerate(lines) if l.startswith("**Replies by origin**")]
    if len(k) != 1:
        sys.exit("the paragraph not found once")
    e = k[0]
    while e < len(lines) and lines[e].strip():
        e += 1
    lines[k[0]:e] = textwrap.wrap(PARAGRAPH, width=120, break_long_words=False, break_on_hyphens=False)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(eol.join(lines))


if __name__ == "__main__":
    main()
