## 107. The event ring can hand a reader a record written by two writers

The engine's event ring (Section 5) promises that a reader accepts only whole records: a record whose sequence number
matches the slot's expected event before and after the copy. A run of the engine's `core_checks` broke that promise once
in twelve runs. In its stress test, `check_events`, four writers and one reader share a ring of 1024 records, and 4 of
the 1.88 million records read had fields that disagreed with each other. This section shows the cause and how often it
arises, and sets out the ways to close it. Nothing in the engine has been changed yet. The step-by-step replay and the
stress runs are `scripts_archive/event_ring/event_ring_race.cpp`, built against `engine/src/events.h` as it is.

### 107.1 Two writers can share a slot, and the reader's check does not see the second

`event_write` reserves event $i$ with one fetch-and-add on the ring's count, stores 0 in slot $i \bmod C$'s sequence
word, writes the record's fields, and stores $i + 1$. `event_read` copies the slot when its sequence word reads $i + 1$
before and after the copy. That check finds a writer that stores 0 during the copy. Nothing, however, keeps a second
writer out of a slot whose first writer has not finished:

1. Writer A reserves event $i$, stores 0 in its slot, writes its first fields and is stopped by the scheduler.
2. While A is stopped, the other writers reserve $C$ more events. Writer B's event $j = i + C$ lands on A's slot. B
   stores 0, writes all its fields and stores $j + 1$.
3. A resumes and writes its remaining fields over B's, under B's completed sequence word $j + 1$, since A stored its own
   0 before B began.
4. A reader that copies event $j$ during A's resumed stores reads $j + 1$ before and after the copy, and accepts a record
   whose first fields are B's and whose later fields are A's.
5. A stores $i + 1$. Event $j$ is then unreadable, and event $i$ reads as a record whose first fields are B's.

Part 1 of the replay runs these steps in that order on a ring of 8 records. Event 8, read after A's later fields and
before A's last store, is accepted with `index` 1000000008 from writer 1's event 8, and with `arg0` 7 and `arg1` 5 from
writer 7's event 5. Event $i$ is accepted after A's last store with its first two fields from writer 1. The memory
ordering of each writer on its own is not at fault. The reader's check is sound for one writer per slot, and the slot
simply has two.

### 107.2 How often it arises

An overtake needs $C$ events to be written while one writer is stopped between its first store and its last. A torn
read needs more: the reader's copy of that slot must fall inside the stopped writer's remaining stores. On this computer
(8 logical processors), 300 runs of the stress test with 4 writers and 300 with 16 read 1.76 and 4.00 billion records
from the ring as it is, and none was inconsistent. The overtakes themselves were frequent, though. The claiming writer
of Section 107.3, which gives an event up exactly when it finds its slot overtaken, gave up 8464 events in the runs with
4 writers and 481 919 in those with 16. The reported failure, 4 records in one run in twelve, matches this picture of
frequent overtakes and rare torn reads.

In use, the engine's ring holds 4096 records (`engine_main.cpp`, `host_create_control`). An overtake then needs 4096
events while one writer is stopped inside its record, and the engine writes events on faults, state changes and marks,
so the risk in use is small. Still, the check fails now and then, and the ring's promise that every record it hands out
is whole does not hold.

### 107.3 The ways to close it

Table 254 sets out the four ways weighed here.

**Claiming the slot (Figure 326).** The writer reserves its event as now, then claims the slot with a compare-and-swap
of its sequence word from the value it finds to a busy value, its event number plus one with the top bit set. A writer
that finds the slot busy, or finds a newer event already complete in it, gives its own event up and writes nothing. So
at most one writer ever writes a slot's fields. The writer that finishes stores its event number plus one, as now.

- **Readers.** None changes. Every reader, `event_read` in the gateway and the tools, and the Python client's
  `events`, accepts a record only when the sequence word equals its event number plus one, which a busy value never
  does. The shared layout does not change either.
- **The cost.** One compare-and-swap per event on the slot's own cache line, in place of a plain store.
- **What is lost.** An overtaken writer gives up one event: the older one when a newer event is already complete, and
  the newer one when the older writer is still writing. The ring has wrapped by then, so a reader that far behind would
  already be missing events. `event_write` would return whether it wrote the event.
- **Results.** Part 2 of the replay shows the claim keeping writer 1's event 8 off A's busy slot and A's event whole, and
  an older writer giving its event up to a newer one that is already complete. In the 600 stress runs the claiming
  writer handed out 2.17 and 4.96 billion records with none inconsistent, and none of the last 1024 events was missing
  at the end of any run.
- **The check.** `core_checks`' test that the last 1024 events are all readable after the writers stop would allow for
  events given up near the end.

**One ring per writer thread (Figure 327).** Each writing thread gets a ring of its own, so no slot is shared, while one
count still numbers all events and the readers merge the rings by number. This keeps every event that fits a ring, but
the shared layout grows a ring per thread, and the gateway, the Python client and the tools must all merge.

**A larger ring (Figure 328).** More records make an overtake need a longer stop. It never makes it impossible, and the
stress test, with its millions of events, would still overtake.

**Waiting for the slot (Figure 329).** A writer that finds its slot busy waits until the older writer finishes. No event
is lost, but the writers include real-time capture and render threads, which could then spin behind a stopped
lower-priority writer, against the ring's rule that no writer waits for another.

*Table 254. The ways to keep two writers out of one event slot.*

| Way | Mixed records | Events lost | Layout and readers | A writer waits | Verdict |
|---|---|---|---|---|---|
| Claim the slot | None | One per overtake, after the ring has wrapped | Unchanged | Never | Recommended |
| One ring per writer | None | None beyond each ring's own wrap | A ring per thread; every reader merges | Never | Limited |
| A larger ring | Rarer | None | The ring's size | Never | Not a fix |
| Wait for the slot | None | None | Unchanged | Behind a stopped writer | Not taken |

![Figure 326](figures/framework_evring_claim.png)

*Figure 326. Claiming the slot: the writer reserves its event, claims the slot with a compare-and-swap, writes the
fields and publishes its number; when the slot is busy or holds a newer event it gives its event up. Readers stay as
they are. From `scripts_archive/event_ring/fig_event_ring.py`.*

![Figure 327](figures/framework_evring_perwriter.png)

*Figure 327. One ring per writer thread, merged by the readers: no slot is shared, but the layout and every reader
change. From `scripts_archive/event_ring/fig_event_ring.py`.*

![Figure 328](figures/framework_evring_larger.png)

*Figure 328. A larger ring: the overtaking grows rarer but stays possible. From
`scripts_archive/event_ring/fig_event_ring.py`.*

![Figure 329](figures/framework_evring_wait.png)

*Figure 329. Waiting for the slot: no event is lost, but a real-time writer can spin behind a stopped one. From
`scripts_archive/event_ring/fig_event_ring.py`.*

### 107.4 What is left to decide

- **The way.** Recommended: claiming the slot, which closes the race without touching the layout or any reader, and
  loses an event only where the ring has already wrapped.
- **Whether the events given up are counted.** The cases are: not counted, since a reader sees a given-up event as
  missing like an overwritten one; counted in the ring's header, which changes the shared layout and its readers; or
  counted inside the engine and written to its console log, with no layout change.
