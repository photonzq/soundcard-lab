"""interfaces.md: the refusals' reasons fit the 31 characters of the reply field, the gateway marks failed replies
"refused: ", and the engine console prints what was requested, allowed and adjusted. Argument: the repository root."""
import sys

root = sys.argv[1]
path = f"{root}/notes/framework/interfaces.md"
s = open(path, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
old = '''The engine's refusals name the setting at fault, for example "the time constant must be above 0", "channel A is not
an input channel of the stream", "the amplitude limits must lie within 0 to 1 FS peak" or "overlap out of range (0 to
0.875 of a segment)". For the lock-in demodulators, the PLLs, the fast demodulators and the controller, the reason
comes from a problem function that the setter itself uses (`lockin_demod_problem`, `lockin_pll_problem`,
`fast_problem`, `ctl_problem`), so that the check and its message cannot drift apart; the scope, spectrum,
cross-spectrum and burst refusals of `engine_main.cpp` are split by cause.'''
new = '''The engine's refusals name the setting at fault, for example "time constant must be above 0", "channel A not in the
input", "amplitude limits: 0 to 1 FS", "overlap out of range" or, for a source, "1 to 4 tones". A reply holds at most
31 characters (`CommandRecord.reply`, 32 bytes of the 256-byte record every client shares), so every reply is written
to fit; the full explanation goes to the engine's console. For the lock-in demodulators, the PLLs, the fast
demodulators and the controller the reason comes from a problem function that the setter itself uses
(`lockin_demod_problem`, `lockin_pll_problem`, `fast_problem`, `ctl_problem`), so that the check and its message cannot
drift apart; the scope, spectrum, cross-spectrum, burst and source refusals are split by cause. The gateway marks a
failed reply "refused: " (tone, sources, scope, spectrum, the lock-in's panels), so that the pages show it as a refusal
whatever its words.

The engine's console prints, under a command's own line, what was requested and what is allowed when the command is
refused, and what it adjusted when it accepted the command with a change: a value clipped to a limit (a tone or source
held at the level limit, the trigger position held to 0 to 1, a negative hysteresis, a statistics window held to 2 to
2^20 outputs) or replaced (a lock-in output rate moved to a divisor of the sample rate, a PLL default for an unset
value, the default duty). A refusal without its own detail prints the command's raw arguments.
`scripts_archive/engine_refusal_log_diagnostic.py` shows these lines for a few refused and clamped commands, with no
output stream.'''
old = old.replace("\n", nl)
new = new.replace("\n", nl)
if s.count(old) != 1:
    raise SystemExit(f"anchor found {s.count(old)} times")
s = s.replace(old, new)
open(path, "w", encoding="utf-8", newline="").write(s)
print("patched", path)
