"""Plan Section 89.9 (section89_9.md, beside this script) after Section 89.8: the pilot's search beyond the buffering an
engine start option, --pilot-search-s, 0.5 s by default. Sections 89.2 and 89.3 give the search as the buffering plus
0.5 s again, with the option; Section 89.8's paragraph on the widening says the constant became the option. Each
paragraph changed is rewrapped at 120 columns with inline mathematics kept whole. Run from the repository's root."""
import pathlib
import re
import textwrap

HERE = pathlib.Path(__file__).resolve().parent
section = (HERE / "section89_9.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")
for n, line in enumerate(section.split("\n"), 1):
    if len(line) > 120:
        raise SystemExit(f"section89_9.md line {n} is {len(line)} characters")


def rewrap(par):
    t = " ".join(l.strip() for l in par.split("\n"))
    t = re.sub(r"\$[^$]+\$", lambda m: m.group(0).replace(" ", "\x00"), t)
    return "\n".join(l.replace("\x00", " ") for l in textwrap.wrap(t, 120, break_long_words=False,
                                                                     break_on_hyphens=False))


def replace_in_paragraph(s, old, new):
    if s.count(old) != 1:
        raise SystemExit(f"expected one {old[:70]!r}, found {s.count(old)}")
    i = s.index(old)
    a = s.rfind("\n\n", 0, i) + 2
    b = s.find("\n\n", i)
    par = s[a:b].replace(old, new)
    if par.lstrip().startswith(("#", "$$", "|", "- ")):
        raise SystemExit("not a prose paragraph")
    return s[:a] + rewrap(par) + s[b:]


p = pathlib.Path("notes/framework/framework_plan.md")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
if "### 89.9 " in s:
    raise SystemExit("Section 89.9 is there already")
s = replace_in_paragraph(
    s, "search (the streams' buffering plus 2 s, Section 89.8).",
    "search (the streams' buffering plus 0.5 s, or more with the engine's start option `--pilot-search-s`, "
    "Section 89.9).")
s = replace_in_paragraph(
    s, "The search spanned the streams' buffering plus 0.5 s (Section 89.8 widens a pilot's to 2 s and gives the figures\n"
       "that follow for it);",
    "The search spans the streams' buffering plus 0.5 s by default (Section 89.9 gives the figures for a longer one, "
    "which the engine's `--pilot-search-s` sets);")
s = replace_in_paragraph(
    s, "over less than the engine's search (`fra_pilot_search` and `kFraPilotSearchExtraSeconds` in "
       "`engine/src/fra_run.h`).",
    "over less than the engine's search (`fra_pilot_search` in `engine/src/fra_run.h`, then with a constant 1.5 s, "
    "which Section 89.9 made the engine's start option `--pilot-search-s`, 0.5 s by default).")
anchor = "\n## 90. The dwell worked out for each point"
if s.count(anchor) != 1:
    raise SystemExit("Section 90's heading not found once")
s = s.replace(anchor, "\n" + section + "\n" + anchor)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("Section 89.9 inserted; 89.2, 89.3 and 89.8 updated")
