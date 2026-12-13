## 61. A lost audio device: the engine runs on, the results stay, Reopen brings the device back

Unplugging the sound card while the program runs used to end the engine. The engine noticed the lost device (WASAPI's
`AUDCLNT_E_DEVICE_INVALIDATED`, ALSA's `-ENODEV`) and stopped in order, but it said only "a stream ended (input -1,
output 1)", the gateway saw only a heartbeat that stopped and a directory that went, and the pages showed "no engine
running". Every result on the pages' plots went with the engine's results mapping, and the launchers that stop both
programs when one ends (`start.sh`, the package's `soundcardlab`) took the gateway and the pages down too. The user
asked for a graceful end with a message to the pages, then for the saved data to stay exportable, and chose, of the
designs offered, to keep the engine running: a lost device closes nothing but its own stream's thread, the pages say
which device and what to do, every result stays where it was, and the stream comes back when the device is chosen
again. This section gives the behaviour, how it is shown, how it is checked without unplugging anything, and the
choices left open. The contract is in interfaces.md, Section 8.12.

### 61.1 What the engine does with a lost stream

When a stream's loop ends while the engine runs, with a lost device (`LOOP_DEVICE_LOST`) or another failure
(`LOOP_ERROR`), the engine no longer leaves its main loop. It joins the stream's thread and leaves the stream's slot
open in the state `ST_DEVICE_LOST` or `ST_ERROR` (which the shared layout always had and nothing set), so that the
stream's mapping, the results mapping and the live processing stay as they were: the scope, the spectrum, the
measurements, the lock-in, the meters and an FRA table hold their last values, and every download, snapshot and log
keeps answering (Figure 159). A running FRA is cancelled, since it can measure neither without its input nor without
its output; after a lost output the tones and sources are let go. The commands that play something (the tone, the
sources, the generator filters, the controller, the FRA) ask whether the output is running, not only open, and are
refused with "output device disconnected" (a command's reply holds 31 characters); the FRA is also refused
while the input is lost. The engine prints
which device was lost and what to do: "the input device was disconnected (<device>, code 0x…): the engine keeps
running with the results it has; reconnect the device and reopen the input, or choose another". The platform's loop
writes the event `EV_DEVICE_LOST` with the code as before.

Code 60 (`INPUT_REOPEN`) and code 64 (`OUTPUT_REOPEN`) reopen a lost stream as they reopen a running one: they close
the slot and open the endpoint again, the lost one when no other is named. A reopened input creates a new results
mapping, so the results kept since the loss are replaced; a reopened output makes the generator again.

![Figure 159](figures/framework_lost_states.png)

*Figure 159. A stream and its device: a lost device leaves the stream's slot open in "device lost" with every result
kept and the engine running; Reopen (codes 60 and 64) opens the device again, and only a reopened input replaces the
results kept.*

### 61.2 How the pages show it

The gateway reads each stream's state from the engine's state record. While the input or the output is "device lost"
or "error", its status, shown in every page's header at the level "error", names the device: "the input device was
disconnected (<device>)", "the output device was disconnected (<device>)", or both; its detail, the status's tooltip,
says that the engine keeps running with the results it had, so that every result, log and snapshot can still be saved,
and that the device comes back with Reopen in the main page's Input or Output panel, or with another device chosen
there. This status comes before the input's other conditions (a silent input, breaks in the input). The main page's
Input and Output panels and the Generator page's output have a Reopen button beside "Refresh the device list",
enabled only while that stream is lost or failed. It sends the stream in the mode shown on the same device (the page's
device list cannot do that: the lost device is still the one selected, so choosing it again changes nothing). The
input's Reopen first asks, since the results kept since the loss are replaced: "save what you need first".

### 61.3 Checked without unplugging anything

The environment variable `SCM_TEST_DEVICE_LOSS=input:S` or `output:S` makes the engine end that stream S seconds
after its start exactly as a lost device ends it: the stream's thread is stopped, the event `EV_DEVICE_LOST` written
and the loop's end set to `LOOP_DEVICE_LOST`, so that everything after the platform's own detection runs as for a
real unplug. The platform's detection itself (the codes above) is unchanged and is checked by unplugging the device.

*Table 118. The checks of a lost device. All passed.*

| Check | Program | What it shows | Result |
|---|---|---|---|
| The input lost | `device_loss_live_check.py` | The input turns "device lost" while the engine keeps beating; the status names the device as an error and its detail says Reopen; the scope's, the spectrum's and the measurements' CSV still download; Reopen brings the input back to "running" and the status off "error" | As expected |
| The output lost | `device_loss_live_check.py` | The output turns "device lost"; the status names it; a tone is refused with "output device disconnected"; Reopen brings the output back | As expected |
| The engine's own words | `device_loss_live_check.py` | The engine's log names the lost device, says it keeps running, and stops only at the check's own shutdown | As expected |
| The main page | `page_logic_check.js` | Reopen disabled while both streams run, enabled for the lost one only, asking first for the input, sending the stream in its mode on the same device, disabled again once both run | As expected |
| The Generator page | `generator_page_check.js` | The output's Reopen, disabled while the output runs, enabled once it is lost, sending the output in its mode on the same device | As expected |
| Every other check | all | The engine's diagnostics, every gateway check program and every page check | All passed |

Not checked by a program: the platform's detection of a real unplug, which the user checks by unplugging the device.

### 61.4 Choices made, which the user may change

*Table 119. The choices made for a lost device.*

| Choice | Made | Other cases |
|---|---|---|
| What a lost device ends | Its stream's thread only; the engine runs on (the user's choice) | The engine stops, the gateway runs on and keeps a snapshot of the last results |
| Bringing the device back | Reopen on the pages, or another device chosen there | The engine tries the same device again every few seconds and reopens it by itself |
| A running FRA | Cancelled; the points it had published stay in its result | Paused and resumed after a reopen |
| The results after a reopen of the input | Replaced by new ones, after the page's question | Kept beside the new ones until the next snapshot |
