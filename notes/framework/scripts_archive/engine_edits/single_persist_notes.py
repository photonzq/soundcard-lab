"""Notes and page texts for single traces building up in the scope's persistence picture: framework_plan.md gains
Section 81.4 (Table 183) after Section 81.3; interfaces.md Sections 24.3 and 24.5 follow; the main page's persistence
information text and the Single trace button's hover text say that Single trace, Run and Stop leave the picture. Each
replacement must match exactly once. Argument: the repository root.

    python single_persist_notes.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: expected one match, found {n}: {old[:80]!r}")
        s = s.replace(old, new)
    if crlf:
        s = s.replace("\n", "\r\n")
    p.write_bytes(s.encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


edit("frontend/web/index.html", [
    ("""A change of a scope setting, of the vertical range or of the plot's size starts the picture again, as does Clear. The picture needs the engine.""",
     """A change of a scope setting, of the vertical range or of the plot's size starts the picture again, as does Clear; Single trace, Run and Stop do not, so that single traces build up one by one (with a length in seconds they still fade in that time). The picture needs the engine."""),
    ("""title="Takes one triggered trace and stops; with a number of triggers averaged, collects them all and stops">Single trace</button>""",
     """title="Takes one triggered trace and stops; with a number of triggers averaged, collects them all and stops; with persistence on, the trace is added to the picture">Single trace</button>"""),
])

edit("notes/framework/interfaces.md", [
    ("""A scope setting (code 30) with another span or trigger position clears the picture, since its columns would mean other
times; other scope settings keep it.""",
     """A scope setting (code 30) with another span or trigger position clears the picture, since its columns would mean other
times; other scope settings keep it, also when the scope was switched off (code 32) before them (plan Section 81.4)."""),
    ("""The gateway sends the settings again after every scope setting it sends, so that a new trigger, span or mode starts
the picture again as on an oscilloscope, and to every engine it finds, off as well, since an engine keeps its last
setting from an earlier gateway.""",
     """The gateway sends the settings again after a scope setting that differs from the one the picture was started under
(the trigger, span, position or trigger mode chosen; not Single's arming, nor the points asked for), so that a new
trigger, span or mode starts the picture again as on an oscilloscope, while Single trace, Run and Stop alone leave it
and single traces build up one by one (plan Section 81.4); and to every engine it finds, off as well, since an engine
keeps its last setting from an earlier gateway."""),
])

SECTION = r"""### 81.4 Single traces build up in the picture

The user asked that, with persistence on, the single traces taken by hand go into the picture one by one. They did
not: the gateway sent the persistence settings again after every scope message it acted on (interfaces.md, Section
24.5), Single trace included, and the engine starts the picture again at every persistence setting, so each single
trace began a fresh picture that held that trace alone. After Stop scope the engine also started the picture again at
the next Single trace or Run, since it kept the picture across scope settings only while its scope was on.

The user decided that only a changed setting starts the picture again: a new trigger (type, level, slope, channel,
holdoff, hysteresis, window, pulse widths, generator tone and phase), span, trigger position or trigger mode, as
before, and Clear persistence; Single trace, Run and Stop alone leave it. The gateway keeps the scope settings the
picture was started under (`main_scope_settings_key`: command 30's arguments for the trigger mode chosen, not Single's
arming, and without the points asked for, which follow the plot's width but not the picture) and sends the
persistence settings again only when they differ; an engine just found gets them with the scope's, as before. The
engine keeps the picture when a scope it had switched off (code 32) is set again with the same span and trigger
position. With a length of 8 traces, eight single traces fill the picture one by one and the heading's count
(Section 81.1) reads 1, 2, ..., 8; from the ninth on it stays at 8, the oldest of them faded to 1/255.

With a length in seconds the picture fades in capture time also while the scope waits between single traces, the
user's choice: a single trace has faded to 1/255 of a fresh one after $L$ seconds, and the page shows it dark after
$2.25\,L$ (interfaces.md, Section 24.5), 4.5 s for 2 s, so single traces further apart than $L$ do not build up. A
length in traces or Infinite collects them.

*Table 183. The checks of single traces building up. All passed.*

| Check | Case | Result |
|---|---|---|
| `gateway/checks/main_check.cpp` | The settings the picture is started under: other points asked for; Single's arming | The same settings |
| | Another trigger level; another trigger mode; another trigger position | Other settings, each |
| `engine/diagnostics/core_checks.cpp`, `check_live_persist` | The scope switched off, then set again in single mode with the same span and position | The 333 traces kept |
| `frontend/checks/page_logic_check.js`, `info_icons_check.js` | The persistence's information text and the Single trace button's hover text | Pass |
| `engine/diagnostics`, all programs; `gateway/checks`, 29 programs (all but `engine_link_check`) | The engine and the gateway with these changes | All pass, `main_check` 962 checks |

Single traces were not taken on a live run: that needs the engine and the gateway on the sound card, which was not
asked for.
"""

p = ROOT / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
if "### 81.4 " in s:
    raise SystemExit("framework_plan.md already has a Section 81.4")
start = s.index("### 81.3 Checks")
nxt = s.find("\n## ", start)
end = len(s) if nxt < 0 else nxt + 1
part = s[start:end].rstrip("\n") + "\n\n" + SECTION
s = s[:start] + part + ("\n" + s[end:] if end < len(s) else "")
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("notes/framework/framework_plan.md: Section 81.4 added after 81.3")
