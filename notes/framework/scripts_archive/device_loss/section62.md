## 62. An engine without an audio device, and a device opened from the pages

Section 61 kept the engine running when a device is lost, and brought the device back with Reopen. Two cases were
left: an engine started while the interface is unplugged, which still stopped at once ("capture stream: …"), and an
engine with no stream at all, for which codes 60 and 64 answered only "no input stream" or "no output stream", so
that a page could not pick up an interface plugged in later. The user asked that the engine pick up a new interface,
or rescan for the old one, by hand; this section gives what was built for that. Picking a device up by itself, as it
arrives, was not asked for and is left open (Table 119).

### 62.1 The engine

At the start, an endpoint that cannot be found (an index that names none, or no default endpoint) or cannot be opened
no longer ends the engine. It says which and what to do, for example "capture endpoint: no capture endpoint 99 (found
3); the engine runs without an input; plug the device in, refresh the device list and choose it on the main page", and
runs on without that stream: the command ring, the device list, the heartbeat and every page's controls work. Code 60
(`INPUT_REOPEN`) and code 64 (`OUTPUT_REOPEN`) now also open a stream when none is open: on the endpoint the command
names, or on the system's default when it names none, with everything a reopen sets up (the live processing and the
results mapping, the pass-through, the device list's marks and the input's controls for an input; the generator for an
output). They answer as a reopen does ("input shared, raw", "output shared", …), or "open failed; no input" and "open
failed; no output"; an open that fails does not fall back to another endpoint, since none was open before. The input's
stream structure starts cleared, so that an engine without an input holds no stale endpoint.

### 62.2 The pages

With no input open, the gateway's status reads "no input device open", at the level "warning", its detail saying to
plug the device in, press Refresh the device list in the main page's Input panel and choose it in its Device list.
Choosing a device in the Device list opens it, as it always reopened one. Because a list whose only device is already
the selected one changes nothing when it is chosen again, the button of Section 61 also opens the device selected when
no stream is open: it reads "Open" then and "Reopen" after a loss, keeps one width so that the label's change moves
nothing, and is enabled only in those two cases. It sends the device selected with its mode, as choosing it does, and
asks nothing then; after a loss the input's still asks first, since the results kept are replaced. The output's no
longer goes through the question about the tone and the sources, which nothing plays when the output is lost or absent.
Figure 159 shows the two cases beside the lost device.

### 62.3 What was checked

*Table 120. The checks of an engine without a device. All passed.*

| Check | Program | What it shows | Result |
|---|---|---|---|
| Endpoints missing at the start | `device_loss_live_check.py`, third run (`--capture-device 99 --render-device 99`) | The engine runs; the status reads "no input device open" with how to choose one; no input or output in the state; the device list offers both; the engine's log says it runs without an input and an output | As expected |
| An input opened from the list | the same run | Choosing the input opens it ("running") and results arrive (the spectrum's CSV answers) | As expected |
| An output opened from the list | the same run | Choosing the output opens it ("running") | As expected |
| The main page | `page_logic_check.js` | "Open" enabled with no input and a device in the list, opening the device selected without a question; disabled with an empty list; "Reopen" after a loss, sending the device selected | As expected |
| The Generator page | `generator_page_check.js` | The output's button sends the device selected with its mode | As expected |
| Every other check | all | The engine's diagnostics, every gateway check program, every page check, and the first two runs of the live check | All passed |

Not checked by a program: an interface plugged in while the engine runs, which the user checks by plugging it in,
refreshing the device list and choosing it.
