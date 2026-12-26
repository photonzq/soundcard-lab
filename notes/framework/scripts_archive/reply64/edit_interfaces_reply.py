"""interfaces.md for the command reply widened to 64 bytes (command layout version 3): Section 4's record (320 bytes,
the reply 64, a spare 32; the header's layout_version, which still said 1, now 3) and a paragraph on the change and
its cost, and the four other places that give a reply's room as 31 characters. Applied to a text given on standard
input or to the working file; each replacement must match exactly once.

  python edit_interfaces_reply.py            edits notes/framework/interfaces.md in place (its line ends kept)
"""
import sys
from pathlib import Path

PATH = Path("notes/framework/interfaces.md")
EDITS = [
    ("remote page talks to the gateway, never to the engine. The command mapping holds a header, a table of clients and a\n"
     "ring of fixed 256-byte command records that any client may write and the engine executes in order.",
     "remote page talks to the gateway, never to the engine. The command mapping holds a header, a table of clients and a\n"
     "ring of fixed 320-byte command records that any client may write and the engine executes in order."),
    ("| 0 | `magic` | 8 bytes | `SCMCMD01` |\n| 8 | `layout_version` | 32-bit unsigned | 1 |",
     "| 0 | `magic` | 8 bytes | `SCMCMD01` |\n"
     "| 8 | `layout_version` | 32-bit unsigned | 3 (2: the 256-byte record with a 32-byte reply) |"),
    ("**Command record**, 256 bytes each:", "**Command record**, 320 bytes each, five whole 64-byte cache lines:"),
    ("| 224 | `reply` | 32 bytes | Short reply text, zero-terminated |\n",
     "| 224 | `reply` | 64 bytes | Reply text, at most 63 characters, zero-terminated |\n"
     "| 288 | `spare` | 32 bytes | 0 |\n"
     "\n"
     "**The reply's room.** Until the command layout's version 3 the reply took 32 bytes, 31 characters, and replies\n"
     "longer than that arrived cut (\"persistence could not be set (memory or slot)\", 45 characters, among them). The\n"
     "owner widened it to 64 bytes, 63 characters. The record grows from 256 to 320 bytes, the reply's 32 bytes and 32\n"
     "spare ones that keep each record on whole cache lines, so the mapping of 256 records grows from 73 728 to\n"
     "$8192 + 256 \\times 320 = 90\\,112$ bytes, 16 KiB more for each engine; a command copies 32 bytes more, nothing at\n"
     "the rates commands come. An engine and a gateway of different versions refuse each other: the gateway says\n"
     "\"command mapping of layout 2, this gateway reads 3: an engine of another build\".\n"),
    ("A reply holds at most 31\n"
     "characters (`CommandRecord.reply`, 32 bytes of the 256-byte record every client shares), so every reply is written to\n"
     "fit; the full explanation goes to the engine's console. The owner decided to keep the field at 32 bytes rather than\n"
     "change the shared record's layout. ",
     "A reply holds at most 63\n"
     "characters (`CommandRecord.reply`, 64 bytes of the 320-byte record every client shares), so every reply is written to\n"
     "fit; the full explanation goes to the engine's console. The owner first kept the field at 32 bytes, 31 characters,\n"
     "rather than change the shared record's layout, and later widened it to 64 bytes (Section 4, \"The reply's room\").\n"),
    ("(a command's reply\nholds 31 characters).", "(a command's reply\nholds 63 characters)."),
    ("replies within the 31 characters of a reply;", "replies within a reply's room (31 characters then, 63 since the command\nlayout's version 3);"),
    ("The reply (at most 31 characters) is short;", "The reply (at most 63 characters) is short;"),
]


def edit(text):
    for old, new in EDITS:
        n = text.count(old)
        if n != 1:
            raise SystemExit(f"interfaces.md holds {n} copies of {old[:70]!r}")
        text = text.replace(old, new)
    return text


if __name__ == "__main__":
    raw = PATH.read_bytes()
    crlf = b"\r\n" in raw
    t = edit(raw.decode("utf-8").replace("\r\n", "\n"))
    PATH.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print("edited", PATH, crlf)
