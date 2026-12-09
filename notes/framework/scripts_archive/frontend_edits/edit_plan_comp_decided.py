"""framework_plan.md, Sections 29.4 and 29.7: the user's decision to realise the compensation as the IIR equaliser
filter, and what follows from it for the phase. Keeps the line endings. Run from the repository root."""
import pathlib

P = pathlib.Path("notes/framework/framework_plan.md")


def once(t, old, new):
    n = t.count(old)
    assert n == 1, f"expected one occurrence, found {n}: {old[:90]!r}"
    return t.replace(old, new)


def edit(t):
    t = once(t, "a phase is in general not minimum phase (Section 29.7).",
             "a phase is in general not minimum phase. The user chose the IIR equaliser, so the compensation is minimum "
             "phase\nand a file's phase is not used.")
    t = once(t, "| How the engine realises the compensation | A minimum-phase FIR by partitioned convolution (suggested) | ",
             "| How the engine realises the compensation | A minimum-phase FIR by partitioned convolution | ")
    t = once(t, "| | An IIR equaliser filter: peaking and shelving biquads whose settings the gateway chooses by least "
                "squares, run in the input filter's 64-bit stage |",
             "| | An IIR equaliser filter: peaking and shelving biquads whose settings the gateway chooses by least "
             "squares, run in the input filter's 64-bit stage. Decided |")
    t = once(t, "| Phase | Minimum phase from the magnitude | Corrects minimum-phase responses in phase too |\n"
                "| | The file's phase when it has one | As measured; a delay in the file must be removed first |",
             "| Phase | Minimum phase from the magnitude. Decided, with the IIR equaliser | Corrects minimum-phase "
             "responses in phase too |\n"
             "| | The file's phase when it has one | Needs the FIR; not available with the IIR equaliser |")
    return t


raw = P.read_bytes()
crlf = b"\r\n" in raw
t = raw.decode("utf-8").replace("\r\n", "\n")
out = edit(t)
out = out.replace("\n", "\r\n") if crlf else out
assert P.read_bytes() == raw
P.write_bytes(out.encode("utf-8"))
print("framework_plan.md edited")
