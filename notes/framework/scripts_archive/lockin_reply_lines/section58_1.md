### 58.1 The Lock-in page hid the waiting line

While the manual's Chapter 8 was written, reading the page's code showed that the Lock-in page says nothing while
Auto phase waits, although the choices above say that the demodulator's reply line says the time left, the Auto phase
button's title says so too, and the gateway writes that line as built ("demodulator 1: Auto phase averaging the newest
10 time constants, 13 s left", `ap_waiting_text` in `gateway/src/lockin.cpp`). The page's `reply` in
`frontend/web/lockin.js` shows a panel's reply only when it holds the mark "refused: " (`isRefusal`), the fix of
ui_audit.md's LCK-2, so that neither the waiting line nor "Auto phase cancelled: the filter started again", which the
gateway says when the engine starts the filter again during a wait, ever appears; the Phase offset field changes when
Auto phase applies, and nothing shows before. LCK-2's fix, as the audit states it, was to show "only refusals and
reservations", and interfaces.md, Section 8.3, shows "a reply taken with a reservation" in the caution colour; the
page's test kept the refusals alone. No check expects the line on the page: `lockin_units_check.js` checks that a plain
confirmation is not shown, and `gateway/checks/lockin_check.cpp` (`check_autophase_wait`) that the gateway says it.

The wait can be long. Just after a Set nothing has settled and no output is in Auto phase's sums, so that Eq. (241),
with $n - n_0 = 0$ and $N_\mathrm{have} = 0$, gives $t_\mathrm{left} = (N_s + N_{10})/f_s$. For four sections
$N_s/f_s = 10.05\tau$ and $N_{10}/f_s = 10\tau$, so that $t_\mathrm{left} = 20.05\tau$: 2.0 s at the default
$\tau = 0.1$ s, 20 s at 1 s and 200 s at 10 s.

**A second defect on the same path.** Auto phase pressed for a demodulator that is off reaches the engine, whose
command 52 answers "no auto phase" with the state `LOCKIN_AP_NONE` and the offset 0 (`engine/apps/engine_main.cpp`;
`lockin_autophase_state` in `engine/src/lockin.cpp`). The gateway takes the answer as a success and stores its offset
as the demodulator's `phase_deg`, so that the stopped demodulator's Phase offset becomes 0 without a word, and its next
Set demodulator sends 0 instead of the offset the user had. The page, showing refusals alone, says nothing either.

**Option A: the page shows Auto phase's reservations.** `reply` shows, besides a refusal in the error colour, the
demodulator's lines that say that Auto phase waits or ended without applying ("… Auto phase averaging the newest 10
time constants, N s left" and "… Auto phase cancelled: …"), in the caution colour, as Section 8.3 has it. The line
counts down once a second in the two lines reserved under the Demodulator panel's buttons, which keep their room, so
that nothing moves (LCK-1). When Auto phase applies, the gateway's "phase offset set" takes its place, and since a
plain confirmation is not shown, the line clears as the Phase offset field takes the new value. The replies stay with
the page that asked and with the demodulator selected (LCK-3). The change is a test for the two texts beside the
refusal mark in `lockin.js`, with checks in `lockin_units_check.js`; the gateway and the engine stay as they are, and
the button's title, interfaces.md, Section 16.5, and this section become true as written.

**Option B: the texts follow the page.** The page goes on showing refusals alone, and the Auto phase button's title,
interfaces.md, Section 16.5, and the choices above drop the reply line ("it waits for them and applies on its own; the
Phase offset field then shows the new offset"). After Auto phase pressed just after a Set, nothing changes for up to
$20.05\tau$, 200 s at $\tau = 10$ s, so that a second press, which starts the wait afresh, or a Set, which cancels it,
is likely. It reverses the choice recorded above.

**The demodulator that is off, two cases.** In case (i) it stays as it is, and the stopped demodulator's offset still
becomes 0 without a word. In case (ii) the gateway refuses the request when the engine's answer is `LOCKIN_AP_NONE`,
which command 52 gives only for a demodulator that is off: the line reads "demodulator 3: refused: Auto phase needs the
demodulator on; the phase offset stays", in the error colour, and the stored offset is left alone. The test reads the
engine's answer rather than the gateway's own record, since a demodulator set before the gateway started runs in the
engine while the gateway counts it as off. One check joins `gateway/checks/lockin_check.cpp`; the engine stays as it
is.

**Suggested.** Option A, since it is what this section, the button's title, interfaces.md, Sections 8.3 and 16.5, and
LCK-2's fix already state; and case (ii), since a refused request should leave the settings as they were and say why.
