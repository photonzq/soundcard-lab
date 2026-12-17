"""The notes of the FRA's delay alignment: framework_plan.md's Section 89 (section89.md, beside this script) after
Section 88, a closing paragraph of Section 24.6's "When the pilot is not found", and interfaces.md's Section 13.5
(section13_5.md) before Section 14, with code 79's row in Section 13's table and a sentence in its single-channel
bullet. Run from the repository's root."""
import pathlib

HERE = pathlib.Path(__file__).resolve().parent


def edit(path, pairs):
    p = pathlib.Path(path)
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{path}: expected one {old[:70]!r}, found {n}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(path, len(pairs), "edits")


section89 = (HERE / "section89.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")
section13_5 = (HERE / "section13_5.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")

CHOICE_24_6 = """3. **A delay entered by hand.** In frames, for the cases where the user knows the path, used in place of the pilot.

**The choice (built, Section 89).** The user chose a form of case 1: an Align delay button, which measures the offset
with a pilot of a length of its own at the drive level, and stepped runs with one input that use the offset kept and play
no pilot, or, with none kept, align on their own pilot and keep what they find. The offset is dropped only when a stream
reopens, and a reference input leaves everything as it was. Two statements above no longer hold. A pilot now counts as
found at $q \\geq 6/\\sqrt{N}$ for a pilot of $N$ frames, not at 0.02: the 0.02 was no test of significance, since
unrelated noise reaches it with a 0.35 s pilot at 48 kHz (Section 89.3, Eq. 330). And the 3 dB per doubling of the
pilot in case 2 holds against $6/\\sqrt{N}$ only: the coefficient $\\sqrt{s/(1+s)}$ does not grow with the pilot's
length, so against the fixed 0.02 a longer pilot reached no weaker path.
"""

plan = pathlib.Path("notes/framework/framework_plan.md")
edit(plan, [
    ("3. **A delay entered by hand.** In frames, for the cases where the user knows the path, used in place of the pilot.\n",
     CHOICE_24_6),
    ("  back, and its CSV; a normalized run without them refused. All 27 Node page checks pass.\n"
     "- Not tried live: a run against a gateway and an engine, and the page in a browser.\n",
     "  back, and its CSV; a normalized run without them refused. All 27 Node page checks pass.\n"
     "- Not tried live: a run against a gateway and an engine, and the page in a browser.\n\n" + section89 + "\n"),
])
edit("notes/framework/interfaces.md", [
    ("  parabola supplies the fallback. Normalization, enabled by default,",
     "  parabola supplies the fallback. A delay kept for the streams open now (Section 13.5) stands in for the pilot.\n"
     "  Normalization, enabled by default,"),
    ("\n## 14. Requests from the front end to the engine: averaging and the cross-spectrum",
     "\n" + section13_5 + "\n\n## 14. Requests from the front end to the engine: averaging and the cross-spectrum"),
])
# code 79's row after code 73's in Section 13's table
p = pathlib.Path("notes/framework/interfaces.md")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
a = s.index("\n| 73, impulse response |")
b = s.index("\n", a + 1)
row = ("\n| 79, delay alignment | Reads, measures or forgets the delay kept for stepped runs with one input "
       "(Section 13.5). |")
if "| 79, delay alignment |" in s:
    raise SystemExit("code 79's row is there already")
s = s[:b] + row + s[b:]
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("interfaces.md: code 79's row")
