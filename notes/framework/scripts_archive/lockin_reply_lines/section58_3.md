### 58.3 Option A tried live, and the off demodulator's case read wrongly

**Option A, tried live.** On the package built from 861555be
(`scripts_archive/lockin_reply_lines/autophase_live_check.py`: an engine and a gateway of their own instance in shared
mode, the page in a headless Edge, nothing played), demodulator 1 was set on input 1 with a fixed oscillator at
1000 Hz and four sections of 0.5 s, and Auto phase was pressed at once. Half a second later the reply line read
"demodulator 1: Auto phase averaging the newest 10 time constants, 10 s left" in the caution colour, and it counted
down to "1 s left"; at 11.3 s it cleared, and the Phase offset field read −149.363°. Eq. (241) gives the wait just
after a Set as $20.05\tau = 20.05 \times 0.5\ \mathrm{s} = 10.0$ s, which the first "10 s left" and the clearing agree
with, within the half-second steps at which the gateway asks and the page was read.

**The off demodulator, read wrongly in 58.1.** Pressed for demodulator 1 after Demodulator off, Auto phase gave
"demodulator 1: refused: no such demodulator" in the error colour, and the offset that the gateway stores stayed at
−149.36°. The engine's command handler refuses commands 51 and 52 for a demodulator that is not enabled before Auto
phase's state is read (`engine/apps/engine_main.cpp`, the case of `CMD_LOCKIN_OFF`, `CMD_LOCKIN_AUTOPHASE` and
`CMD_LOCKIN_RESET`: "no such demodulator", result code 2; Restart gives the same through `lockin_reset_command`), and
the gateway stores nothing for a command that failed. Section 58.1 followed `lockin_autophase_state`, which does
return `LOCKIN_AP_NONE` for a demodulator that is off, and missed that guard. So the stored offset never became 0 and
the second defect of 58.1 does not occur. The gateway's branch for `LOCKIN_AP_NONE` that 58.2 added is never reached
by this engine, since a request for a demodulator that is on is applied or waits, and `check_autophase_off` tests a
stand-in that answers as this engine never does. What remains is the wording: "no such demodulator" names a
demodulator that exists, where `lockin_set_phase` already says "demodulator is off" for the same state.

**Three ways on.** (1) The gateway's branch and its check are removed, and interfaces.md, Sections 16.4 and 16.5, the
manual and this section hold the engine's "no such demodulator". (2) As (1), and the engine's handler says "demodulator
is off" for a demodulator of the bank that is off, keeping "no such demodulator" for a number beyond the bank, as
`lockin_set_phase` does; Auto phase, Demodulator off and Restart pressed for a demodulator that is off then say
"demodulator is off", and the engine is built again. (3) The branch stays as a guard against a later engine that
answered a request with `LOCKIN_AP_NONE`, its check standing for that case, and the notes say that this engine never
reaches it.

**Suggested.** (2), since it removes code that nothing reaches and words the refusal by what is wrong.
