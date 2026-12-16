"""Notes for the scope's persistence count of the traces held: framework_plan.md gains Section 81 (Eq. 303, Table 182)
at its end, and interfaces.md's heading bullet (Section 8.3), results version row, Section 24.4's frames_held row,
Section 24.5's bit 19 and Section 33.5's layout version follow. Each replacement must match exactly once; the plan's
section is appended only if no Section 81 exists. Argument: the repository root.

    python scope_persist_held_notes.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()


def load(rel):
    p = ROOT / rel
    raw = p.read_bytes()
    return p, b"\r\n" in raw, raw.decode("utf-8").replace("\r\n", "\n")


def save(p, crlf, s):
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


def edit(rel, pairs):
    p, crlf, s = load(rel)
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: expected one match, found {n}: {old[:80]!r}")
        s = s.replace(old, new)
    save(p, crlf, s)
    print(f"{rel}: {len(pairs)} edits")


edit("notes/framework/interfaces.md", [
    ("""  room, its text as title; while persistence is on, its count stands in a box of its own ("persistence of 1234 traces",
  "-" before the first picture).""",
     """  room, its text as title; while persistence is on, its count stands in a box of its own ("persistence of 1234 traces",
  "-" before the first picture): the traces the picture holds (Section 24.5), which rises as traces come and stays
  level once new traces replace old ones, or, from a gateway without that count, the traces counted since the last
  clear."""),
    ("""version 8 added `PersistResultInfo`'s `frames_held`, Sections 24.4 and 33.5). The current version is 8 |""",
     """version 8 added `PersistResultInfo`'s `frames_held`, Sections 24.4 and 33.5; version 9 fills it in the scope's pictures too, the traces the picture holds, Section 24.4 and plan Section 81). The current version is 9 |"""),
    ("""| 224 | `frames_held` | 64-bit unsigned | The X-Y picture's frames held (Section 33.5): those of the last $L$ seconds by frame number, the frames lost at a break left out, or every frame since the last clear with an infinite length; 0 in the scope's pictures |""",
     """| 224 | `frames_held` | 64-bit unsigned | What the picture holds (`persist_held`). The scope's traces (layout version 9, plan Section 81): the last $L$ of them with a length in traces, those triggered within the last $L$ seconds of capture with a length in seconds, every trace since the last clear with an infinite length. The X-Y picture's frames (Section 33.5): those of the last $L$ seconds by frame number, the frames lost at a break left out, or every frame since the last clear with an infinite length |"""),
    ("""When the header's `flags` has bit 19 (524288) set, which the gateway does on the X-Y pictures of kind 9 alone
(Section 33.5), 8 bytes more follow those of bit 17: the frames the picture holds (the slot's `frames_held`) as a
64-bit float at offset 88, and the bytes then start at offset 96.""",
     """When the header's `flags` has bit 19 (524288) set, which the gateway does on every persistence picture, the scope's
of kind 7 and the X-Y pictures of kind 9 (Section 33.5), 8 bytes more follow those of bit 17: what the picture holds
(the slot's `frames_held`: the scope's traces, plan Section 81; the X-Y picture's frames) as a 64-bit float at offset
88, and the bytes then start at offset 96."""),
    ("""`frames_held` (layout version 8) the frames the picture holds, and `skipped` and `dropped` 0.""",
     """`frames_held` (layout version 8 and later) the frames the picture holds, and `skipped` and `dropped` 0."""),
])

SECTION = r"""

## 81. The scope's persistence count gives the traces its picture holds

The scope's heading said "persistence of N traces" with N the traces counted since the last clear (the persistence
slot's `records`), a number that grows for as long as the persistence runs, while the picture fades every trace to
1/255 of a fresh one over the length $L$ (interfaces.md, Section 24.2). With a length of 32 traces and a scope taking
20 traces a second, the heading read $60 \times 20 = 1200$ after a minute for a picture drawn from the last 32. The
user asked that the count rise as traces come and stay level once new traces replace old ones. The X-Y window had the
same fault and the same correction (Section 76.9); this section gives the scope's version and where it is computed.

### 81.1 The count is the traces within the length

A trace of age $a$ weighs $e^{-\lambda a}$ in the picture, with $\lambda = \ln 255 / L$ per trace or per second of
capture (interfaces.md, Section 24.2), so a trace of age $L$ weighs $e^{-\ln 255} = 1/255$ of a fresh one. The count
is the traces younger than that:

$$
N_\mathrm{held} =
\begin{cases}
\min\left(N_\mathrm{rec},\; \mathrm{round}(L)\right) & \text{a length in traces} \\
\#\left\{k : u_k > \max(t,\, u_\mathrm{last}) - L\right\} & \text{a length in seconds} \\
N_\mathrm{rec} & \text{an infinite length}
\end{cases}
\tag{303}
$$

where $N_\mathrm{rec}$ is the number of traces counted since the last clear, $u_k$ the trigger time of trace $k$ in
seconds of capture, $u_\mathrm{last}$ the latest of them, $t$ the capture time at which the picture is published and
$L$ the length (traces or seconds). With a length of 32 traces the count rises 1, 2, 3, ... and stays at
$\min(N_\mathrm{rec}, 32) = 32$ from the 32nd trace on. With a length in seconds it levels at the trace rate times
the length: at 100 traces a second and 2 s, $100 \times 2 = 200$. With an infinite length nothing fades and the count
keeps rising, as before.

The count is a convention, the one of the X-Y window, and not the traces that still show. The bytes are
$255\sqrt{s}$ for a pixel's share $s$ of the channel's brightest (persistence.h, `persist_encode`), so a pixel that
only a trace of age $L$ lit, in a channel whose brightest pixel a fresh trace lit, reads
$255\sqrt{1/255} = \sqrt{255} = 15.97$, byte 16, still faintly visible; the count leaves such traces out, as the
length's definition does.

### 81.2 The engine counts it from the trigger times

The page cannot count the traces of the last $L$ seconds: it receives pictures, not trigger times. The engine keeps
them (`engine/src/persistence.h` and `persistence.cpp`, `persist_held`). With a length in traces it needs nothing
beyond the count of traces and the length; with an infinite length the count of traces is the answer. With a length
in seconds on the scope, `persist_set` allocates a ring of 16 384 trigger times (128 kB); each trace counted adds its
time and drops the times at or before its own time less $L$, and `persist_held` finds the first time after
$\max(t, u_\mathrm{last}) - L$ by bisection, the times being in increasing order. The ring is large enough for every
setting the page offers: its shortest span, 1 ms, gives at most 1000 traces a second, since the traces of the
persistence never overlap, and its longest length, 10 s, at most $1000 \times 10 = 10\,000$ traces within one
length. The engine accepts spans down to 2 frames, which at 48 kHz allows $48\,000/2 = 24\,000$ traces a second;
when more traces than the ring holds fall within one length, the oldest times are overwritten, and the count adds the
traces before the oldest time kept at the rate of those the ring holds,
$(u_\mathrm{old} - u_\mathrm{lo})(n - 1)/(u_\mathrm{last} - u_\mathrm{old})$, with $n$ the times kept, $u_\mathrm{old}$
the oldest of them and $u_\mathrm{lo} = \max(t, u_\mathrm{last}) - L$.

The live processor publishes the count with every picture as `PersistResultInfo.frames_held` at byte 224 of the
persistence slot's buffer header, the field the X-Y picture already filled (results layout version 9; the engine and
the gateway are rebuilt together, since a gateway of version 8 does not open the results of an engine of version 9,
nor the reverse). The gateway sets bit 19 on every persistence picture, the scope's of kind 7 as well as the X-Y
window's of kind 9, with the count as a 64-bit float after the rows touched, and the page's heading shows it; from a
gateway without bit 19 the heading shows the traces counted, as before (interfaces.md, Sections 8.3, 24.4 and 24.5).

While no trace comes, as with a normal trigger and no signal, the engine publishes no picture (a picture that only
fades goes out only when traces were counted; interfaces.md, Section 24.5), so the heading keeps the count of the
latest picture while the page dims the picture itself.

### 81.3 Checks

*Table 182. The checks of the traces held, Eq. (303). All passed.*

| Check | Case | Result |
|---|---|---|
| `engine/diagnostics/dsp_checks.cpp`, `check_persist_held` | A length of 8 traces: before any trace, after 5, after 20 | 0, 5, 8 held (20 counted) |
| | A clear | 0 |
| | A length of 2 s, traces 0.15 s apart: 7 traces in 0.9 s | 7, all of them |
| | 20 traces in 2.85 s | 14, those after 0.85 s |
| | 1.5 s and 3 s after the latest trace | 4; 0 |
| | A time before the latest trace | 14, counted from the latest trace |
| | 36 000 traces of 2 frames every 4 frames (12 000 a second) for 3 s, more within 2 s than the ring holds | 24 000 within one trace |
| | An infinite length, 20 traces | 20 |
| `engine/diagnostics/core_checks.cpp`, `check_live_persist` | The live processor's picture of 1 s of a 1 kHz tone, infinite length | 333 held, as counted |
| `frontend/checks/page_logic_check.js` | A picture of kind 7 without bit 19; with bit 19, 32 held of 400 counted | "persistence of 321 traces"; "persistence of 32 traces", the bytes read from offset 96 |
| `engine/diagnostics`, the other programs; `frontend/checks/layout_check.py` | The engine of layout version 9 | All pass; 253 comparisons of the structures with `frontend/scm_client/layout.py`, 0 problems |
| `gateway/checks`, 29 programs (all but `engine_link_check`, which opens the running engine's directory) | The gateway with bit 19 on kind 7 | All pass, `main_check` 957 checks |

The count was not watched on a live run: a live check would play nothing but would start an engine and a gateway on
the sound card, and none was asked for.
"""

p, crlf, s = load("notes/framework/framework_plan.md")
if "\n## 81. " in s:
    raise SystemExit("framework_plan.md already has a Section 81: renumber first")
s = s.rstrip("\n") + SECTION
save(p, crlf, s)
print("notes/framework/framework_plan.md: Section 81 appended")
