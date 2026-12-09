"""framework_plan.md, Section 29: brought into line with the contract (interfaces.md, Section 22): the engine reads
Windows' volume settings once a second; the gateway reads a tone's level from a raw block as the level sweep does; the
loopback curve is the latest single-channel FRA result; the equaliser's biquads are the Audio EQ Cookbook's forms with a
tolerance that is a setting; and the reference [D7]. Keeps the line endings. Run from the repository root."""
import pathlib

P = pathlib.Path("notes/framework/framework_plan.md")


def once(t, old, new):
    n = t.count(old)
    assert n == 1, f"expected one occurrence, found {n}: {old[:90]!r}"
    return t.replace(old, new)


def edit(t):
    t = once(t, "endpoint-volume interface, registers for its change\nnotifications, and reports both",
             "endpoint-volume interface once a second, as it lists\nWindows' effects (Section 17), and reports both")
    t = once(t,
             "The program reads $x_\\mathrm{rms}$ with the lock-in at\n$f_\\mathrm{cal}$, whose narrow band keeps hum and "
             "noise out of the reading, and reports $R$, which is already an rms\nvalue.",
             "The gateway reads $x_\\mathrm{rms}$ from a block of the raw\ninput with the 7-term Blackman–Harris window, "
             "as the level sweep measures its levels (Section 28.2); the\nwindow's narrow main lobe keeps hum and noise "
             "out of the reading.")
    t = once(t, "comes from a loopback measurement with the FRA, an output looped to the input as REW\ndoes it "
                "[M6, calsoundcard.html],",
             "comes from a loopback measurement with the FRA, an output looped to the input as REW\ndoes it "
             "[M6, calsoundcard.html], the latest single-channel FRA result being taken as the curve,")
    t = once(t, "so the gateway shows the equaliser's remaining error against the target\nbefore it loads the biquads.",
             "so the gateway shows the equaliser's remaining error against the target\nbefore it loads the biquads. "
             "The biquads have the forms of the Audio EQ Cookbook [D7]; the gateway adds\npeaking sections one at a "
             "time while the largest error exceeds a tolerance, a setting of 0.1 dB by default, and\nsections remain "
             "of the 16 the engine holds (interface note, Section 22.2).")
    a = t.index("- [D6] SciPy")
    b = t.index("\n- [", a + 1) if "\n- [" in t[a + 1:] else len(t)
    end = t.index("\n", t.index("https://", a)) + 1
    t = t[:end] + ("- [D7] R. Bristow-Johnson, Audio EQ Cookbook, W3C Working Group Note, 8 June 2021: the peaking and "
                   "shelving\n  biquads. https://www.w3.org/TR/audio-eq-cookbook/\n") + t[end:]
    return t


raw = P.read_bytes()
crlf = b"\r\n" in raw
t = raw.decode("utf-8").replace("\r\n", "\n")
out = edit(t)
out = out.replace("\n", "\r\n") if crlf else out
assert P.read_bytes() == raw
P.write_bytes(out.encode("utf-8"))
print("framework_plan.md edited")
