### 58.4 Way (2), as built

**The user's choice.** Way (2) of Section 58.3: the gateway's branch for `LOCKIN_AP_NONE` goes, and the engine's
refusal names a demodulator of the bank that is off as such.

**As built.** `gateway/src/lockin.cpp` is again as it was before 58.2's branch. In `engine/apps/engine_main.cpp`, the
case of `CMD_LOCKIN_OFF`, `CMD_LOCKIN_AUTOPHASE` and `CMD_LOCKIN_RESET` refuses a demodulator of the bank that is off
with "demodulator is off", as `lockin_set_phase` does, and a number beyond the bank with "no such demodulator", both
with the result code 2 as before; Restart's refusal through `lockin_reset_command` takes the same words. The page shows
"demodulator 1: refused: demodulator is off" in the error colour, and the gateway stores nothing for the refused
command. interfaces.md, Section 16.4 (commands 51, 52 and 53) and Section 16.5, and the manual's Chapter 8 and its
source map say so; the sentences that 58.2 had added about "no auto phase" and the gateway's own refusal are replaced.

**Checks.** The stand-in of `check_autophase_off` in `gateway/checks/lockin_check.cpp`, which answered as no engine
does, is replaced by one that answers as this engine does: command 52 refused with the result code 2 and "demodulator
is off". Demodulator 3, set with an offset of 25° and switched off, keeps 25°; Auto phase for it gives "demodulator 3:
refused: demodulator is off" on the panel's line; the stored offset stays 25°; one command 52 is sent; and no question
follows at the next two ticks. `lockin_check` passes all 675 checks, and `lockin_units_check.js` all of its own, with
the refusal in the error colour. The engine and the check, built in the release folders of the build script with
Visual Studio's tools, gave no compiler warning. Not tried live yet.
