"""interfaces.md: Section 8.9, the generator page's preview triggered on the generator's phase (a tone or a periodic
source), with the level trigger kept as a choice and as the fallback; command 77 in the command table; the preview's
settings and state in the message table. Argument: the root of the work tree.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"
b = p.read_bytes()
crlf = b"\r\n" in b
s = b.decode("utf-8").replace("\r\n", "\n")

section = r"""### 8.9 The preview triggered on the generator's phase

The preview's level trigger looks for a crossing on one output; with that output switched off, silent or missing, it
finds none and the trace runs free. The generator knows the phase of what it plays, so the preview can trigger on it
instead, whatever the outputs carry. The level trigger stays, as a choice of its own and as the fallback, for what has
no generator phase: a pass-through or loopback of an input, noise, a sweep.

**The choices.** The preview's Trigger list offers "Free running"; "Output N, rising edge" for each output channel (the
level trigger, as before); "Tone k, phase" for the tones 1 to 4; and "Source n, phase" for each source row of the
generator page whose source keeps a phase, a sine or a waveform (square, triangle, sawtooth). With a phase choice the
field "Trigger phase (degrees)" sets the phase at t = 0: 0 is a sine's rising zero crossing and a waveform's start of
cycle. The phase choices are offered whether or not the tone or source plays; one that does not play falls back.

**The preview's settings.** The `preview` message (Section 8, the message table) takes `trigger`: `free`, `auto` (the
level trigger) or `generator`; with `generator`, `gen_ref` (`tone` or `source`), `gen_number` (0 to 3 for a tone, 0 to 7
for a source slot) and `gen_phase_deg` (0 to 360). `channel` and `level` keep their meaning and are the fallback's.

**The phase reference (code 77).** `GEN_REFERENCE` with `iargs[0]` 0 for a tone or 1 for a source slot and `iargs[1]`
its number returns the output index $n_0$ at which the phase $\phi_0$ holds (`results[0]`), $\phi_0$ in 1/2^64 of a
cycle as its high and low 32 bits (`results[1]`, `results[2]`), and the phase step $s$ per frame (`results[3]`, a
double). It refuses with result code 3 ("no phase: not playing") a tone that does not play and a slot that is empty or
holds a source without a phase. The render thread publishes the sources' references after every batch of commands, as
it does the tones' (`gen_commands.h`).

**The trigger times.** The preview reads the output stream, whose frame indices are the generator's, so the trigger
times are those of the engine's generator trigger with no output-to-input offset (`trig_generator_next`,
`trigger.cpp`): for the chosen phase $\phi$ (in 1/2^64 of a cycle),

$$t_m = n_0 + \frac{(\phi - \phi_0) \bmod 2^{64}}{s} + m \frac{2^{64}}{s}, \qquad m \in \mathbb{Z}.$$

The preview's scope takes the newest $t_m$ with its pre-trigger frames and a full span after it in the stream, starts
the trace at $\lfloor t_m \rfloor + 1 - P$ and gives it $x_0$ to the fraction of a frame, as the level trigger does. No
sample is examined. The gateway asks code 77 when the preview's trigger choice changes, after it sends a tone or source
command, and once a second while the preview shows a phase trigger, and keeps the last answer between.

**The fallback.** When code 77 refuses, or the engine does not answer it, the preview triggers on the rising edge of
output `channel` at `level`, as the level choice does, and says so. The state's `preview` record gains `trigger_used`
(`generator`, `level` or `free`) and `trigger_note`, empty with the trigger chosen and otherwise a sentence such as "Tone
2 does not play: level trigger on output 1." The page shows the note in the preview's status line, whose room is kept.

**Checks.** `preview_check` (gateway): the trigger times from a stand-in reference, the trace's first frame and $x_0$
against the formula, the fallback when code 77 refuses, and the settings' validation. `generator_page_check.js`: the
Trigger list's entries, the phase field shown for a phase choice, the messages sent and the fallback note.

"""

rows = ("| 77 | `GEN_REFERENCE` | none (the engine's output) | `iargs[0]`: 0 a tone, 1 a source slot; `iargs[1]`: its number | "
        "`results[0]`: the output index $n_0$; `results[1]`, `results[2]`: the phase $\\phi_0$'s high and low 32 bits; "
        "`results[3]`: the phase step per frame | A tone's or periodic source's phase reference, for the preview's "
        "phase trigger (Section 8.9); result code 3 when it does not play or keeps no phase |\n")

edits = [
    ("\n## 9. Colours and fonts of the page\n", "\n" + section.rstrip("\n") + "\n\n## 9. Colours and fonts of the page\n"),
    ("| 99 | `SHUTDOWN` |", rows + "| 99 | `SHUTDOWN` |"),
    ("`trigger` (`auto`: a rising edge through `level` on output `channel`, free-running after a third of a second without "
     "one; `free`: the newest span), `channel` (output channel from 0), `level` (FS, −1 to 1),",
     "`trigger` (`auto`: a rising edge through `level` on output `channel`, free-running after a third of a second without "
     "one; `generator`: the phase of a tone or source, Section 8.9, with `gen_ref`, `gen_number` and `gen_phase_deg`; "
     "`free`: the newest span), `channel` (output channel from 0), `level` (FS, −1 to 1),"),
]
for old, new in edits:
    if s.count(old) != 1:
        sys.exit("passage not found once: " + old[:80])
    s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("interfaces.md: Section 8.9, code 77, the preview's settings")
