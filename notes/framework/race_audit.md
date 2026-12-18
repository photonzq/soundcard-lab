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
