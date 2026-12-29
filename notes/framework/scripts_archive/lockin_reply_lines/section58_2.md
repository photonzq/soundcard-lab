### 58.2 Option A and case (ii), as built

**The user's choices.** The user chose option A of Section 58.1, so that the page shows Auto phase's reservations, and
case (ii), so that the gateway refuses Auto phase for a demodulator that is off.

**As built.** In `frontend/web/lockin.js`, `reply` shows a reply that holds the mark "refused: " in the error colour, as
before, and a reply in which Auto phase waits or ended without applying, the texts ": Auto phase averaging" and ": Auto
phase cancelled" (`isReservation`), in the caution colour (`status-warning`); any other reply, "phase offset set" among
them, is not shown, so that it clears the line. In `gateway/src/lockin.cpp`, a request for Auto phase that the engine
answers with the state `LOCKIN_AP_NONE` makes the panel's line read "demodulator N: refused: Auto phase needs the
demodulator on; the phase offset stays", and nothing is stored. The Auto phase button's title, interfaces.md, Section
16.5, and the choices of Section 58 now hold as written. interfaces.md names the refusal in Section 16.4 (command 52)
and says in Section 16.5 what the page shows; ui_audit.md's LCK-2 records why its first fix hid the line; and the
manual's Chapter 8 describes the countdown and the refusal.

**Checks.** `frontend/checks/lockin_units_check.js` gains nine checks: the waiting line shown in the caution colour,
cleared by "phase offset set" with no colour left, "Auto phase cancelled: the filter started again" in the caution
colour, the refusal in the error colour, and demodulator 2's waiting line not shown while demodulator 1 is selected;
all its checks pass under Node.js 24.20.0. `gateway/checks/lockin_check.cpp` gains `check_autophase_off`, five checks:
demodulator 3, set with an offset of 25° and switched off, keeps 25°; Auto phase asked of a stand-in engine that
answers as the engine does for a demodulator that is off ("no auto phase", the state `LOCKIN_AP_NONE`, the offset 0)
gives the refusal on the panel's line; the stored offset stays 25°; one command 52 is sent; and no question follows at
the next two ticks. Built in the gateway's release folder with no compiler warning, `lockin_check` passes all 675
checks, among them the waiting and applying of `check_autophase_wait`. The message check's autophase step, whose
stand-in answers with the state 100, still stores 0.25 rad and says "demodulator 2: ok". Not tried live yet.
