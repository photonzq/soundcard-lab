"""framework_plan.md, Section 25: the comparison with HP's analysers brought to the 39 features that the program offers
after Section 28 (parity_data.py prints the counts): the analysers offer 29 of them at least in part, the other 10
include distortion against level, and the features they offer fully that the program lacks are 13, without the gain
and phase margin. Keeps the line endings. Run from the repository root."""
import pathlib

P = pathlib.Path("notes/framework/framework_plan.md")


def once(t, old, new):
    n = t.count(old)
    assert n == 1, f"expected one occurrence, found {n}: {old[:90]!r}"
    return t.replace(old, new)


raw = P.read_bytes()
crlf = b"\r\n" in raw
t = raw.decode("utf-8").replace("\r\n", "\n")
t = once(t,
         "analysers offer 31 fully and 17 in part. Of the 34 that the program offers, they offer 25 at least in part. "
         "The other\n9 are audio tests that came after them or lay outside their purpose: THD+N, the dynamic range with "
         "a $-60$ dBFS tone,\nthe difference-frequency and multitone distortion figures, distortion against frequency, "
         "maximum-length sequences and\n",
         "analysers offer 31 fully and 17 in part. Of the 39 that the program offers, they offer 29 at least in part. "
         "The other\n10 are audio tests that came after them or lay outside their purpose: THD+N, the dynamic range with "
         "a $-60$ dBFS tone,\nthe difference-frequency and multitone distortion figures, distortion against frequency "
         "and against level,\nmaximum-length sequences and\n")
t = once(t, "a different instrument, the 8903B audio analyser [H10]. In turn, the analysers fully offer 14 features that "
            "the\n",
         "a different instrument, the 8903B audio analyser [H10]. In turn, the analysers fully offer 13 features that "
         "the\n")
t = once(t, "waveforms, the stepped sine with automatic resolution and level, curve fitting with pole-zero synthesis, the "
            "gain and\nphase margin of a loop, calibration in volts and in sound pressure,",
         "waveforms, the stepped sine with automatic resolution and level, curve fitting with pole-zero synthesis,\n"
         "calibration in volts and in sound pressure,")
t = once(t, "Of the 14, only the gain\nand phase margin is offered by none of the 16 programs, and math on traces by the "
            "most of them (Section 20).",
         "Of the 13, math on traces is offered\nby the most of the 16 programs (Section 20). The gain and phase margin "
         "of a loop, which the analysers offer and none\nof the 16 programs does, is built here (Section 28).")
out = t.replace("\n", "\r\n") if crlf else t
assert P.read_bytes() == raw
P.write_bytes(out.encode("utf-8"))
print("framework_plan.md edited")
