### 154.5 Case B2 as built: a knob's step keeps the tone's phase running

The user asked for it to be implemented. Case B2 was built with the recommended answers to the other questions: the
knob's steps only, so that a typed frequency still cross-fades into the tone's phase from frame 0; the main page's tone
knob and the Generator page's tone dialog alike; and the three statements of Section 154.2 corrected.

- Engine. `TONE_SET` takes `iargs[1]` bit 0 as the mark of a knob's step (`engine/apps/engine_main.cpp`); both clients
  zero the arguments they do not send, so nothing else changes. `tone_set` (`engine/src/gen_commands.cpp`) retunes a
  marked step with the new `gen_retune_now` (`engine/src/generator.cpp`) at the block's first frame, takes no phase from
  it, and leaves the phase last set as the one later commands are compared with, so that a change of level sent with
  that phase keeps the phase as it runs; a change of level or outputs in the same command cross-fades at the running
  phase. Within one batch the mark is kept when a later command for the tone keeps its frequency and phase.
  `GEN_REFERENCE` (code 77) gains kind 4, the tone's reference with its phase counted from frame 0 by Eq. (542).
- Gateway. A tone message with `"continuous": true` sends the mark while the tone plays and takes no `phase_deg` from
  the message; it then reads kind 4 in a task of its own until the reference's step is the frequency sent, and keeps
  that phase as the tone's `phase_deg` (`phase_readback` in `gateway/src/generator.cpp`), which the phase field, the row
  and a preset show.
- Pages. The Generator page's tone dialog sends its knob's steps marked and without the phase (`knobToneMessage` in
  `frontend/web/generator.js`); the main page's frequency knob sends them marked (`toneFreqKnobSend` in
  `frontend/web/app.js`), and its level knob as before. Both knobs' line for a playing tone: "Each step retunes the
  tone, its phase running on."
- Documents. `interfaces.md` Sections 6, 8.6 (rule 3 and the Interfaces paragraph) and 8.8, and the rows of codes 20 and
  77; the opening comment of `engine/src/gen_commands.h`.

The checks ran on a release build of the engine and the gateway from this work's sources; the changed files gave no
compiler warning (the build's 15 warnings are all in `gateway/checks/correlation_check.cpp`, which this work did not
touch).

- `command_checks` (engine), 16 new checks in `check_knob_step`: a marked step adds no source, so there is no
  cross-fade; the published reference holds at the step's frame, with the old grid's phase there exactly and the new
  frequency's step; Eq. (542) holds in all 64 bits 4.8 million frames later; the commanded phase stays the one last set;
  the samples through the step match one sine whose phase runs on within $1.5 \times 10^{-8}$ of full scale, the float32
  rounding; a change of level sent with the phase last set keeps the running phase within $2.8 \times 10^{-17}$ cycle; a
  typed phase lands the tone on its frame-0 grid exactly; two marked steps in one batch, and a marked step with a change
  of level in one batch, keep the phase running. In all 401 checks, none failed.
- `gen_check` (gateway), group 12, 13 checks with a stand-in for the engine: the mark only while the tone plays; kind 4
  read back and its phase kept (108° for the stand-in's 0.3 cycle); no phase taken from a marked message; a typed change
  unmarked, sending the phase read back; tone 2 alike. In all 1852 checks, none failed; `preview_check` (788),
  `sweep_check` (269), `remote_check` (83), `replies_check` (266) and `calibration_check` (611) had no failure either.
- The page checks: all 32 programs pass; `page_logic_check.js` checks the main page's frequency knob's mark, its level
  knob without it and the knob's line, and `generator_page_check.js` the Generator page's mark without the phase.

Not done: a run with an interface, the step heard and measured through the output, and the Linux build.
