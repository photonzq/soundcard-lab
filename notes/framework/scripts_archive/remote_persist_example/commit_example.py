"""The REST front end's third example program, frontend/examples/rest_persist_example.py (the scope's persistence
picture taken, decoded and drawn with axes; the user's first way of plan Section 50.13), and its notes: plan Section
50.13 (the decision, what the example does and how it was checked) and Table 303, interfaces.md Section 39 (its
introduction, 39.5's decoding of a picture, 39.7), the examples' README, the package checks' lists of examples and the
archive index. Commits HEAD's blobs of the shared files plus these edits, and this work's own files from their working
files, through the procedure of ../remote_fra_example/commit_example.py (a temporary index, update-ref guarded by the
old HEAD). Run from the repository's root:

    python commit_example.py <commit message file> <own path> ...
"""
import importlib.util
import os

PLAN_DECIDED = r"""**A suggestion.** The first way costs least and gives the persistence and the X-Y picture with proper axes; the
second adds a picture for callers without numpy; the third is the only one that gives exactly what a page shows, and
only while a page is open. The user chooses which, if any, to build.

**Decided: the first way, an example that reads the persistence.** The user chose a Python example and found it
enough. `frontend/examples/rest_persist_example.py` plays a tone (or none, `--no-tone`), reads the scope's traces of
half a second and takes the level range as 1.25 times their largest sample, rounded up to 1, 2 or 5 times a power of
ten (or `--range`), switches the persistence on at 800 by 400 pixels with a `seq` of its own between $2^{30}$ and
$2^{31}$, which no page's count reaches, and lets the engine count traces for 2 s. It then decodes the newest picture
of its settings and draws it on axes of time from the trigger and level in full scale, each channel in its colour
with the opacity $b/255$ over white, channel after channel, as the main page draws it. At its end, also after an
error, it switches the tone and the persistence off and asks for no views. The scope's span, trigger and mode stay as
they are set. interfaces.md, Section 39.5 gives the decoding in a few lines of Python.

The stand-in check (`scripts_archive/remote_persist_example/standin_check.py`, 38 checks, all passed) decodes a
picture coded as the gateway codes it, with every combination of the flag bits 16 to 19, byte for byte, refuses a
damaged coding, and runs the example three times: a run whose range comes from the larger of two scope traces, a
given range with no tone, and a run in which no picture of its settings comes (exit 1, with the reason). Each run ends
with the tone off where one was played, the persistence off and no views. `frontend/checks/remote_live_check.py`
runs the example against an engine and a gateway and finds the persistence off after it; all its checks passed. The
laptop's microphone did not pick up the tone in these runs (the spectrum's strongest bin lay next to 60 Hz, at
58.6 Hz or 64.5 Hz with bins 5.86 Hz wide, at $-45$ to $-47$ dBFS), so the pictures were of the room's noise and
hum: 32 traces held of 127 to 129 counted, over
$\pm 0.02$ FS. With the range from one trace, as first built, some traces ran past the top and bottom of the picture,
since one trace can miss the swing of a signal that wanders; with the range from half a second of traces, every trace
lay inside it.
"""

EDITS = {
    "notes/framework/framework_plan.md": [
        ("""**A suggestion.** The first way costs least and gives the persistence and the X-Y picture with proper axes; the
second adds a picture for callers without numpy; the third is the only one that gives exactly what a page shows, and
only while a page is open. The user chooses which, if any, to build.
""", PLAN_DECIDED),
        ("""| `rest_fra_example.py` | A stepped-sine FRA run over the REST routes, started with `wait=` and drawn in gain and phase (Section 50.11) | |
""",
         """| `rest_fra_example.py` | A stepped-sine FRA run over the REST routes, started with `wait=` and drawn in gain and phase (Section 50.11) | |
| `rest_persist_example.py` | The scope's persistence picture over the REST routes, decoded and drawn with axes (Section 50.13) | |
"""),
    ],
    "notes/framework/interfaces.md": [
        ("""once share it. Any language with an HTTP client can use the routes. Two complete programs in Python come with the
program: `frontend/examples/rest_example.py` sets a tone and reads a fresh spectrum and the scope as binary frames,
and `frontend/examples/rest_fra_example.py` runs a stepped-sine FRA with `wait=` and draws its result.
""",
         """once share it. Any language with an HTTP client can use the routes. Three complete programs in Python come with the
program: `frontend/examples/rest_example.py` sets a tone and reads a fresh spectrum and the scope as binary frames,
`frontend/examples/rest_fra_example.py` runs a stepped-sine FRA with `wait=` and draws its result, and
`frontend/examples/rest_persist_example.py` takes the scope's persistence picture, decodes it and draws it with axes.
"""),
        ("""The example program leaves out the frames beyond the scope's span, draws its pairs as a band and the spectrum on a
logarithmic frequency axis.
""",
         r"""The example program leaves out the frames beyond the scope's span, draws its pairs as a band and the spectrum on a
logarithmic frequency axis.

**A persistence picture.** The scope's persistence (kind 7, Section 24.5) and the X-Y picture (kind 9, Section 33.5)
come as pictures, a byte per pixel and channel. A program asks for the view `persist`, switches the persistence on
with a `persist` message of its own size, level ranges and `seq` (Section 24.5), and follows `traces/persist` until a
picture carries that `seq`. The settings are the instrument's: a main page that is open draws no persistence while a
program's settings are in force, until it sends its own again, and the persistence stays on after the program until
`{"type": "persist", "on": false}` switches it off. After the header come the picture's fields (Section 24.5); the
bytes after them are inflated when flag bit 18 is set and their zero runs expanded when bit 16 is set:

```python
import struct
import zlib
import numpy as np

def leb128(b, i):  # an unsigned LEB128 number at b[i]: (the number, the index after it)
    v = shift = 0
    while True:
        v |= (b[i] & 127) << shift
        shift += 7
        i += 1
        if not b[i - 1] & 128:
            return v, i

kind, channels, points, flags, x0, dx = struct.unpack_from("<IIIIdd", frame, 0)
width, height, generation, settings = struct.unpack_from("<IIII", frame, 32)
counted, seq = struct.unpack_from("<dd", frame, 48)
at = 64 + (24 if flags & 1 << 17 else 0) + (8 if flags & 1 << 19 else 0)  # the fade and rows; what it holds
body = frame[at:]
if flags & 1 << 18:
    body = zlib.decompress(body)
n = channels * width * height
if flags & 1 << 16:  # tokens of zeros and of literal bytes, each followed by its literal bytes
    out, i, o = bytearray(n), 0, 0
    while i < len(body):
        zeros, i = leb128(body, i)
        literal, i = leb128(body, i)
        o += zeros
        out[o:o + literal] = body[i:i + literal]
        o += literal
        i += literal
    body = bytes(out)
pictures = np.frombuffer(body[:n], dtype=np.uint8).reshape(channels, height, width)
```

A byte is $b = 255\sqrt{h/h_\mathrm{max}}$ of its pixel's hits $h$ (Section 24.2), at fade 1: the picture as published
shows $\mathrm{round}(b\sqrt{F})$, the fade $F$ being the 64-bit float at byte 64 when bit 17 is set. Channel $c$'s
picture spans the time from $x_0$ to $x_0 + W\,dx$ from the trigger, in seconds, and the level range the program set,
row 0 at its top. `frontend/examples/rest_persist_example.py` decodes the picture so and draws it as the main page
draws it in its channel colours.
"""),
        ("""`Origin`, and the two example programs run once each, the FRA example's run counting as passing when it
completes or ends without a result.""",
         """`Origin`, and the three example programs run once each, the FRA example's run counting as passing when it
completes or ends without a result, and the persistence off again after the persistence example."""),
    ],
    "frontend/examples/README.txt": [
        ("""    output to an input is not. The program must be running.

The two REST examples ask the gateway for no views when they end, also after an error: the views of a program's page
last after the program has ended, and with them the work the gateway does for them, the meters above all.
""",
         """    output to an input is not. The program must be running.

rest_persist_example.py
    Takes the scope's persistence picture over the REST routes: plays a tone, switches the persistence on at a size
    of its own, lets the engine count traces for a few seconds, decodes the picture and plots it with axes of time
    and level. The scope's span and trigger stay as they are set. The program must be running.

The REST examples ask the gateway for no views when they end, also after an error: the views of a program's page
last after the program has ended, and with them the work the gateway does for them, the meters above all. The
persistence example also switches the persistence off; a main page that is open shows its persistence again once it
sends its own settings (a change of its plot's size or range, or Clear persistence).
"""),
    ],
    "packaging/package_check_windows.py": [
        ("""                "examples/fra_script_lti.py", "examples/fra_loopback_e2x2.py", "examples/rest_fra_example.py",
""",
         """                "examples/fra_script_lti.py", "examples/fra_loopback_e2x2.py", "examples/rest_fra_example.py",
                "examples/rest_persist_example.py",
"""),
    ],
    "packaging/package_check_linux.py": [
        ("""                "examples/fra_script_lti.py", "examples/fra_loopback_e2x2.py", "examples/rest_fra_example.py",
""",
         """                "examples/fra_script_lti.py", "examples/fra_loopback_e2x2.py", "examples/rest_fra_example.py",
                "examples/rest_persist_example.py",
"""),
    ],
    "notes/framework/scripts_archive/README.md": [
        ("""through `../remote_fra_example/commit_example.py`'s procedure. Run from the repository's root. | Historical |
""",
         """through `../remote_fra_example/commit_example.py`'s procedure. Run from the repository's root. | Historical |
| `remote_persist_example/` | The REST front end's third example program, `frontend/examples/rest_persist_example.py` (plan Section 50.13, the user's first way): `standin_check.py` runs it against a stand-in for the three routes with pictures coded as the gateway codes them (zero runs, deflate, flag bits 16 to 19), checks its decoding byte for byte and its closing messages; `doc_snippet_check.py` runs the decoding snippet of interfaces.md Section 39.5 on such pictures; `commit_example.py` commits it with its notes (plan Section 50.13 and Table 303, interfaces.md Section 39, the examples' README, the package checks' lists, this index) from HEAD's blobs. Run from the repository's root. | Historical |
"""),
    ],
}

spec = importlib.util.spec_from_file_location(
    "commit_example",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "remote_fra_example", "commit_example.py"))
commit_example = importlib.util.module_from_spec(spec)
spec.loader.exec_module(commit_example)
commit_example.EDITS = EDITS

if __name__ == "__main__":
    commit_example.main()
