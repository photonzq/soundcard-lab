# Race audit: the stream rings, the triggers and the command channel

The engine, the gateway and the recorder share audio through rings in shared memory. Inside each process, several
threads also share the trigger state, the command records and the generator's queue of changes. A race there can lose
or corrupt samples without a trace, play sound the user has stopped, end a playback that should go on, or crash. The
user asked for an audit of the triggering and ring buffer code for race conditions.

This note gives what was found, ordered by what it does to a measurement, with where and how likely it happens and a fix
for each. Nothing has been changed yet: the fixes are proposals for the user to choose from.

## What was read, and how

The code is the state of `main` at 0784b599. It was read statically; nothing was built or run for the audit. The
reading covered four groups:

- **The stream rings.**
  - The ring itself (`engine/src/ring.h`), the block records beside it (`block_log.h`), the seqlock (`seqlock.h`) and
    the stream reader (`stream_reader.h`).
  - Every writer of a ring: capture (`ingest.cpp`, `alsa_stream.cpp`, `wasapi_stream.cpp`), the filtered input
    (`input_filter.cpp`), the output record (`output.cpp`), the lock-in stream (`live.cpp`) and the gateway's
    playback ring (`gateway/src/stream_play.cpp`).
  - Every reader of a ring: in the engine, the FRA (`fra_run.cpp`) and the pass-through (`passthrough.cpp`); in the
    gateway, the lock-in, histogram, processing and sweeper; the recorder (`gateway/recorder/recorder_core.cpp`); and
    the Python client.
- **The triggers.** The scope's trigger (`engine/src/trigger.cpp`, `live.cpp`, `persistence.cpp`,
  `scope_average.cpp`). The recording trigger, through the engine (`rec_trigger.cpp`), the gateway (`record.cpp`) and
  the recorder (`trigger_events.cpp`, `recorder_main.cpp`). The results slots the triggered traces are published
  through (`results_layout.h`, `gateway/src/engine_link.cpp`, `main_page.cpp`).
- **The command channel.** The command ring between the clients and the engine (`command_ring.h`, `engine_main.cpp`,
  `engine_link.cpp`), the engine directory and the heartbeat, and the generator's queue of changes between the
  command thread and the render thread (`gen_commands.cpp`, `output.cpp`).
- **The callers** of these in `engine/apps/engine_main.cpp`.

Every finding in the sections below was checked against the code at the lines given. Some items were reported during
the reading but not re-checked line by line; they are kept apart in Appendix A.

The program is built for x86-64 only today: the Windows package is `windows-x64`, and the Linux package
`linux-x86_64`. An arm64 build for small boards is planned (framework_plan.md, Section 38), so findings that only
ARM processors would show are listed as latent rather than dismissed.

## The findings at a glance

*Table 1. The findings, most harmful first. "Any CPU" means the interleaving needs only thread timing, not a
particular processor.*

| ID | What goes wrong | Where it can happen | How likely | Fix in short |
|---|---|---|---|---|
| RACE-1 | A seek near the end of a played file ends the playback | any CPU | likely, whenever the file's end is already in the ring | clear the end-of-file flag before the flush, or tag it with the flush |
| RACE-2 | Any tone command, or Delta Set, restarts a stopped scope and replaces a held Single trace | any CPU | likely with the generator trigger | update the generator reference in place, keep Stop and Single |
| RACE-3 | A source started just before Stop plays after Stop | any CPU | a window of up to about 100 ms per long build | drop starts posted before a stop the render thread has seen |
| RACE-4 | A source the engine plays is shown as ended, and its file stops being fed | any CPU | likely on Linux | do not read playing bits before the render thread applied the change |
| RACE-5 | A command that timed out is executed later, out of step with the page | any CPU | needs a command thread held for over 2 s | let the client withdraw a record the engine has not taken |
| RACE-6 | The armed recorder misses triggers in the first moments after arming | any CPU | small window, up to 20 ms | count as seen only the records before the arming index |
| RACE-7 | Ending one recorded event stalls the armed recorder for up to the writer's queue | any CPU | slow disks | remove a finished event without blocking on its writer |
| RACE-8 | A new generator reference is applied to input that still carries the old tone | any CPU | at each frequency change | apply the new reference only from its switch index |
| RACE-9 | A stalled render thread reads input rings the engine has already unmapped | any CPU | rare: a block stalled for over 1 s | do not close the old input until the render thread has let go |
| RACE-10 | Two clients can take one command slot when the ring is nearly full | any CPU | needs about 255 records outstanding | reserve with a compare-and-swap loop |
| RACE-11 | A lossy reader can keep samples or block records that are being overwritten | ARM only (latent) | not on x86 | a release fence after each count publish |
| RACE-12 | A command's result can be overwritten before its client reads it (found while fixing RACE-1) | any CPU | rare in use; the check of the command ring fails on a loaded machine | the poll tells a reused record from a pending one and checks it again after the copy |
| RACE-13 | A value typed into a settings field of the FRA, Sweeps or main page is never sent, and the next state puts the old value back (found from the user's report on the FRA's level) | any browser | likely: whenever a state arrives while the field is being typed in, which it does at least once a second | count as sent only what the gateway holds, not the field being typed in |
| RACE-14 | A state the gateway sent before it read a page's change puts the old value back in the field, and the next change of another field sends that old value to the gateway | any browser | rare: a few milliseconds per change, but it loses the change for good on the pages that send their whole form | keep a sent value until the gateway's state shows it; send only the fields that changed |

## RACE-1. A seek near the end of a played file ends the playback

A file played through the generator is fed into a playback ring by the gateway's feeder thread and read by the
engine's render thread. When the whole file has been read, the feeder sets the header's end-of-file flag `eof`. A seek
asks the render thread to empty the ring (the flush), waits for its answer, and only then clears `eof` and refills the
ring from the new position.

- **The code.**
  - The seek is `do_seek` in `gateway/src/stream_play.cpp`, lines 181-203: it raises `flush_request` (183), polls
    `flush_done` every 2 ms (185-196), and clears `eof` after it (199).
  - The render thread is `stream_render` in `engine/src/generator.cpp`, lines 787-904. It empties the ring and sets
    `flush_done` (893-899). On a later block it declares the playback ended when `eof` is set, no flush is pending and
    the ring is empty (902-904).
- **The interleaving.**
  1. With `eof` already 1, the feeder raises `flush_request`.
  2. The render thread ramps out, empties the ring (`read_count = write_count`), records the flush as seen and sets
     `flush_done`.
  3. At its next block, `flushing` is false, `eof` is still 1 and the ring is empty, so the render thread reports
     `PLAY_ENDED` and sets the source's stop index.
  4. The feeder sees `flush_done` only at its next poll. On Windows, `sleep_for(2 ms)` usually lasts about 15.6 ms,
     longer than one render period.
- **The consequence.** The seek ends the playback instead of moving it. This happens on any seek while the file's end
  is in the ring: in any file shorter than the ring (about 4 s), or in the last ring-length of a longer file.
- **The fix, two cases.**
  - Clear `eof` in `do_seek` before raising `flush_request`. This is simple. The render thread may then see `eof`
    cleared before it sees the flush, find too few frames, and count one underrun that is not real.
  - Tag the end of file with the flush it belongs to: the feeder stores the flush number with `eof`, and the render
    thread ends only on an `eof` of the current flush. This closes the window with no side effect, but changes the
    playback header.

## RACE-2. Any tone command, or Delta Set, restarts a stopped scope and replaces a held Single trace

With the generator trigger, the scope follows the tone's phase. Each time the render thread applies a tone command, it
publishes the tone's reference: an index $i_0$ and the phase there. It does so even for a change of level alone, so
$i_0$ changes on every command (`publish_tone`, `engine/src/gen_commands.cpp`, lines 306-321, called at 405-411).

- **The code.**
  - The engine's main loop compares the reference with the one it applied. If it differs, the loop calls
    `live_set_scope` (`engine/apps/engine_main.cpp`, lines 3382-3388). CMD_DELTA_SET does the same (lines 1829-1832).
  - `live_set_scope` re-initialises the trigger, which clears the Single's stopped state, and sets `scope_on = true`
    (`engine/src/live.cpp`, lines 103-110).
  - Stop (CMD_SCOPE_OFF) only sets `scope_on = false` (`live.cpp`, line 243) and leaves the scope's settings marked as
    set.
- **The interleaving.**
  1. The user stops the scope, or Single has caught its trace.
  2. Any tone command for the trigger's tone arrives: a level or frequency change on the Generator page, a sweep step
     or an alignment. Or Delta Set arrives.
  3. The main loop sees a new reference, re-sets the scope and turns it on.
- **The consequence.**
  - A stopped scope runs again.
  - A held Single trace is replaced by the next trigger while the page still says it is stopped.
  - A seqlock read of the reference that gives up after its retries is taken as "the tone is silent", which causes the
    same reset.
- **The fix.** On a new reference, update only the trigger's generator fields in the running detector, keeping
  `scope_on`, the stopped state and the queue as they are; report a busy seqlock as its own result.

## RACE-3. A source started just before Stop plays after Stop

Stop is a counter that the client raises and the render thread applies at its next block. The command thread refuses
start commands while a stop is settling, but it checks only once, before it starts to execute a command
(`engine/apps/engine_main.cpp`, lines 1358-1368).

- **The interleaving.**
  1. The command thread sees no pending stop and starts building a source for CMD_SOURCE_SET. A maximum-length
     sequence of order 20, a periodic noise, a table or a multitone takes milliseconds to about 100 ms.
  2. The user presses Stop. The render thread applies it at its next block.
  3. The command thread then posts the finished source, and the render thread starts it at the following block.
- **The consequence.** The source plays after Stop, and the page does not show it, because the gateway's state already
  marks every source off after Stop. The same holds for a tone command, with a window of microseconds, and for the
  rebuild that applying a generator filter posts.
- **The fix.** Stamp each queued change with the stop count the command thread saw when it accepted the command. In
  `gen_commands_apply`, the render thread (the only writer of the stop count it has applied) drops any start or
  rebuild whose stamp is older. Starts after Stop then cannot get through, whatever the timing.

## RACE-4. A source the engine plays is shown as ended, and its file stops being fed

CMD_SOURCE_STATUS answers with the sources the render thread has applied (`queue->slot_playing`,
`engine/apps/engine_main.cpp`, lines 2049-2058). The render thread updates that only when it applies the queued
changes at its next block (`engine/src/gen_commands.cpp`, lines 412-417). The gateway marks a source as playing as soon
as the start command is answered. When a status reply lacks the source's bit, it marks the source ended
(`gateway/src/generator.cpp`, lines 1449-1458).

- **The interleaving.**
  1. A source start is posted and answered.
  2. The gateway's poll asks for the status before the render thread has run its next block, which on Linux, with
     5-10 ms render periods and 1 ms sleeps, is common.
  3. The reply lacks the new source's bit, so the gateway marks it ended.
- **The consequence.**
  - The page shows the source as ended while the engine plays it.
  - For a file, the gateway stops feeding the playback ring, so the file plays out what is buffered and then starves.
  - At the gateway's exit, no stop is sent for that source.
- **The fix, any one of three.**
  - The engine waits, at most about 50 ms, until the render thread has taken every posted change before answering the
    status.
  - The engine adds the posted but not yet applied starts to the bits.
  - The reply carries a "settled" flag, and the gateway does not reconcile while it is false.

  The generator filter's code already allows for this lag (`gen_filter.cpp`, line 789).

## RACE-5. A command that timed out is executed later, out of step with the page

A client that waits longer than its timeout (2 s for most commands) reports "no answer from the engine" and goes on
(`gateway/src/engine_link.cpp`, lines 246-249). The record stays in the ring, and the engine executes the records in
order whenever it reaches them.

- **The interleaving.**
  1. The engine's command thread is held for more than 2 s, by a device reopen (allowed 10 s), a device refresh or a
     slow driver.
  2. Meanwhile the gateway sends a tone start, times out, and keeps the tone shown as off.
  3. The engine reaches the record later and starts the tone. Nothing ever turns it off, since the gateway thinks it
     is off. A tone stop that times out leaves a tone playing that the page shows as on, and so on for source starts
     and FRA runs.
- **The consequence.**
  - The engine's output and the page disagree until the user acts.
  - If the user pressed Stop during the hold, a start that arrived before the Stop is executed after it.
- **The fix.** On a timeout, the client changes the record's status from pending to withdrawn with a compare-and-swap.
  Before executing, the engine changes it from pending to running with a compare-and-swap, and skips a withdrawn
  record. Each command then either runs and is answered, or never runs.

## RACE-6. The armed recorder misses triggers in the first moments after arming

The recorder in armed mode notes the input's write count as the arming index. It then reads the recording trigger's
slot and takes every record already in it as seen (`gateway/recorder/recorder_main.cpp`, lines 716 and 736-738).

- **The interleaving.**
  1. The recorder notes the arming index.
  2. The engine finds a trigger after that index and publishes it.
  3. The recorder's first read of the slot includes that record and marks it seen.

  The window is microseconds when the trigger is already on, and up to the 20 ms sleep while the recorder waits for
  the trigger to show as on (lines 722-727).
- **The consequence.** An isolated trigger at the arming moment starts no event.
- **The fix.** The join already ignores triggers before the arming index (`trigger_events.cpp`, line 49). Count as
  seen only the records whose first trigger lies before the arming index, not every record in the slot.

## RACE-7. Ending one recorded event stalls the armed recorder

When an event's recording reaches its end, `rec_finish` marks the stream recorder ended at once and queues the end for
its writer thread (`gateway/recorder/recorder_core.cpp`, lines 643-649). The armed loop then sees the event as done and
joins each writer (`recorder_main.cpp`, lines 780-791; `rec_wait`, `recorder_core.cpp`, line 651).

- **The interleaving.** The writer may still be draining up to its queue's length of data (60 s by default) to disk and
  writing the sidecar. During that time the armed loop reads no trigger records and copies no other event's frames.
- **The consequence.** With a slow disk:
  - trigger records are lost once more than the slot's 64 records have been written;
  - an overlapping event gets zero-filled frames;
  - a new event's pre-trigger is cut short.

  Each loss is counted, not silent.
- **The fix.** Remove a finished event without blocking: the writer marks itself closed when it has finished, and the
  loop joins only writers that have.

## RACE-8. A new generator reference is applied to input that still carries the old tone

The render thread publishes a tone's new reference at the output block it renders, which reaches the input only about
the output queue plus the loop's latency later, at $i_0 + \Delta$. The main loop applies it to the trigger at once.
`trig_generator_next` (`engine/src/trigger.cpp`, lines 28-37) places triggers on the new phase grid, extending it
backwards before $i_0 + \Delta$.

- **The consequence.** At a frequency change or a tone start, the input frames before $i_0 + \Delta$ still carry the old
  tone, or silence, but are triggered on the new grid. That gives:
  - one misaligned trace;
  - a ghost in the persistence;
  - a bad first record in the average;
  - for the recording trigger, an event start up to that window early.
- **The fix.** Keep the switch index $i_0 + \Delta$ with the reference: use the previous reference before it, and give
  no trigger before it when the tone has just started.

## RACE-9. A stalled render thread reads input rings the engine has already unmapped

When the input reopens, the pass-through's input is swapped out of the render thread. The swap then waits up to 1 s for
the render thread to finish a block (`engine/src/passthrough.cpp`, lines 85-97). On a timeout, `pass_detach` keeps
only the buffers and prints a message (`engine/apps/engine_main.cpp`, lines 1141-1146). `input_reopen` then closes the
slot's mappings regardless (lines 1292-1293).

- **The interleaving.** If the render thread is stalled inside a pass-through block for more than a second, it resumes
  reading the old rings (`read_ring`, `passthrough.cpp`, lines 155-182) after they are unmapped.
- **The consequence.** A crash. It needs a render thread held mid-block for over a second, under a debugger or heavy
  paging for example, so it is rare. Shutdown has the same path.
- **The fix.** On a timeout, keep the old input's mappings open as well as its buffers. Close them once the render
  thread has moved on, by its epoch.

## RACE-10. Two clients can take one command slot when the ring is nearly full

`command_submit` checks that the ring has room and then reserves a record with `fetch_add`
(`engine/src/command_ring.h`, lines 273-277). The Python client does the same (`frontend/scm_client/engine.py`, lines
300-304). Between the check and the reservation, another process can reserve too.

- **The interleaving.** With 255 of 256 records outstanding, two clients (the gateway and a Python check, say) both
  pass the check, and the second lands on the record the engine is about to execute.
- **The consequence.** The engine executes a mixture of the two commands, or abandons one, and a client reads the
  other's reply as its own. It needs about 255 records outstanding, which only an engine held for minutes while
  clients keep timing out would leave (RACE-5 leaves one record behind per timeout).
- **The fix.** Reserve with a compare-and-swap loop that includes the check. The Python client needs a 64-bit
  compare-and-swap from `shm_access`, which has only the 32-bit one today.

## RACE-11. A lossy reader can keep samples or block records that are being overwritten (ARM only)

A reader that the writer does not wait for checks its copy after the fact (framework_plan.md, Section 5, Eq. 7). It
loads the write count $w_1$, copies frames no older than $w_1 + K - C$ ($K$ the most frames the writer publishes at
once, $C$ the ring's capacity), loads the count again as $w_2$ after an acquire fence, and keeps only frames no older
than $w_2 + K - C$ (`ring_copy_lossy`, `engine/src/ring.h`, lines 169-203).

That check holds only if the writer's samples for its next block cannot become visible before its previous count.
`ring_publish` stores the count with release ordering (`ring.h`, lines 86-88), which orders the stores before it, but
not the stores after it. `blocks_append` (`block_log.h`, lines 72-76) is the same.

- **The interleaving (ARM).**
  1. The writer publishes count $w$.
  2. It starts writing the next block into the slots of frames from $w - C$ on.
  3. Those stores become visible before the count.
  4. A reader copies the new bytes, then loads $w_2$ still older than $w$, and keeps frames already overwritten.
- **Where it can happen.** x86 processors keep stores in order, so this cannot happen in today's builds. ARM
  processors do not, so an arm64 build would let every lossy reader keep torn samples or block records. That includes
  the gateway's readers, the recorder, the pass-through, the FRA and the Python client.
- **The fix.** A release fence right after the count store in `ring_publish` and in `blocks_append`, as
  `seq_write_begin` already has (`seqlock.h`, lines 12-16). It costs nothing on x86 and one barrier per publication on
  ARM. The readers need no change.

Every writer was checked against the other condition of the check, that no single publication exceeds $K$:
- capture splits its packets and gap zeros into pieces of at most $K$ (`ingest.cpp`, lines 150-183);
- the filtered input keeps to the same $K$ (`input_filter.cpp`, lines 245-267);
- the output record clamps to $K$ (`output.cpp`, lines 106 and 163-166);
- the lock-in stream writes at most $K = C/2$ (`live.cpp`, lines 611-619).

The gateway's playback ring writes larger blocks, but it has a lossless reader that holds the writer back, and no
lossy one.

## RACE-12. A command's result can be overwritten before its client reads it

This was found while fixing RACE-1, after the audit, and lies outside the fixes agreed (RACE-1 to RACE-11). Nothing has
been changed for it.

The command ring has 256 records. The engine finishes a command by setting its record's status and moving `done_count`
past it (`command_finish`, `engine/src/command_ring.h`). From then on the record counts as free: the room check of a
new reservation (reserved minus done below 256) lets the 256th command after it take the same record. The client reads
its result by polling the record (`command_poll` in `command_ring.h`, used by the gateway's `engine_link.cpp`;
`Engine.command` in `frontend/scm_client/engine.py`), and takes it only while the record's `seq` is its own number
plus one.

- **The interleaving.**
  1. Client A's command $n$ is executed, and its record holds the result.
  2. Before A polls again, A's thread is held up: descheduled, or stopped in a debugger.
  3. Client B sends 256 commands. Each waits for its own result, so the ring never holds more than two, and the 256th,
     command $n + 256$, takes A's record: its `seq` becomes 0, then $n + 257$.
  4. A polls. `seq` is not $n + 1$, so A reads "pending" until its timeout, although its command ran.

  There is a second form. If B's command takes the record while A is copying the result, after A checked `seq` and
  before the copy ends, A returns a mix of its own and B's fields as a finished command. Neither `command_poll` nor
  `Engine.command` reads `seq` again after the copy.
- **How it was found.** The check "command ring, two clients and the engine" (`check_ring` in
  `engine/diagnostics/command_checks.cpp`) failed once in the Windows build of RACE-1. Run alone, it passed 25 times out
  of 25. With four copies running at once on the machine's 8 logical processors, it failed in 9 runs of 32, and in 3
  runs of 32 with `command_submit` as it was before RACE-10, so the RACE-10 change did not bring it in. Every failure
  had all 6000 commands executed and one command timed out without its result, which is the first form above. The
  check's two clients send commands back to back, a few microseconds apart, so 256 of them pass within a few
  milliseconds, less than one time slice of the scheduler.
- **The consequence in use.** The gateway polls every 1 ms (about 15.6 ms on Windows) and the other clients (a Python
  script, the recorder) send commands at a similar pace, so 256 commands take seconds. A client would have to be held
  up that long. The page then reports a timeout for a command that ran, which is the case RACE-5 deals with. The torn
  result of the second form needs the hold-up to fall inside a copy of 256 bytes, and is far rarer still.

## RACE-13. A value typed into a settings field is never sent, and is put back at the next state

This was found after the audit, from the user's report that the FRA's drive level, set by hand, was sometimes rejected
and reverted without a word. The gateway refuses nothing here: it merges whatever settings a page sends
(`fra_settings_message`, `jmerge_typed` in `gateway/src/fra.cpp` and `json.cpp`, which takes any number for a field
that holds a real, as the level does). The fault is in the pages.

Three pages keep a form that the gateway also keeps, so that every page, a reload and a preset find it: the FRA page's
setup (`fra.js`: `formSettings`, `sendSettings`, `followSettings`), the Sweeps page's setup (`sweeps.js`: `formSetup`,
`sendSetup`, `followSetup`) and the main page's spectrum views (`app.js`: `viewNow`, `sendView`, `followView`). Each
works the same way.

- **Sending.** A change of any field (the `change` event, which a number field fires when it loses the focus or on
  Enter) sends the whole form, unless its text equals the text last sent, kept in `settingsSent`, `setupSent` or
  `viewSent`.
- **Following.** At each state the fields take the gateway's values, except the one that has the focus, so that what
  is being typed stays. Then the "last sent" text is set to the whole form as it now stands, so that following does
  not send the same values back.

The second step counts the focused field's unsent edit as sent.

- **The interleaving.**
  1. The FRA's level shows −12.5 dBFS, which the gateway holds. The user clicks into the field and types −20. The
     field has the focus, so nothing is sent yet; its `input` events keep −20 as the level in dBFS (`levelFields`).
  2. A state arrives while the field still has the focus. The gateway sends one at least once a second, and after
     every change from any page. `followSettings` leaves the focused field alone, then sets `settingsSent` to the form
     as it stands, with −20 in it.
  3. The user leaves the field. Its `change` event calls `sendSettings`, which finds the form equal to `settingsSent`
     and sends nothing.
  4. The next state still carries −12.5. The field no longer has the focus, so −12.5 goes back into it. Nothing is
     said, and a run started now plays −12.5 dBFS, which the field shows.
- **The reproduction.** `scripts_archive/settings_follow_race/repro_fra_level_revert.py` runs a copy of the FRA page's
  check harness (`fra_page_check.js`) with these steps inserted: the blur sent no settings message, and the field read
  −12.5 after the next state. `repro_other_pages.py` does the same on the other two pages: a Settle time typed on the
  Sweeps page (300 ms over 200 ms) and the band power's lower edge on the main page (250 Hz over 100 Hz) were not sent
  either, and were back at 200 ms and 100 Hz after the next state.
- **How likely.** An edit that keeps the focus for less time than the gap between two states (a click on the field's
  arrows, which sends at once, or a value typed and ended with Enter or Tab within the second) gets through; one that
  takes longer, as typing a value usually does, is lost. That matches "sometimes". Every field of the three forms is
  exposed, not only the level; the level is the field typed most often.
- **What it does not touch.** The other pages keep no "last sent" text made from a form with a focused field in it:
  they send a field, or a small group of fields, when it changes (the Generator, the Lock-in, the Impedance and
  Calibration pages; read in the code, not reproduced), or rebuild a layout that has no field being typed in (the
  Meters page's layout).

## RACE-14. A state sent before the gateway read a change puts the old value back, and the next change sends it

- **The interleaving.**
  1. The user sets the FRA's level to −18 dBFS and leaves the field; the page sends the whole form with −18.
  2. The gateway had already built a state, with −12.5, before it read that message, and the state arrives after the
     page sent it. The field does not have the focus, so −12.5 goes back into it, and `settingsSent` becomes the form
     with −12.5.
  3. The gateway reads the message and keeps −18; its next state brings −18 back into the field.
  4. If, between steps 2 and 3, the user changes another field (the points, say), the page sends the whole form, with
     −12.5 in it, and the gateway keeps −12.5 once it has read that message. The level the user set is lost, again
     without a word. A Run pressed between steps 2 and 3 plays −12.5 too, since Run reads the field.
- **The reproduction.** `repro_fra_level_revert.py`'s second scenario: the level −18 was sent, a state with −12.5 put
  −12.5 back into the field, and the change of the points that followed sent `level_dbfs` −12.5.
- **How likely.** The window is the time from the gateway building a state to it reading the page's message, a few
  milliseconds on one computer, and a state must fall in it; most changes never meet one. The pages that send their
  whole form (the FRA, the Sweeps page, the main page's views and, from reading the code, the Meters page's layout,
  which `applyLayout` rebuilds from a stale state in the same way) can lose a change this way. The pages that send a
  field on its own only show the old value for one state's time, then the new one; those that send a small group (the
  Impedance page's resistor: its ohms, its extra part and that part's value) could send a stale member of the group
  back with the next change in it (read in the code, not reproduced).

## The fixes: their design, and the choices to make

The user asked for the findings to be fixed. Seven of the fixes have one sensible design, given below with what it
changes. Four leave a real choice (RACE-1, RACE-4, RACE-5 and RACE-9). For each of those, the options are laid out with
what can happen under each, and a recommendation.

**The user's choices:**
- RACE-1: option C, the end-of-file flag carries the number of the flush it belongs to.
- RACE-4: option C, the engine counts the starts and stops it has posted but not yet applied.
- RACE-5: option B, the late execution stays, and after a timeout the gateway reads the engine's tone and source
  states again and corrects the page.
- RACE-9: option A, the engine refuses the reopen when the render thread does not let go in time.
- RACE-12, found while fixing and asked about after RACE-1 to RACE-11 were done: option A, the poll recognises a
  record that a later command has taken and answers "result lost" at once.

*Table 6. Where the fixes stand; each fix is committed on its own, its commit message naming it.*

| Finding | Status |
|---|---|
| RACE-1 | fixed (option C): the feeder writes `eof` as 1 plus the flush number (`playback_eof_mark`), the render thread takes it only for the last flush it has done (`playback_eof_holds`), header version 2; command_checks reproduces the seek near the end (5 blocks with the old end of file: starved, not ended) and arb_stream_check checks the feeder's tag; Windows build with its checks passes |
| RACE-2 | fixed: the main loop compares the tone's grid (its step and its phase at output index 0) with the trigger's, so a change of level alone changes nothing; a new grid, or a new Delta (code 35), is written into the running scope (`live_scope_follow_generator`), which keeps its settings, Stop, Single's held trace and its queue and restarts only the average, and into the recording trigger; a busy reference is read again at the next pass (`gen_commands_tone_reference`'s `busy`); core_checks checks it; interfaces.md codes 30 to 38; Windows build with its checks passes |
| RACE-3 | fixed: the command thread checks for a stop again before it posts a tone or source start ("Stopped while starting."), and every posted change carries the stop the render thread had applied when the command was taken (`gen_commands_accept`, `GenCommand::stop_gen`); the render thread drops older tone, source and FRA starts and counts them (`dropped_by_stop`), which the engine's console reports; command_checks checks the drops and a start after the Stop; interfaces.md Section 6; Windows build with its checks passes |
| RACE-4 | fixed (option C): code 43 counts the source starts and stops the command thread has posted but the render thread not yet applied (`gen_commands_playing`; forgotten at an urgent stop, `gen_commands_forget_posted`); command_checks checks it; interfaces.md code 43; the full Windows check runs of the later fixes (RACE-2, RACE-8, RACE-9) passed with it, the checks that need the engine's names free included |
| RACE-5 | fixed (option B): a command that got no answer in time leaves its tone or source in doubt (`kCmdNoAnswer`, engine_link; `note_answer`, generator.cpp), and the next answered code 43 sets them as the engine has them (`follow_engine`; a file started late with nothing feeding it is switched off); option B needed one engine addition, since nothing reported the tones: code 43's results[3] gives them, counted as RACE-4 counts the sources (`gen_commands_tones_playing`); command_checks and gen_check check it; interfaces.md code 43; the full Windows check runs of the later fixes (RACE-2, RACE-8, RACE-9) passed with it, the checks that need the engine's names free included |
| RACE-6 | fixed: at arming only the records whose first trigger lies before the arming index are taken as seen (`trig_seen_at_arming`, trigger_events.cpp; recorder_main.cpp); rec_trigger_check checks it offline, and its chain with the recorder program passes; Windows build with its checks passes |
| RACE-7 | fixed: a finished event leaves the armed loop's list at once and its writers are joined once each says it is done (`rec_writer_done`, recorder_core.cpp; the draining list, oldest first, in recorder_main.cpp); recorder_check checks the done flag behind a stalled disk, and rec_trigger_check's chain with the recorder program passes; the armed loop behind a slow disk is not exercised by a check; Windows build with its checks passes |
| RACE-8 | fixed: the trigger keeps the grid before a change and its switch index, the change's output index plus Delta (`prev_*`, `switch_index` in TriggerConfig, set by `switch_generator_reference` in engine_main.cpp); `trig_generator_next` uses the old grid before the switch and none when the tone had not played; the render thread publishes a stop's output index; a second change before the first reaches the input keeps only the latest previous grid; dsp_checks checks a change, a start and a stop; interfaces.md codes 30 to 38; Windows build with its checks passes |
| RACE-9 | fixed (option A): when the render thread does not finish a block within 1 s while the pass-through's input is taken back, `pass_detach` puts the old input back and the input is not closed; the reopen is refused with "The output is busy: try again." (code 60; Enhancements off undoes its registry change), at shutdown the input closes after the render thread has ended, and the console reports the stalled render thread (also when the pass-through takes a new input); pass_checks checks the put-back; the refusal itself needs a stalled render thread and is not exercised by a check; interfaces.md code 60; Windows build with its checks passes; the same rule later applied to the FRA's two waits on the render and capture threads (`await_output`, `read_window` in `fra_run.cpp`) |
| RACE-10 | fixed: the room check and the reservation in one compare-and-swap, in `command_submit` (command_ring.h) and in the Python client's `Engine.command` through the helper library's new `scm_cas_u64` (ABI version 2), described in interfaces.md Sections 4 and 7; Windows build with its checks, `engine_client_check.py` and `engine_results_check.py` pass |
| RACE-11 | fixed: a release fence after the count's store in `ring_publish` (ring.h) and `blocks_append` (block_log.h); Windows build with its checks passes |
| RACE-12 | fixed (option A): `command_poll` and the Python client's `Engine.command` answer `CS_LOST` (255, never stored) at once when the record's seq is no longer theirs, before or after the copy, so a lost result no longer waits out the timeout and a torn copy is never taken; the gateway replies "result lost: later commands took its record" and keeps the tone or source in doubt as for RACE-5; command_checks counts lost results apart from wrong ones and checks a reused record directly, gen_check a lost source answer; interfaces.md Section 4; Windows build with its checks passes, and 64 runs of command_checks, four and eight at once, all passed (none lost a result, the machine being quieter than when the failures were seen) |
| RACE-13 | fixed (option 13-A, with 14-A and 14-B): `frontend/web/follow.js` (`ScmFollow.form`) keeps what the gateway was last seen to hold, so a field typed while a state came is not counted as sent and goes at the blur; on the FRA, Sweeps and main pages (`fra.js`, `sweeps.js`, `app.js`); fra_page_check, sweeps_page_check and page_logic_check type with the focus, deliver a state and check the message sent at the blur and the field after the next state; all 27 page checks pass |
| RACE-14 | fixed (options 14-A and 14-B): on the same three pages a field sent is held against a state that does not show it yet, for up to 3 s, and a change sends only the fields that differ from the gateway's; the Meters page's layout is held the same way, and the Impedance page sends a resistor's member alone; the four check programs deliver a stale state with the clock stopped and check the field and the next message; all 27 page checks pass |

### The fixes with one design

- **RACE-2, the generator trigger's reference.** The main loop compares the trigger's grid instead of the published
  index: the tone's step, and the phase the grid has at a fixed index. A change of level alone republishes the reference
  at a new index but leaves the grid where it was, so nothing happens. When the grid really moves (a new frequency, or
  the tone starting or stopping), the new grid is written into the running detector, and the scope's settings, Stop
  and Single are left as they are. The average starts again only then, as now on a new trigger.
  - **For the user:** a stopped scope stays stopped, and a held Single trace stays, whatever the generator does. A
    running scope keeps its average through level changes, where it now starts again on each one.
  - **What can happen:** nothing new; the detector's other state (holdoff, pre-trigger, queue) is kept, as it is for a
    level change of an edge trigger.
- **RACE-3, a start after Stop.** Two parts:
  - The command thread checks for a stop again right before it posts a built source or tone, and refuses with "Stopped
    while starting." if one came; the page shows that reply.
  - As a backstop for a stop that comes in the microseconds after that check, each posted change carries the stop count
    the command thread saw when it accepted the command, and the render thread drops a start or rebuild whose count is
    older than the stop it has applied (it alone writes that count), counting it in a new "dropped by Stop" field.
  - **For the user:** Stop always wins. A start pressed together with Stop either fails with that reply or is dropped.
  - **What can happen:** a start dropped by the backstop was answered "ok" before the drop; the gateway marks every
    source off at Stop anyway, so the page agrees with the engine once the Stop has gone through.
- **RACE-6, triggers at arming.** The armed recorder takes as seen only the records whose first trigger lies before
  the arming index (`trig_seen_at_arming`, `trigger_events.cpp`), and lets the join examine the rest of the slot.
  The join already starts events only for triggers at or after the arming index (`trigger_events.cpp`, line 49).
  The first design took as seen only the records older than the oldest one in the slot; with a full slot, the
  records before the arming that left the slot by the next reading would then have been counted lost.
  - **For the user:** a trigger right at arming starts an event.
  - **What can happen:** a burst of triggers that began before arming and goes on after it still starts no event: its
    first trigger is before arming. That is the behaviour now, and it is kept.
- **RACE-7, the armed recorder's stall.** A finished event is removed from the loop's list at once; its writer threads
  move to a list of their own, which the loop checks each pass without waiting and joins once each writer has said it
  is done (a flag set under its lock at the end of its thread). The armed recorder's exit joins all of them.
  - **For the user:** a slow disk no longer costs trigger records or the frames of an overlapping event.
  - **What can happen:** several finished events may be writing at once, which uses more memory for their queues while
    the disk is slow; each queue keeps its own limit.
- **RACE-8, a new reference before it reaches the input.** The reference keeps its switch index $s = i_0 + \Delta$ and
  the previous reference. The detector uses the previous grid for input frames before $s$, and the new one from $s$ on;
  when the tone has just started (no previous grid), it gives no trigger before $s$.
  - **For the user:** no misaligned trace or ghost at a frequency change or a tone start.
  - **What can happen:** if $\Delta$ is unknown (no alignment), the switch uses the same delay the trigger already uses,
    so it is as good as the trigger itself.
- **RACE-10, two clients taking one slot.** `command_submit` reserves with a compare-and-swap loop that checks the space
  inside the loop; the Python client does the same through a new 64-bit compare-and-swap in `shm_access`.
  - **For the user:** nothing visible.
  - **What can happen:** a client spinning on a full ring keeps trying, as it waits now.
- **RACE-11, the ring's ordering on ARM.** A release fence right after the count store in `ring_publish` and in
  `blocks_append`.
  - **For the user:** nothing on x86, where the fence compiles to nothing; correct samples on ARM.
  - **What can happen:** one barrier per publication on ARM, a few nanoseconds each.

### RACE-1: how the end-of-file flag and a seek's flush meet

The problem in plain terms: when a file has been read to its end, the feeder raises the flag "no frame follows the ones
in the ring". A seek empties the ring and refills it from a new place, so the flag no longer holds, but the feeder can
only lower it after it hears that the ring was emptied. In that gap the render thread sees "end of file, ring empty" and
ends the playback.

*Table 2. The options for RACE-1.*

| Option | How it works | What can happen | Changes |
|---|---|---|---|
| A. The render thread lowers the flag as part of the flush (recommended) | When the render thread empties the ring for a seek, it lowers `eof` before it reports the flush done. The feeder raises `eof` only from its own filling, which waits for the flush, so the two never write it at the same time | Nothing seen by the user. The feeder's own lowering after the flush stays, redundant and harmless | The engine only; the meaning of `eof` gains "lowered by the flush", written into interfaces.md |
| B. The feeder lowers the flag before it asks for the flush | One line in the gateway's seek | Before it sees the flush, the render thread can see `eof` lowered with only the file's last frames in the ring: it then counts one underrun that is not real and ramps out a block early. Old audio is being dropped for the seek anyway, so this is heard as nothing, but the underrun count, which the page shows, rises by one | The gateway only |
| C. The flag carries the number of the flush it belongs to | The feeder stores the flush number with `eof`; the render thread ends only on an `eof` of the current flush | Nothing seen by the user | The playback header's `eof` changes meaning (a number, not 0 or 1), in both programs, and in interfaces.md |

Option A is recommended: it closes the gap where it opens, needs no new field and has no side effect.

### RACE-4: a status read before the render thread has applied a start

The problem in plain terms: the gateway asks the engine once a second which sources play, and marks a source ended when
it is missing from the answer. A source started just before the question may not be in the answer yet, because the
render thread takes queued changes only at its next block, 5 to 20 ms later.

*Table 3. The options for RACE-4.*

| Option | How it works | What can happen | Changes |
|---|---|---|---|
| A. A "settled" flag (recommended) | The status reply also says whether the render thread has taken every change posted so far (its `tail` has reached the `head`). The gateway updates its sources only from a settled reply | When a change is in flight, the gateway's view waits for the next poll, a second later: a source that ended in the same second as another was started is shown ended a second late. Nothing waits in the engine | A fourth result in the status reply; the gateway's check; interfaces.md |
| B. Wait, then the flag | The engine answers only once the render thread has taken every posted change, for at most 50 ms; if it has not by then, the reply says "not settled" as in A | As A, but rarely late. The engine's command thread waits up to one render block on each status poll, so a command sent right after it waits as long; with a stalled render thread every poll costs 50 ms | As A, and a wait in the engine |
| C. Count the posted starts as playing | The engine adds the sources it has posted but not yet applied to the answer | Gets the common case right, but must also track posted stops, and a start dropped by Stop (RACE-3) would be shown playing for a second | The engine keeps a second record of what it posted |

Option A is recommended: it cannot be wrong, costs nothing in the engine, and the one-second delay it can add is the
poll's own period.

### RACE-5: what a command that timed out should do

The problem in plain terms: a client waits a limited time for the engine's answer (2 s for most commands). If the
engine is held up longer, by a device reopen for example, the client gives up, but its command stays queued and the
engine carries it out later. The page and the engine then disagree: a tone the page shows as off plays, or starts
after Stop.

*Table 4. The options for RACE-5.*

| Option | How it works | What can happen | Changes |
|---|---|---|---|
| A. The client withdraws a command the engine has not begun (recommended) | Two new states for a command record: running and withdrawn. The engine marks a record running with a compare-and-swap before it executes it, and skips a withdrawn one. On a timeout, the client marks the record withdrawn with a compare-and-swap: if that succeeds, the command never runs and the reply says "not executed: the engine was busy"; if it fails because the engine has begun it, the client goes on waiting for its answer | A command sent while the engine is busy is dropped with that message, and the user does it again. A command the engine has begun is always waited for, so a long one (a reopen) holds the gateway's command lock until it ends, and other commands of the gateway wait behind it, as they do now during its first 2 s | The command record's states in the engine, the gateway and the Python client; interfaces.md |
| B. Keep the late execution, and read the engine's state again | As now, the command may run late; after any timeout, the gateway asks the engine for the tone and source states once it answers again, and corrects the page | The page catches up, but the late command still takes effect: a tone can start after the user gave up on it, or after Stop | The gateway only |
| C. Longer timeouts | Raise the limit, say to 15 s | Fewer cases, not none; a page waits that long for an answer | One constant |

Option A is recommended: every command then either runs and is answered, or never runs, which is the only way the page
can stay true to the engine.

### RACE-9: an input reopen while the render thread still holds the old input

The problem in plain terms: before the input closes, the render thread must stop reading it. The engine waits up to a
second for the render thread to finish a block; if it does not, the engine now closes the input anyway, and a render
thread that wakes up later reads memory that is gone.

*Table 5. The options for RACE-9.*

| Option | How it works | What can happen | Changes |
|---|---|---|---|
| A. Refuse the reopen when the render thread does not let go in time (recommended) | If the wait times out, the engine puts the old input back, keeps everything open, and fails the command with "The output is busy: try again."; at shutdown it skips unmapping, since the process ends anyway | In the rare case, the user's device change fails with that message and is tried again; nothing is unmapped under the render thread | The engine only |
| B. Close later | On a timeout, the engine keeps the old input's mappings in a list and closes them once the render thread has moved on | The reopen always goes through. The pass-through's input points into the input slot's own record, which the reopen rewrites, so the old input would need copies of its views as well: more code in the render path | The engine; more state to keep |
| C. Wait without a limit | The engine waits until the render thread finishes a block | A render thread that never returns, a hung driver for example, would hang the engine's command thread too, and the gateway would see the engine as dead | The engine only |

Option A is recommended: the case is rare, the refusal is safe and visible, and it needs no new state.

### RACE-12: a result whose record has been reused

The problem in plain terms: a finished command's record is free for the 256th command after it, whether or not its
client has read the result. A client held up that long waits for its timeout, and in a rarer case takes another
command's result. RACE-12 lay outside the fixes agreed first; the user then chose option A.

*Table 7. The options for RACE-12.*

| Option | How it works | What can happen | Changes |
|---|---|---|---|
| A. The poll recognises a reused record (recommended) | `command_poll` and `Engine.command` read `seq`, copy the record, and read `seq` again. A `seq` past $n + 1$, before or after the copy, means a later command has taken the record, and the poll answers at once with a new status, "result lost" (a return value only, never stored in the ring) | The client says at once that its command ran but its result was overwritten by later commands, instead of waiting 2 s and saying the engine did not answer. A torn result can no longer be taken. The result itself is still lost, so the page is corrected as after a timeout (RACE-5). The check counts lost results apart from wrong ones and fails only on wrong ones | `command_ring.h`, `engine.py`, the gateway's text for the new status (`engine_link.cpp`), the check, interfaces.md. No change of layout |
| B. A record is reused only after its client has read it | The client marks its record read. A reservation waits for that mark on the record it would take, and takes the record anyway after a time limit, for a client that died | No result is lost while its client lives. A client that is held up holds back every other client once the ring has wrapped round to its record, for up to the time limit | The record's layout (a read mark), `command_submit`, both clients and the abandon logic; the ring's version and interfaces.md |
| C. A larger ring | 4096 records instead of 256; the mapping grows from 64 KiB to 1 MiB | A client must be held up 16 times longer. Both forms stay possible | One constant; the mapping's size in interfaces.md |
| D. Only the check is changed | The check's clients pause between commands, or the check reports lost results without failing | The check stops failing on a loaded machine. The behaviour in use stays as described above | The check only |

Option A is recommended: it costs one more load per poll, closes the torn copy, and replaces a misleading timeout with
a clear message.

### RACE-13 and RACE-14: the forms that follow the gateway

The problem in plain terms: a page counts a value as sent when it has only been typed (RACE-13), and takes a state the
gateway built before reading the page's change as newer than the change (RACE-14). The fixes are in the three pages'
JavaScript; the gateway, the engine and the messages stay as they are.

*Table 8. The options for RACE-13 and RACE-14.*

| Option | How it works | What can happen | Changes |
|---|---|---|---|
| 13-A. "Last sent" from the gateway's values (recommended) | After following a state, the "last sent" text is made from the form with each skipped field (the one with the focus) given the gateway's value, not the typed one | A typed value always differs from it, so the blur sends it. Nothing else changes: a form the gateway already holds is still not sent back | `followSettings`, `followSetup`, `followView`; one check per page that types with the focus, delivers a state and blurs |
| 13-B. Send while typing | Each `input` event sends the form, perhaps after a pause of 300 ms | Values half typed reach the gateway and every other page ("-2" on the way to "-24"), and a preset saved then keeps them; more messages | The three pages' input handling |
| 14-A. Keep a sent value until the gateway shows it (recommended) | The page keeps each field it sent, with its value and the time. A state that still shows the old value for that field leaves the field alone; once the state shows the value sent, or 3 s have passed (another page or a preset changed it since), the gateway's value is followed again | The stale state no longer puts the old value back, so neither a Run nor the next change can take it. If the gateway never takes the value (none of these forms refuses one today), the field shows the gateway's value after 3 s | The three pages' follow and send functions, and the Meters layout's `applyLayout`; checks with a stale state |
| 14-B. Send only the fields that changed (recommended with 14-A) | The message carries only the fields that differ from what the gateway was last known to hold, which the gateway's merge already accepts (`jmerge_typed`, `jmerge_keys`) | A stale value in a field the user did not touch is never sent back, from this page or from a second page open on the same form. Alone, it does not stop the field showing the old value for one state | The three pages' send functions; the checks that expect the whole form (fra_page_check's "a changed field sends the whole setup", the Sweeps and main page's likewise) |
| 14-C. A revision echoed by the gateway | The gateway counts the changes to each form and the state carries, per page, the number of the last change it applied from that page; the page ignores a state older than its last send | Exact, with no time limit, but the state and the messages change | The gateway's three handlers and the state, interfaces.md, the three pages |

13-A with 14-A and 14-B are recommended: they stay in the pages, they close both interleavings, and 14-B also covers two
pages open on the same form. The user chose them, on all the pages concerned; Table 6 says where they stand. The
reproduction scripts (`scripts_archive/settings_follow_race/repro_*.py`) were written against the check harnesses as
they were before the fix; the checks that now take their place are in the harnesses themselves.

## What was checked and found correct

- **Ring and stream lifetimes.**
  - Each stream mapping gets a new name for each opening (the process, its start time and a generation), created
    exclusively. A mapping is never reinitialised in place.
  - Readers re-key on the name and generation.
  - Closing unmaps without truncating, so a reader's old view stays valid until it closes it. A reader ahead of a
    count gets no frames and keeps its place.
  - In the gateway, every reader is used under the gateway's lock, and each has its own state. Tasks that release the
    lock open their own mappings. The recorder's writer thread never touches a mapping, and it is joined before the
    mapping closes.
- **Block records.** A block's record is published before its samples, and readers acquire the sample count before
  the record count. Overwritten records are dropped after the copy, and absolute indices prevent a record from being
  taken for another.
- **The lossless hold of the playback ring.** The writer acquires the read count, and the reader stores it with
  release after its copy. The hold is used by the playback ring alone.
- **The seqlocks.** Each has a single writer:
  - the main thread for the state record, the device list and the input controls;
  - the render thread for the tone and source references;
  - the engine for its directory.

  Every reader retries and checks its copy.
- **The triggers.** Every piece of the scope's and the recording trigger's state is owned by the engine's main loop,
  and the capture thread only writes the rings. Indices are 64-bit absolute frame numbers, so the ring's wrap does not
  reach the trigger arithmetic. A trace whose frames were overwritten before it was copied is dropped:
  - Single re-arms;
  - the persistence counts it as lost;
  - the average counts it as skipped.
- **The results slots.** The writer and the gateway's reader use a two-buffer sequence count with checks on both
  sides, so a reader cannot take a torn result or a reused buffer. Each slot has one writer, and the FRA worker hands
  its slots over by joining.
- **The command channel.** Records are claimed atomically, and the engine reads a record only after its sequence
  number is published. Replies are matched by record number, so a late reply cannot be taken for the next request
  (RACE-5 is about its side effects, not its matching). The generator's queue has one producer (the command thread)
  and one consumer (the render thread). A refused post leaves its memory with the poster, and an accepted one hands it
  to the render thread, which returns it through the retire queue.
- **Formally racy, correct in practice.** The copies inside the seqlocks, the results slots and the lossy ring reads
  overlap the writer's stores, which C++ calls a data race; the fences and the checks after the copy discard any torn
  copy, as the code's own comments say (`ring.h`, lines 187-189; `seqlock.h`, lines 4-5).

## Appendix A: reported during the reading, not re-checked line by line

These came up while the code was read but were not traced again at every line. They are smaller than the findings
above.

- **Playback, end of file.** The render thread loads the write count before `eof` (`generator.cpp`, lines 787-788). With
  the ring nearly empty at the file's end, the last frames can be played as unramped zeros and picked up a block later.
- **Playback, seek position.** The seek stores its new position in two fields one after the other (`stream_play.cpp`,
  lines 201-202), and the status reads them in two steps, so one status message can show a wrong position.
- **Recorder, pre-trigger.** The pre-trigger's first frame is fixed before the event's files are created. If that takes
  more than about 0.1 s, the first frames are overwritten; they are written as zeros and listed as missed, but the
  sidecar's pre-trigger length still counts them.
- **Gateway, Single.** A settings change while Single waits can let a trace of the old settings be taken as the shot,
  since scope results carry no settings tag. The persistence and X-Y slots have one; the scope slot does not.
- **Persistence, breaks.** A trace handed out during a poll is checked against the breaks seen so far in that poll, so a
  trace across a gap that the poll reaches later can be counted into the persistence (`live.cpp`, lines 684-685 and
  928-931).
- **Recording trigger after an input reopen.** The trigger stays on with no recorder, because the reopen changes its
  generation and the gateway's later turn-off names the old one. This costs a little CPU.
- **Command thread, abandonment.** It takes the time once per pass, so after a long command a record unwritten for only
  milliseconds can be abandoned as if a second had passed.
- **Engine, client slots.**
  - The engine's check of dead clients reads a slot's process id without synchronisation, so it can free a slot a
    client is just claiming.
  - A client paused for more than 3 s is reaped.
- **Engine, output reopen.** The control state is cleared with a memset on each output reopen while the capture thread
  may read its references: one bad reference phase while the tone has stopped.

## Appendix B: not covered

- The lifetimes, inside the gateway, of the readers of the stream, the results and the device list on threads other
  than the main loop.
- The events ring of the engine's log.
