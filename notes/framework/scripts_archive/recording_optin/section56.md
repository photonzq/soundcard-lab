## 56. Saving to disk as the user's choice: Start saving and Stop saving

Sections 54 and 55 made the gateway write the lock-in history and the Meters trend's log to disk as soon as it had
them. A disk filling with hundreds of megabytes that nobody asked for is a cost the user should choose, so the user
asked that both be opt-in, off by default, with Start saving and Stop saving on the pages. Of the behaviours offered,
the user chose: Stop saving keeps what was recorded for Save CSV; Start saving again continues the same recording, with
a gap in its times; and while nothing is recorded, Save CSV gives the recent buffer as before. This section gives the
states, what the buttons send, and the checks. The contract is in interfaces.md, Sections 8.2 and 19.5.

### 56.1 The states and what Save CSV gives in each

Saving is off when the gateway starts, and nothing is written to the data folder until a page's Start saving
(Figure 157). While saving, every frame of the lock-in stream, or every value of the trend's traces, goes to disk as
Sections 54 and 55 describe. Stop saving writes what was gathered in memory and keeps the files; Save CSV then gives
that recording, and the length kept is still counted back from its newest frame, so nothing ages out while saving is
stopped. Start saving again appends to the same files, and the CSV shows the time the stream ran unsaved as a gap,
unless the rules of Sections 54.3 and 55.3 start the history again in the meantime (a new capture, another data
folder). Clear CSV deletes the recording whatever the state, and leaves saving on or off as it was. While nothing is
recorded, Save CSV gives the recent buffer: the lock-in's last 10 minutes from the gateway's memory, and the Meters
trend's last hour from the page. Saving is a setting of the gateway, the same for every page; it is not kept when the
gateway stops.

![Figure 157](figures/framework_rec_states.png)

*Figure 157. Saving to disk as the user's choice: off when the gateway starts; Start saving writes to the data folder;
Stop saving keeps the recording for Save CSV; Start saving again continues it, with a gap; Clear CSV deletes it.*

### 56.2 The buttons

On the Lock-in page the strip chart's head holds Start saving, Save CSV and Clear CSV; on the Meters page the trend's
tools hold Start saving, Save CSV and Clear CSV. The button reads Start saving or Stop saving as the gateway's state
says, keeps one width so that its label's change moves nothing, and is disabled where the gateway keeps nothing on
disk. It sends `{type: "lockin", history_record}` or `{type: "meters", log_record}`, true or false. The summary of the
box below says whether the gateway is saving, and while nothing is recorded its line says what Save CSV gives. The
hover text says that saving is off when the gateway starts, that Stop saving keeps what was written, and that Start
saving again continues it with a gap.

### 56.3 What was checked

*Table 114. The checks of saving as the user's choice. All passed.*

| Check | Program | What it shows | Result |
|---|---|---|---|
| Off at the start | `lockin_disk_check`, `meters_log_check`, `files_check` | Nothing written before Start saving; the state's `history_recording` and the log's `recording` false | As expected |
| Stop keeps, Start continues | `lockin_disk_check`, `meters_log_check` | Stop saving writes what was gathered and keeps it; frames or values meanwhile not written; Start saving appends, the gap in the rows | As expected |
| The message | `files_check` | `log_record` true starts the Meters log | As expected |
| The Lock-in page | `lockin_units_check` | The button disabled without the state, its labels, the summary, the line while nothing is recorded, what each click sends, the hover text | As expected |
| The Meters page | `meters_page_check` | The same, and Save CSV writing the page's hour while nothing is recorded | As expected |
| Every other gateway and page check | all | Nothing else changed | All passed |

Not checked: the buttons with the running gateway and a live engine.
