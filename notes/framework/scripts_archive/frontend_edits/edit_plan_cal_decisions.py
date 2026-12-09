"""framework_plan.md, Section 29: the user's decisions on the compensation's range rule (both offered, per curve), the
optional boost limit, the loopback curve given to the input, and the Calibration page; the placement that follows from
the IIR equaliser running in the input filter's stage. Keeps the line endings. Run from the repository root."""
import pathlib

P = pathlib.Path("notes/framework/framework_plan.md")


def once(t, old, new):
    n = t.count(old)
    assert n == 1, f"expected one occurrence, found {n}: {old[:90]!r}"
    return t.replace(old, new)


def row(t, start, new):
    assert t.count(start) == 1, f"row {start[:60]!r} found {t.count(start)} times"
    a = t.index(start)
    b = t.index("\n", a)
    return t[:a] + new + t[b:]


def edit(t):
    t = once(t,
             "A loopback\nmeasures the output and the input together, so the curve is either given to the input, with "
             "the output taken as flat to\nits datasheet, or kept as a correction of the pair, applied only to "
             "single-channel FRA results (Section 29.7).",
             "A loopback\nmeasures the output and the input together; as the user decided, the curve is given to the "
             "input, with the output\ntaken as flat to its datasheet, so that it corrects every reading of that input.")
    t = once(t,
             "The proposed placement (Figure 59) puts the compensation ahead of the filtered ring of Section 27, "
             "before the input\nfilter,",
             "The placement (Figure 59) puts the compensation ahead of the filtered ring of Section 27, before the "
             "input filter,\nwhich follows from the IIR equaliser chosen below running in the input filter's own stage,")
    t = once(t,
             "Beyond the curve's own range,\nand where it would boost by more than a limit, the compensation needs a "
             "rule, since boosting where the interface or\nthe microphone has rolled off raises noise (Section 29.7).",
             "Beyond a curve's own range the\nuser chooses, for each curve, between tapering the correction to 0 dB, "
             "which leaves the band without data\nuncorrected, and holding its band-edge value, which keeps the "
             "correction continuous but can boost noise where nothing\nwas measured. A limit on the boost is optional: "
             "off unless the user sets it, it caps the gain the equaliser may add\nwhere the interface or the "
             "microphone has rolled off, since the noise there rises by the same amount.")
    t = row(t, "| Where it acts | Ahead of the filtered ring",
            "| Where it acts | Ahead of the filtered ring, raw readers corrected at their frequencies (Figure 59). "
            "Follows from the IIR equaliser in the input filter's stage | Scope, meters, spectra, FRA and lock-in "
            "agree; the recorder stays raw |")
    t = row(t, "| | Spectra and FRA results only (Figure 60) |",
            "| | Spectra and FRA results only (Figure 60) | Not available with the IIR equaliser, which filters the "
            "samples |")
    t = row(t, "| Outside the curve's range and above a boost limit |",
            "| Outside the curve's range and above a boost limit | Decided: both rules offered for each curve, taper "
            "to 0 dB or hold the band-edge value; a boost limit optional, off unless set, its value in dB | Taper "
            "leaves the band without data uncorrected; hold keeps the correction continuous but can boost noise where "
            "nothing was measured; a limit bounds the noise raised where the response has rolled off |")
    t = once(t, "| A loopback curve | Given to the input, the output taken as flat to its datasheet |",
             "| A loopback curve | Given to the input, the output taken as flat to its datasheet. Decided |")
    t = once(t, "| Where the procedures live | A Calibration page, a ninth link in every header (suggested) |",
             "| Where the procedures live | A Calibration page, a ninth link in every header. Decided |")
    return t


raw = P.read_bytes()
crlf = b"\r\n" in raw
t = raw.decode("utf-8").replace("\r\n", "\n")
out = edit(t)
out = out.replace("\n", "\r\n") if crlf else out
assert P.read_bytes() == raw
P.write_bytes(out.encode("utf-8"))
print("framework_plan.md edited")
