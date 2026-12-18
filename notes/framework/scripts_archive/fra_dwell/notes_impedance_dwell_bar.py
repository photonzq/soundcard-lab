"""The notes of the dwell on the Impedance page's result bar (the user: "Add it to the result bar"):
- impedance_plan.md: Section 9.8 before Section 10, and 9.7's sentence on the page showing no dwell now pointing to it;
- interfaces.md: impedance_result's dwell_ms and dwell_max_ms (Section 8's table), and Section 13.1's sweeps bullet.
Usage: python notes_impedance_dwell_bar.py <repository root> <impedance_check count> <page checks count>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
IMP_COUNT, PAGE_COUNT = sys.argv[2], sys.argv[3]


def load(rel):
    raw = (root / rel).read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    return raw.decode("utf-8").replace("\r\n", "\n"), crlf


def save(rel, s, crlf):
    (root / rel).write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(rel, "written;", "CRLF" if crlf else "LF")


def once(s, old, new):
    if s.count(old) != 1:
        raise SystemExit(f"{s.count(old)} occurrences of {old[:70]!r}")
    return s.replace(old, new)


def words(text):
    out, cur = [], None
    for w in text.split():
        cur = w if cur is None else cur + " " + w
        if cur.count("$") % 2 == 0 and cur.count("`") % 2 == 0:
            out.append(cur)
            cur = None
    if cur is not None:
        out.append(cur)
    return out


def wrap(text, indent, width=120):
    lines, line = [], indent
    for w in words(text):
        candidate = (line + " " + w) if line.strip() else line + w
        if len(candidate) > width and line.strip():
            lines.append(line)
            line = indent + w
        else:
            line = candidate
    lines.append(line)
    return "\n".join(lines)


def rewrap_from(s, line_anchor, indent):
    i = s.index(line_anchor)
    start = s.rfind("\n", 0, i) + 1
    end = min(e for e in (s.find("\n\n", i), s.find("\n- ", i)) if e != -1)
    return s[:start] + wrap(s[start:end], indent) + s[end:]


SECTION = """### 9.8 The result bar gives the dwell

With the dwell worked out for each point (Section 9.7), the points of one sweep may dwell differently, and the FRA
page's result line says how long ("240 ms/point", or "240–1600 ms/point" where the dwells differ). The user asked for
the same on this page's result bar.

**What the bar says.** After the run, the bar gives the dwell as the FRA page does: one value where every point dwelt
the same to the millisecond, and the shortest and the longest joined by an en dash where they differ. For the default
sweep of Section 9.7 it reads "Run 12 at 14:05:31 · 240–800 ms/point · series mode · R 100.0 Ω · corrected with thru,
open, short", and while that sweep measures "Run 12 · 240–800 ms/point · measuring: 5 of 31 points · …". The range is
the whole run's from its first point on, since the engine works out every step's dwell before the run starts. The bar
is one line cut with an ellipsis, with its full text in its title, so the longer text moves nothing. A sweep whose dwell
is not known gives none; every sweep measured now has it.

**How it gets there.** The gateway's FRA part passes the result's shortest and longest point's dwell, as it sends them
in `fra_result`, to the impedance service with each partial and complete result of a run this page started
(`impedance_on_fra_partial`, `impedance_on_fra_result` in `gateway/src/impedance.cpp`). The device's sweep keeps them
with its points, and `impedance_result` carries them as `dwell_ms` and `dwell_max_ms` (interfaces.md, Section 8). The
page writes them with `dwellText` in `frontend/web/impedance.js`, by the FRA page's rule. The CSV's header and the
saved sets do not carry the dwell.

**What was checked.**

- **The gateway.** Part 7 of `gateway/checks/impedance_check.cpp`: the first sweep, stored without a dwell, has neither
  `dwell_ms` nor `dwell_max_ms`; the device run's partial result gives 240 and 800 ms; the complete result, stored,
  gives 240 and 800 ms. All @IMP@ checks pass.
- **The page.** `impedance_page_check.js`: a sweep without `dwell_ms` shows no dwell; with 240 and 800 ms the bar reads
  "Run 10 · 240–800 ms/point · measuring: 2 of 31 points" while it measures, and "Run 10 at hh:mm:ss · 240–800 ms/point
  · series mode · …" once complete; with 240 and 240.2 ms it reads "240 ms/point". The checks that follow find the bar
  as before. All @PAGE@ page checks pass.
- **The build.** `build.ps1 -Checks -RunChecks`: every engine diagnostic, gateway check program and page check passes,
  with no compiler warning.
- **Not tried live:** a sweep on the real page.

"""
SECTION = SECTION.replace("@IMP@", IMP_COUNT).replace("@PAGE@", PAGE_COUNT)

s, crlf = load("notes/framework/impedance_plan.md")
if "### 9.8" in s:
    raise SystemExit("impedance_plan.md has a Section 9.8 already")
s = once(s, """so nothing there assumed one dwell per run. The page shows no dwell: its result bar gives the run, the points and the
time, and the Sweep panel's message the steps ("Measuring the device: 31 steps."). The FRA page's result line, by
contrast, gives "240 ms/point", or the range where the dwells differ.""",
         """so nothing there assumed one dwell per run. The page's result bar gives the dwell after the run, as the FRA page's
result line does (Section 9.8).""")
s = once(s, "## 10. Decisions\n", SECTION + "## 10. Decisions\n")
save("notes/framework/impedance_plan.md", s, crlf)

s, crlf = load("notes/framework/interfaces.md")
s = once(s, "the `impedance` view; while the device's sweep measures, after each partial stepped result, with `partial`: true "
            "and the points so far, stored nowhere (impedance_plan.md, Section 9.6) | `run`, `measured_at`, `mode`,",
         "the `impedance` view; while the device's sweep measures, after each partial stepped result, with `partial`: true "
         "and the points so far, stored nowhere (impedance_plan.md, Section 9.6) | `run`, `measured_at`, `dwell_ms` and "
         "`dwell_max_ms` (the run's shortest and longest point's dwell as `fra_result` gives them, for the result bar; "
         "left out when not known; impedance_plan.md, Section 9.8), `mode`,")
s = once(s, "impedance_plan.md, Section 9.7). The gateway polls",
         "impedance_plan.md, Section 9.7); the result bar gives it after the run (impedance_plan.md, Section 9.8). The "
         "gateway polls")
s = rewrap_from(s, "the result bar gives it after the run (impedance_plan.md, Section 9.8)", "  ")
save("notes/framework/interfaces.md", s, crlf)
