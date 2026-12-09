"""framework_plan.md, Section 29: the user's last four decisions: the calibration frequency a setting of each
calibration (1 kHz by default), full-scale units until a page asks for physical ones, a warning when a Windows volume
setting differs, and the uncertainty left out of the program for now (Eq. 78 kept as a guide). Keeps the line endings.
Run from the repository root."""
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
             "With a true-rms voltmeter (DMM) and a sine at the\ncalibration frequency $f_\\mathrm{cal}$, an output's",
             "With a true-rms voltmeter (DMM) and a sine at the\ncalibration frequency $f_\\mathrm{cal}$, a setting of "
             "each calibration that is 1 kHz unless changed, an output's")
    t = once(t,
             "taken as the limit of a rectangular distribution and divided by $\\sqrt{3}$; it waits\nfor the DMM's model "
             "(Section 29.7).",
             "taken as the limit of a rectangular distribution and divided by $\\sqrt{3}$.")
    t = once(t,
             "temperature has changed by several degrees, or the state has changed.\n",
             "temperature has changed by several degrees, or the state has changed. The program leaves the uncertainty "
             "out for\nnow, as the user decided: it computes no $u(K)$ and carries none into the results, since carrying "
             "it through every\nreading would complicate them; Eq. (78) stays as the guide to how good a calibration "
             "is, and the Calibration page\nrecords the instruments used by name.\n")
    t = once(t,
             "input, consistent within $u(K)$. The interface note gets the engine's additions (the volume fields and "
             "event, the\ncompensation's slot and commands) and the gateway's messages once Table 56 is settled.",
             "input, consistent within the DMM's stated accuracy. Table 56 is settled; the interface note gets the "
             "engine's additions\n(the volume fields and event, the equaliser's sections in the input filter's slot) "
             "and the gateway's messages next.")
    t = row(t, "| The calibration frequency and level |",
            "| The calibration frequency and level | Decided: a setting of each calibration, 1 kHz by default; the level "
            "chosen for the DMM's best range | Sets where the factors and offsets hold and where the curves are "
            "normalised (Eq. 80) |")
    t = once(t, "| | Full-scale units until a page asks for physical ones | Nothing changes until asked |",
             "| | Full-scale units until a page asks for physical ones. Decided | Nothing changes until asked |")
    t = once(t, "| A Windows volume setting differs from the calibration's | Warn and keep showing physical units "
                "(suggested) |",
             "| A Windows volume setting differs from the calibration's | Warn and keep showing physical units. "
             "Decided |")
    t = row(t, "| Instruments for the uncertainty |",
            "| The uncertainty | Left out of the program for now. Decided | No $u(K)$ computed or carried into "
            "results; Eq. (78) stays as a guide; the page records the instruments by name |")
    return t


raw = P.read_bytes()
crlf = b"\r\n" in raw
t = raw.decode("utf-8").replace("\r\n", "\n")
out = edit(t)
out = out.replace("\n", "\r\n") if crlf else out
assert P.read_bytes() == raw
P.write_bytes(out.encode("utf-8"))
print("framework_plan.md edited")
