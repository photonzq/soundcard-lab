"""interfaces.md and usability_review.md after the fixes of the review's Section 1 (the offset sent only when edited,
bursts sent again after a source set, recording names, the controller's start guard, the frequency-response traces,
the offset acceptance ratio 2). Argument: the repository root."""
import sys

root = sys.argv[1]


def patch(rel, reps):
    path = f"{root}/{rel}"
    s = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in reps:
        old = old.replace("\n", nl)
        new = new.replace("\n", nl)
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", rel)


patch("notes/framework/interfaces.md", [
    ('''or `burst` (true: set `burst_period` and `burst_on`, in s) |''',
     '''or `burst` (true: set `burst_period` and `burst_on`, in s). The bursts change only with `burst`; the gateway stores them only when the on time lies above 0 and at most the period and the engine accepts them, keeps them for a source that does not play (they start with it), and sends them again (code 42) after every source set (code 40), because a set makes a new source in the engine without bursts |'''),
    ('''the result is accepted when the peak is at least 3 times the largest correlation more than 2 ms away from it''',
     '''the result is accepted when the peak is at least 2 times the largest correlation more than 2 ms away from it (lowered from 3 by the user's decision for a noisy room; correct measurements through the room had ratios from 2.07 to 3.62, the one wrong one 1.01)'''),
    ('''`start` with `name` (letters, digits, dots, hyphens and underscores; empty: `rec-` and the date and time),''',
     '''`start` with `name` (letters, digits, dots, hyphens and underscores; empty: `rec-` and the date and time; refused when a recording of that name, any of its stream files, sidecars, WAVs or its log, is in the folder or starting, so that none is overwritten; the page clears the name once the recording starts),'''),
    ('''| `GET /api/trace/KEY.csv` | The current result KEY (`scope`, `spectrum`, `measurements`, `out_scope`, `out_spectrum`, `fra`, `lockin`,''',
     '''| `GET /api/trace/KEY.csv` | The current result KEY (`scope`, `spectrum`, `measurements`, `out_scope`, `out_spectrum`, `fra`, the stepped-sine result with ten named columns (`frequency_hz`, then `h1_db`, `h1_phase_deg`, `h2_db`, `h2_phase_deg`, `coherence` with a reference input, `relative_gain_db`, `relative_phase_deg` when normalized or `gain_db`, `phase_deg` otherwise, and `thd_dbc`, `hd2_dbc`, `hd3_dbc`, `hd4_dbc`, the names of the FRA page's Export CSV), `fra_impulse`, the impulse of the newest swept measurement, `fra_gated`, the newest gated response a page asked for, `lockin`,'''),
    ('''`args[5]` the largest change per second (0: none). Refused without an output stream | none |''',
     '''`args[5]` the largest change per second (0: none). Refused without an output stream, and for the amplitude with a minimum below 0 or a maximum above 1 FS peak. While the actuator's present value lies outside the limits the controller does not act (snapshot flag 32, with that value as its output), because clamping would step the output at once; new limits that hold it start the controller | none |'''),
    ('''controller: 0 flags (1 on, 2 acting, 4 held, 8 at a limit, 16 no tone to act on), 1 the quantity measured, 2 the error,''',
     '''controller: 0 flags (1 on, 2 acting, 4 held, 8 at a limit, 16 no tone to act on, 32 not started: the actuator's present value lies outside the limits), 1 the quantity measured, 2 the error,'''),
    ('''returns `fra_gate` to the requesting socket. The other subscribers can choose their own gates without another
hardware acquisition.''',
     '''returns `fra_gate` to the requesting socket. The other subscribers can choose their own gates without another
hardware acquisition. The gateway keeps the newest gated response for snapshots and the Files page (`fra_gated`), and
forgets it when a new impulse arrives.'''),
])

patch("notes/framework/usability_review.md", [
    ('''## 1. Problems that change a measurement or a setting without the user noticing

These should be fixed first: each one gives a wrong result or undoes a user's choice, and nothing on the page says so.
''',
     '''## 1. Problems that change a measurement or a setting without the user noticing

These were fixed first: each one gave a wrong result or undid a user's choice, and nothing on the page said so. All
nine are fixed as described under each item, with checks in `page_logic_check.js`, `gateway_actions_check.py`,
`recordings_check.py`, `files_check.py` and `dsp_checks.cpp`. One part is left for the owner to decide: a default
slew limit for the controller's amplitude (item 5), a setting of the program whose cases are a ramp of a given number
of FS peak per second or none.
'''),
    ('''   click, panel minimize or maximize, or window resize, since every resize calls `sendScope`. The lock-in and the
   generator trigger then use the old offset. Fix: send `delta` only when the user edits that field, keep the field in
   step with `state.delta.frames`, and show beside it that the offset is shared, with its source and whether it is stale.''',
     '''   click, panel minimize or maximize, or window resize, since every resize calls `sendScope`. The lock-in and the
   generator trigger then used the old offset. **Fixed:** the offset goes to the gateway only when the user edits the
   field, in a message of its own; the field follows `state.delta.frames` whenever it is not being edited, and its
   tooltip gives the offset's source and whether it is stale.'''),
    ('''   any point in the plot area; only the hover cursor checks the 8 px distance to the level line. Clicking the scope to
   read a value or to focus the window resets the trigger level. Fix: start the drag only within about 8 px of a level
   line.''',
     '''   any point in the plot area; only the hover cursor checked the 8 px distance to the level line. Clicking the scope
   to read a value or to focus the window reset the trigger level. **Fixed:** a drag starts only within 8 px of a level
   line (the nearer window edge when both are), the same rule as the hover cursor.'''),
    ('''   full-scale sine reads −3.01 dBFS on the Lock-in page. Fix: use $20\\log_{10}(\\sqrt{2}R)$ on the Lock-in page and label
   the PLL's minimum amplitude "FS rms".''',
     '''   full-scale sine read −3.01 dBFS on the Lock-in page. **Fixed:** the Lock-in page uses $20\\log_{10}(\\sqrt{2}R)$ for
   $R$, the PLL amplitude and the fast demodulators, keeps $20\\log_{10}$ of the ratio for a demodulator shown as a
   ratio, and labels the PLL's minimum amplitude "FS rms".'''),
    ('''   Y s", and the gateway keeps burst values the engine refused. Fix: send the burst again after every successful
   `SOURCE_SET` with a burst set, or carry the burst inside `SOURCE_SET`, and store burst values only when the engine
   accepts them.''',
     '''   Y s", and the gateway kept burst values the engine refused. **Fixed:** the gateway sends the bursts again after
   every successful source set, keeps bursts set on a stopped source for its start, changes them only with "Set the
   bursts", stores them only when valid and accepted, and says when they are refused (then the source plays
   continuously and the page says so).'''),
    ('''   amplitude maximum above 1 FS and gives no hint about the sign of the gains. Fix: show the target tone's present
   value beside the limits and refuse, or ask, when it lies outside them; reset the limits when the actuator changes;
   cap the amplitude at 1 FS peak; offer a default slew limit for the amplitude.''',
     '''   amplitude maximum above 1 FS and gave no hint about the sign of the gains. **Fixed:** while the actuator's present
   value lies outside the limits the engine does not act and reports it (flag 32), and the page says "not started"
   with the present value and the limits; new limits that hold the value start the controller. The engine refuses an
   amplitude limit above 1 FS peak, the page's amplitude fields stop at 1, changing the actuator puts limits suited to
   it into the fields, and the controller's replies appear under the controller. Open: a default slew limit (owner's
   decision, see above).'''),
    ('''   Generator page is overwritten by the main page's old values at the next click there, which can raise the level.
   Fix: refresh the fields that do not have focus from each state, and send only the field that changed.''',
     '''   Generator page was overwritten by the main page's old values at the next click there, which could raise the level.
   **Fixed:** the tone's and the selected source's fields and their output boxes follow the gateway's state at every
   state message; a field keeps the user's value while it has focus, and after a change until a message carries it.'''),
    ('''   runs only `if not out.exists()` (`scm_client/filesweb.py` 387). Fix: refuse an existing name or add a suffix, clear
   the name field after a start, and export again when the WAV is older than the recording.''',
     '''   ran only `if not out.exists()` (`scm_client/filesweb.py` 387). **Fixed:** a name already used in the folder (any
   stream file, sidecar, WAV or log) or starting is refused with a message, the name field is cleared once the
   recording starts, and a WAV older than its recording is exported again.'''),
    ('''   distortion columns have no header, and the FRA page's own Export CSV uses other column names. Fix: keep the latest
   gated result and impulse as traces, name the stepped trace with its run, extend the column names, and use one export
   for both.''',
     '''   distortion columns had no header, and the FRA page's own Export CSV used other column names. **Fixed:** snapshots
   and the Files page carry `fra_impulse` (the impulse) and `fra_gated` (the newest gated response) besides `fra`,
   whose title names the method and the run; all ten columns are named, with the FRA page's names, and the harmonics
   are `hd2_dbc` to `hd4_dbc` in both exports so that "h2" means only the estimator.'''),
    ('''   (`web/fra.html` 35, 94), so pressing Enter after typing a frequency plays the stimulus. Fix: make Run a plain button,
   or accept only submissions from Run.''',
     '''   (`web/fra.html` 35, 94), so pressing Enter after typing a frequency played the stimulus. **Fixed:** Run is a plain
   button that checks the form's fields and starts the measurement; a submission of the form does nothing.'''),
])
