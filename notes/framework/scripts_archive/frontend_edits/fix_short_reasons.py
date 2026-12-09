"""The engine's reply field holds 31 characters (CommandRecord.reply, 32 bytes): every named refusal is shortened to fit,
the full explanation staying in the console detail. The gateway marks a failed scope or spectrum reply "refused: ", so
that the main page shows it as a refusal whatever its words. Argument: the repository root."""
import sys

root = sys.argv[1]

SHORT = [
    ("channel A is not an input channel of the stream", "channel A not in the input"),
    ("channel B is not an input channel of the stream", "channel B not in the input"),
    ("the harmonic must be 1 or more", "harmonic must be 1 or more"),
    ("the filter must have 0 to 4 poles", "filter poles must be 0 to 4"),
    ("the time constant must be above 0", "time constant must be above 0"),
    ("the reference kind is out of range", "reference kind out of range"),
    ("the oscillator frequency must be above 0", "oscillator Hz must be above 0"),
    ("a demodulator cannot be a ratio to itself", "ratio to itself not allowed"),
    ("no such demodulator for the ratio", "no such demodulator for ratio"),
    ("the channel is not an input channel of the stream", "PLL channel not in the input"),
    ("the loop bandwidth must be above 0", "loop bandwidth must be above 0"),
    ("the fast filter must have 1 or 2 poles", "fast filter poles must be 1, 2"),
    ("the phase offset is not a number", "phase offset is not a number"),
    ("the oscillator frequency times the harmonic must lie above 0 and below half the sample rate",
     "oscillator Hz not in 0 to fs/2"),
    ("the quantity held is out of range", "quantity out of range"),
    ("the actuator is out of range", "actuator out of range"),
    ("the setpoint is not a number", "setpoint is not a number"),
    ("the minimum must lie below the maximum", "minimum must be below maximum"),
    ("the slew limit must be 0 or more", "slew limit must be 0 or more"),
    ("the amplitude limits must lie within 0 to 1 FS peak", "amplitude limits: 0 to 1 FS"),
    ("the frequency limits must lie above 0 Hz and below half the sample rate", "frequency limits: 0 to fs/2"),
    ("scope span out of range for the trace buffer", "scope span out of range"),
    ("scope trigger type, slope, mode or condition out of range", "trigger kind out of range"),
    ("trigger channel out of range: not an input channel of the stream", "trigger channel not in input"),
    ("scope span or point count out of range for the results mapping", "span or points out of range"),
    ("overlap out of range (0 to 0.875 of a segment)", "overlap out of range"),
    ("window, averaging or scaling out of range", "window/averaging out of range"),
    ("FFT length out of range for the results mapping", "FFT length too long for results"),
    ("cross-spectrum form out of range", "cross form out of range"),
    ("cross-spectrum channel out of range: not an input channel of the stream", "cross channel not in input"),
    ("cross-spectrum pair out of range: the two channels are the same", "cross pair: the same channel"),
    ("no spectrum set, or no room for a cross-spectrum row in the results mapping", "no spectrum, or no room"),
    ("burst on time out of range: above 0 and at most the period", "burst on time out of range"),
]

for rel in ("engine/src/lockin.cpp", "engine/src/feedback.cpp", "engine/apps/engine_main.cpp"):
    path = f"{root}/{rel}"
    s = open(path, encoding="utf-8", newline="").read()
    n = 0
    for old, new in SHORT:
        if len(new) > 31:
            raise SystemExit(f"too long: {new!r} ({len(new)})")
        q = f'"{old}"'
        if q in s:
            s = s.replace(q, f'"{new}"')
            n += 1
    open(path, "w", encoding="utf-8", newline="").write(s)
    print(f"{rel}: {n} reasons shortened")

# no reason left longer than 31 characters in a fail() or problem function
import re
for rel in ("engine/src/lockin.cpp", "engine/src/feedback.cpp", "engine/apps/engine_main.cpp"):
    s = open(f"{root}/{rel}", encoding="utf-8").read()
    for m in re.finditer(r'(?:fail\(r, &status, \d+, |return )"([^"]+)"', s):
        if len(m.group(1)) > 31:
            print(f"  still long in {rel}: {m.group(1)!r} ({len(m.group(1))})")

# the dsp check's expected parts
path = f"{root}/notes/framework/scripts_archive/engine_diagnostics/dsp_checks.cpp"
s = open(path, encoding="utf-8", newline="").read()
for old, new in (('"half the sample rate"', '"fs/2"'), ('"0 to 1 FS peak"', '"0 to 1 FS"')):
    if s.count(old) != 1:
        raise SystemExit(f"dsp_checks: {old} found {s.count(old)} times")
    s = s.replace(old, new)
open(path, "w", encoding="utf-8", newline="").write(s)
print("patched dsp_checks.cpp")

# the gateway marks failed scope and spectrum replies
path = f"{root}/frontend/gateway.py"
s = open(path, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
reps = [
    ('''        self.scope_cfg["message"] = r["reply"]''',
     '''        self.scope_cfg["message"] = r["reply"] if self._ok(r) else f"refused: {r['reply']}"'''),
    ('''        msg = r["reply"]
        if self._ok(r) and c["cross"] != "off":
            r2 = await self._cmd(L.CMD_SPECTRUM_CROSS, iargs=(L.CROSS_CODES[c["cross"]], c["pair"][0], c["pair"][1]))
            msg += "; " + r2["reply"]''',
     '''        msg = r["reply"] if self._ok(r) else f"refused: {r['reply']}"
        if self._ok(r) and c["cross"] != "off":
            r2 = await self._cmd(L.CMD_SPECTRUM_CROSS, iargs=(L.CROSS_CODES[c["cross"]], c["pair"][0], c["pair"][1]))
            msg += "; " + (r2["reply"] if self._ok(r2) else f"cross-spectrum refused: {r2['reply']}")'''),
]
for old, new in reps:
    old = old.replace("\n", nl)
    new = new.replace("\n", nl)
    if s.count(old) != 1:
        raise SystemExit(f"gateway: anchor found {s.count(old)} times: {old[:60]!r}")
    s = s.replace(old, new)
open(path, "w", encoding="utf-8", newline="").write(s)
print("patched gateway.py")
