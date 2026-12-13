"""The contract (interfaces.md) after the limits the user picked were removed (plan Section 57): each sentence that
stated an old range now states the new one. Run once from notes/framework; refuses if an anchor is missing."""

from pathlib import Path

P = Path(__file__).resolve().parent.parent.parent / "interfaces.md"

PAIRS = [
    # the main page's messages
    ("| `scope` | `span` (s, 0.0001 to 1),", "| `scope` | `span` (s, 0.0001 to 10; framework_plan.md, Section 57),"),
    ("holdoff` (s, 0 to 1: after an accepted trigger,", "holdoff` (s, 0 or more: after an accepted trigger,"),
    ("| `spectrum` | `nfft` (a power of two from 256 to 262144),", "| `spectrum` | `nfft` (a power of two from 256 to 524288),"),
    ("`flattop`), `overlap` (0, 0.5, 0.75 or 0.875 of a segment), `triggered`",
     "`flattop`), `overlap` (from 0 up to below 1 of a segment; the page offers 0, 0.5, 0.75, 0.875, 0.9375 and 0.96875), "
     "`triggered`"),
    ("`count` (1 to 10^7), `seconds`, `cross`", "`count` (1 to 2^32 − 1, the engine's 32 bits), `seconds` (above 0), `cross`"),
    ("| `spectrogram` | `nfft` (a power of two from 256 to 16384),",
     "| `spectrogram` | `nfft` (a power of two from 16 to 2^24; the page offers 16 to 1048576),"),
    ("`harmonics` (1 to 50) |", "`harmonics` (1 or more; the measurement stops at the band's top and at Nyquist) |"),
    # the FFT dialog
    ("""1024 to 262144 points for the spectrum (262144 is the engine's
largest, `kMaxNfft`), 256 to 16384 for the spectrogram,""",
     """1024 to 524288 points for the spectrum (524288 is the engine's
largest, `kMaxNfft`), 16 to 1048576 for the spectrogram,"""),
    ("""the spectrum's table has nine rows, 1024 to
262144 points, and its 262144 row""",
     """the spectrum's table has ten rows, 1024 to
524288 points, and its 262144 row"""),
    ("(seven rows, 256 to 16384,", "(17 rows, 16 to 1048576,"),
    # the engine's commands and the results mapping
    ("`args[0]` overlap (0 to 0.875), `args[1]` shortest time between two published spectra (s); `iargs[0]` `nfft` (16 to 262144),",
     "`args[0]` overlap (0 to below 1), `args[1]` shortest time between two published spectra (s); `iargs[0]` `nfft` (16 to 524288),"),
    ("(for example 8192 points and 262144)", "(for example 131072 points and 524288)"),
    ("with `max_trace_frames` the longest span (1 s of frames).",
     "with `max_trace_frames` the longest span (10 s of frames, at most the input ring less 0.1 s: "
     "`live_max_trace_frames`)."),
    ("`args[1]` an overall gain up to 10 (+20 dB),", "`args[1]` an overall gain (any finite gain, 0 or more),"),
    ("\"stream open mismatch\" or \"gain above +20 dB\"", "\"stream open mismatch\" or \"gain not a finite number\""),
    ("`iargs[0]` length in samples (2 to 262 144),", "`iargs[0]` length in samples (2 or more, inside its 32 bits),"),
    ("`iargs[0]` length (2 to 262 144),", "`iargs[0]` length (2 or more, inside its 32 bits),"),
    ("where $m$ is the order (10 to 17), and play $P + 1$",
     "where $m$ is the order (4 to 20, the period at most the impulse result's 524288 frames), and play $P + 1$"),
    ("`args[0]` margin $T_m$ (s, above 0 and at most 0.05),", "`args[0]` margin $T_m$ (s, above 0 and at most half the input ring),"),
    ("`args[2]` gain limit (dB, $-60$ to 40) |", "`args[2]` gain limit (dB, any finite value) |"),
    # the Sweeps page
    ("frequency gives a plain sweep of the other. At most 2000 steps.",
     "frequency gives a plain sweep of the other. At most $10^7$ steps (a memory guard)."),
    ("waits the settling time the user sets (10 ms to 10 s),", "waits the settling time the user sets (0 s or more),"),
    ("""(one level when start and stop are equal), from $-140$ to
0 dBFS;""",
     """(one level when start and stop are equal), at or below
0 dBFS (full scale);"""),
    ("""lowest tone, a settling time outside 10 ms to 10 s, a dwell outside 20 ms to 5 s, $K$ outside 2 to 10, more than 2000
steps,""",
     """lowest tone, a settling time below 0 s, a dwell of 0 s, $K$ outside 2 to 10, more than $10^7$ steps (a dwell longer
than the input ring is refused when the run opens it),"""),
    ("than 2000 steps, one input as response and reference)", "than $10^7$ steps, one input as response and reference)"),
    # the histogram
    ("""sets it: `bins` from 64 to
4096, a power of two;""",
     """sets it: `bins` any number from 1 (the page
offers 16 to 65536);"""),
    ("""`window_s` 0 to count until
cleared, or 1 or 10 to count over the last seconds;""",
     """`window_s` 0 to count until
cleared, or any time above 0 to count over the last seconds, kept in at most 100 blocks of
$\\max(0.1\\ \\mathrm{s}, w / 100)$ (bins over a time whose blocks need more than 512 MB are refused);"""),
]


def main():
    raw = P.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for a, b in PAIRS:
        if s.count(a) != 1:
            raise SystemExit(f"anchor found {s.count(a)} times: {a[:80]!r}")
        s = s.replace(a, b)
    P.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", P.name, len(PAIRS), "sentences")


if __name__ == "__main__":
    main()
