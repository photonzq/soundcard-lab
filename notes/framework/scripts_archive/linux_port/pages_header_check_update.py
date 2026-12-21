"""pages_header_check.py brought up to the header as it is: the expected outline gains the remote-control mark
span#hdr-remote (after Stop output's reply, as header.js has placed it since 79fe687d, interfaces.md Section 39), and
the Stop reply it writes is made longer than any room the header can give (four times the old reply, as the status's
test text is four times its sentence), since at the check's 1600 px the old reply of about 110 characters fitted the
messages' room and was rightly not cut; the reply's width and the room are printed with the result. Anchored edits;
each anchor must occur once. Run from the repository's root."""
from pathlib import Path

P = Path("frontend/checks/pages_header_check.py")
EDITS = [
    ('OUTLINE = ["header", "  h1", "  nav.page-links", "  div.header-end", "    span.header-msgs", "      span.stop-message",\n'
     '           "      button#hdr-rec-stop",',
     'OUTLINE = ["header", "  h1", "  nav.page-links", "  div.header-end", "    span.header-msgs", "      span.stop-message",\n'
     '           "      span#hdr-remote", "      button#hdr-rec-stop",'),
    ("  const REPLY = '12:00:00: a generator request was not understood (ValueError: invalid literal for int() with ' +\n"
     "                'base 10: abc)';\n",
     "  // longer than any room the header gives the messages, as LONG is: one reply of about 110 characters fits the room\n"
     "  // at 1600 px and is rightly not cut\n"
     "  const REPLY = ('12:00:00: a generator request was not understood (ValueError: invalid literal for int() with ' +\n"
     "                 'base 10: abc) ').repeat(4).trim();\n"),
    ("                  replyCut: reply.scrollWidth > reply.clientWidth, replyTitle: reply.title === REPLY,\n",
     "                  replyCut: reply.scrollWidth > reply.clientWidth, replyTitle: reply.title === REPLY,\n"
     "                  replyWidth: reply.scrollWidth, room: reply.parentElement.clientWidth,\n"),
    ("                      f[\"replyCut\"] and f[\"replyTitle\"], f\"cut {f['replyCut']}, title {f['replyTitle']}\")\n",
     "                      f[\"replyCut\"] and f[\"replyTitle\"], f\"cut {f['replyCut']}, title {f['replyTitle']} (the reply \"\n"
     "                      f\"{f['replyWidth']} px, the messages' room {f['room']} px)\")\n"),
]
s = P.read_text(encoding="utf-8")
for old, new in EDITS:
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"anchor found {n} times: {old[:70]!r}")
    s = s.replace(old, new)
P.write_text(s, encoding="utf-8", newline="\n")
print("pages_header_check.py updated")
