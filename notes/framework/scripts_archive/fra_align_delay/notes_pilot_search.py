"""Plan Section 89.8 (section89_8.md, rewrapped at 120 columns with inline mathematics kept whole) after Section 89.7,
and Sections 89.2 and 89.3 saying the pilot's search is now the buffering plus 2 s. Run from the repository's root."""
import pathlib
import re
import textwrap

HERE = pathlib.Path(__file__).resolve().parent
src = (HERE / "section89_8.md").read_text(encoding="utf-8").replace("\r\n", "\n")
src = src.replace("The received levels were $-99$ to\n$-112$ dBFS, below the room's noise, against a loop that passes $-20.4$ dB.",
                  "The received levels were $-99$ to\n$-112$ dBFS, at or below the room's noise, against a loop of $-20.4$ dB at "
                  "full volume (the PipeWire sink stood at 0.40).")


def wrap_paragraphs(text):
    out, block = [], []

    def flush():
        if block:
            t = " ".join(l.strip() for l in block)
            t = re.sub(r"\$[^$]+\$", lambda m: m.group(0).replace(" ", "\x00"), t)
            out.extend(l.replace("\x00", " ") for l in textwrap.wrap(t, 120, break_long_words=False,
                                                                       break_on_hyphens=False))
            block.clear()
    for line in text.split("\n"):
        if line.startswith("#") or line == "":
            flush()
            out.append(line)
        else:
            block.append(line)
    flush()
    return "\n".join(out)


section = wrap_paragraphs(src).rstrip("\n")
(HERE / "section89_8.md").write_text(section + "\n", encoding="utf-8")

p = pathlib.Path("notes/framework/framework_plan.md")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
pairs = [
    ("search (the streams' buffering plus 0.5 s). It finds the pilot on the Response input,",
     "search (the streams' buffering plus 2 s, Section 89.8). It finds the pilot on the Response input,"),
    ("The search spans the streams' buffering plus 0.5 s; with an assumed 0.1 s of buffering,",
     "The search spanned the streams' buffering plus 0.5 s (Section 89.8 widens a pilot's to 2 s and gives the figures\n"
     "that follow for it); with an assumed 0.1 s of buffering,"),
    ("- Not tried live: a sweep with the engine on a device, and the pages in a browser; the Linux build.\n",
     "- Not tried live: a sweep with the engine on a device, and the pages in a browser; the Linux build.\n\n" + section + "\n"),
]
for old, new in pairs:
    if s.count(old) != 1:
        raise SystemExit(f"expected one {old[:70]!r}, found {s.count(old)}")
    s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("Section 89.8 inserted; 89.2 and 89.3 updated")
