"""interfaces.md: Section 28, the input's controls (plan Section 37.9), the command table's rows 67, 68, 69 and 75, and
the layout-version note raised to version 7 (input_controls_mapping in the state record). Argument: the repository
root. Stops if a passage is not found exactly once.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"
b = p.read_bytes()
crlf = b"\r\n" in b
s = b.decode("utf-8").replace("\r\n", "\n")

rows = """| 67 | `INPUT_CONTROLS_REFRESH` | none (the engine's input) | none | `results[0]`: controls listed; `results[1]`: microphones (routes) listed | Reads the input's controls again, with PipeWire's tools and the codec's description (Section 28.2) |
| 68 | `INPUT_CONTROL_SET` | none (the engine's input) | `iargs[0]`: the control's index in the list; `args[0]`: the gain in dB, the nearest position taken | `results[0]`: the value read back, dB | Sets one control (Section 28.4) |
| 69 | `INPUT_ROUTE_SET` | none (the engine's input) | `text`: PipeWire's route name | none | Chooses the microphone in shared mode (Section 28.4) |
| 75 | `INPUT_CHANNELS_SET` | none (the engine's input) | `iargs[0]`: 0 In 1 left and In 2 right, 1 left on both, 2 right on both, 3 swapped | none | Maps the input's channels to In 1 and In 2 (Section 28.5) |
"""

section = r"""## 28. The input's controls

The gains that act on the engine's input, their kinds, the microphone in use and the input's channel mapping, shown
on the page and set from it (framework plan, Section 37.9, with the user's decisions). The engine lists them into a
mapping of its own; the gateway puts them into the state as `input_controls` and turns the page's requests into
codes 67, 68, 69 and 75.

### 28.1 The mapping

The engine creates the mapping `<prefix>-inc-<pid>-<start>` (`engine/src/input_controls.h`) of 24576 bytes and
writes its name into the state record's `input_controls_mapping` (64 bytes at 5768; the state fields are 5832 bytes
and the state record 5840 from layout version 7). One writer, the engine's main thread; a reader copies from offset
24 to the end under the sequence count at 16, as for the device list (Section 17.6).

| Offset | Size | Content |
|---|---|---|
| 0 | 64 | Header: `magic` `SCMINC01`, `layout_version` 1, `capacity` 16, `seq`, `count` (controls, at 24), `route_count` (28), `updates` (32), `mode` (40: 0 none, 1 a card opened directly, 2 PipeWire's shared input, 3 Windows' endpoint), `channel_map` (44, Section 28.5), `base_volume` (48, PipeWire's route base volume, linear, NaN unknown), `route_volume` (56, PipeWire's route volume, linear, NaN unknown) |
| 64 | 3 × 512 | The status of each outside source (Section 28.3), in the order PipeWire's tools, the codec's description, the card's mixer: `code` (32-bit signed), a reserved word, `tool` (56 bytes), `message` (448 bytes), UTF-8 and zero-terminated |
| 1600 | 64 | The card read, for example `hw:CARD=PCH` |
| 1664 | 96 | The microphone in use, in words, for example "Microphone" or "the headset microphone (Mic Jack on)" |
| 1792 | 16 × 1216 | Controls: `name` (64), `kind` (0 unknown, 1 analog, 2 digital), `place` (0 a card's mixer element, 1 Windows' endpoint level, 2 PipeWire's volume), `writable`, `db_known`, `step_count`, `value_step`, `node` (the codec node, −1 unknown), `set_by_engine`, `min_db`, `max_db`, `value_db` (64-bit floats), `where` (64 bytes: what the kind was read from), `in_path` (it acts on the microphone in use), a reserved word, `step_db` (128 64-bit floats, the dB of each position, lowest first; none when `step_count` is 0) |
| 21248 | 8 × 208 | Microphones, PipeWire's input routes: `name` (96), `description` (96), `available` (0 no, 1 yes, 2 unknown), `active`, `index`, `device` |

The source codes are 0 not used, 1 ok, 2 missing, 3 timeout, 4 failed, 5 output not readable, 6 not applied.

### 28.2 What the engine lists and sets

The engine reads the controls after the input's capture starts (at start-up and after every reopen, code 60), on
code 67, and the values alone once a second with the volume fields (Section 22.1).

- **A card opened directly (Linux, exclusive).** Every element of the card's mixer that acts on capture: a capture
  volume, or a common volume with capture channels, as the boosts have. Its range and positions come from ALSA's dB
  information. Its kind comes from the codec's description, `/proc/asound/card<n>/codec#<m>`, where each control is
  listed under the node it acts on: a pin with `Conn = Digital` digital, a pin with another connection analog, a
  mixer or selector whose inputs are analog pins analog, a converter (`Audio Input`) whose inputs all lead to digital
  pins digital, a converter with an analog input unknown, and any control of a card without a codec description
  unknown. A control on a converter takes the kind of the converter that records (a converter with a stream tag), since
  the driver moves the recording to the converter of the microphone in use and carries the control across. The
  microphone in use is the one whose jack control (`Mic Jack`, `Headset Mic Jack`, and the like) is on, or the
  internal one. On opening, the engine puts every digital control at its position nearest 0 dB (`set_by_engine` 1)
  and leaves the analog and unknown ones as it found them.
- **PipeWire's shared input (Linux, shared).** The card's controls of the source's card (`api.alsa.pcm.card`), as
  above but not writable, since PipeWire sets them; one more control, "PipeWire volume", place 2, kind unknown,
  writable, whose value is the card's gain that PipeWire's route volume gives, $20 \log_{10}(v / v_0)$ for the route
  volume $v$ and the base volume $v_0$; and the routes of the source's device as microphones. On opening, the engine
  sets the route volume to $v_0 \cdot 10^{G/20}$, where $G$ is the sum of the analog and unknown controls on the path in
  use, so that the digital ones come to 0 dB, and reads the mixer back; a digital control still off 0 dB by more
  than half a position is reported as not applied (code 6), with the values.
- **Windows.** One control, "Endpoint level", place 1, kind unknown, writable, from `IAudioEndpointVolume`
  (`GetVolumeRange`, `GetMasterVolumeLevel`); the engine never changes it on its own.

### 28.3 Outside sources and what the user is told

Every outside source has its status entry; a failure never stops the input, and its message says what failed, what
the program did instead and how to fix it, in full sentences, never a bare "failed".

- **PipeWire's tools**, `pw-dump` and `pw-cli`, run as separate processes, found on the `PATH`, each with 3 s to
  answer. Missing: "PipeWire's tool pw-dump was not found on this computer's PATH, so the program shows the card's
  gains but cannot set PipeWire's volume or choose the microphone. Install PipeWire's tools: the package pipewire-bin
  on Ubuntu and Debian, pipewire-utils on Fedora, pipewire on Arch, pipewire-tools on openSUSE." A time-out: the tool
  "gave no answer within 3 s and was stopped", with the same consequence, and "check that PipeWire runs for this user:
  systemctl --user status pipewire". An exit with an error: "ended with exit code N" or "was ended by signal N", the
  first line of its error output in quotation marks, the consequence, and the same check. Output not readable: what
  was missing from it (not JSON, no default source, the source's device or routes not found).
- **The codec's description.** Missing or unreadable: the kinds of the card's controls are then unknown, and the
  message says so and which file was read; a card without one (a USB device) is no failure, its controls being of
  unknown kind by definition.
- **The card's mixer.** A card that cannot be opened or has no capture controls: the message names the card and
  ALSA's error text.

### 28.4 Commands 67, 68 and 69

The reply (at most 31 characters) is short; the detail is in the status entries. Result codes: 1 no input; 2 no such
control or microphone; 3 the control is not writable in this mode (68) or the input is not PipeWire's (69); 4 not set,
see the status. Code 68 takes the position nearest `args[0]` (a card's control), or sets the endpoint's level, or
PipeWire's route volume to $v_0 \cdot 10^{\texttt{args[0]}/20}$, and reads the value back into `results[0]`. Code 69
sets PipeWire's route of that name on the source's device (`pw-cli set-param <device> Route`), then lists again.

### 28.5 The channel mapping

Code 75 sets which of the stream's channels become In 1 and In 2: 0 left and right as the device gives them, 1 left on
both, 2 right on both, 3 swapped. The capture thread applies it as it converts a packet into the input ring
(`ingest.cpp`), so that everything reading the input, the scope, the spectrum, the meters, the recorder, the lock-in
and the frequency response, sees In 1 and In 2 as mapped. It holds for the engine's run, across reopens, and is the
header's `channel_map`. A one-channel input keeps its channel; the code is then accepted and has no effect.

### 28.6 The gateway

The state's `input_controls` is `null` when the engine gives no mapping, and otherwise:

- `mode`: `"none"`, `"card"`, `"pipewire"` or `"endpoint"`; `card`, `microphone`; `channel_map`: `"LR"`, `"LL"`,
  `"RR"` or `"RL"`; `base_volume` and `route_volume` (numbers or `null`); `updates`;
- `total_db`: the sum of `value_db` over the controls with `in_path` and a known value, `null` when there is none;
- `controls`: for each, `index`, `name`, `kind` (`"analog"`, `"digital"`, `"unknown"`), `place` (`"card"`,
  `"endpoint"`, `"pipewire"`), `writable`, `in_path`, `set_by_engine` (booleans), `min_db`, `max_db`, `value_db`
  (`null` when not known), `steps` (the list of dB values, possibly empty), `value_step` (`null` without steps),
  `where`;
- `routes`: for each, `name`, `description`, `available` (`"yes"`, `"no"`, `"unknown"`), `active`;
- `sources`: for each of `"pipewire"`, `"codec"` and `"mixer"`, `part`, `status` (`"not_used"`, `"ok"`, `"missing"`,
  `"timeout"`, `"failed"`, `"bad_output"`, `"not_applied"`), `tool`, `message`;
- `message`: the reply to the page's last request.

The page's message is `{"type": "input_controls", "action": ...}`: `"refresh"` (code 67); `"set"` with `index` and
`db` (code 68); `"route"` with `name` (code 69); `"channels"` with `map` (code 75). The gateway refuses a request
whose fields are missing or out of range with a message naming the field, and sends nothing.

### 28.7 The page

The Input fold of the side panel carries a line `#ic-line` with the input's total gain and the microphone in use, and
a button `#ic-open`, "Gain and microphone…", which opens the non-modal dialog `#ic-dialog` (Escape and Close shut
it). The dialog holds an information icon explaining the kinds; one line for each outside source whose status is not
ok or not used (`#ic-src-pipewire`, `#ic-src-codec`, `#ic-src-mixer`, each with its room kept so that nothing moves); a
table `#ic-table` of the controls (name, kind, value, and a choice of positions or a number for a writable analog or
unknown control; "kept at 0 dB" for a digital one); the microphone `#ic-route` (a choice among the available routes in
shared mode, the microphone in use as text otherwise); the channels `#ic-channels`; the reply `#ic-reply`; and the
buttons `#ic-refresh` and `#ic-close`. The fold's summary adds the total gain.

### 28.8 Checks

`input_controls_checks` (engine diagnostics): the codec description and `pw-dump` output of the Linux test machine
read into kinds, routes and volumes; the messages for each source status; on Linux, a missing tool, a tool ending with
an error, a tool that does not answer, and output that is not JSON, each with its message. `input_controls_check`
(gateway): the state's `input_controls` from a mapping written by the check, and the page's messages turned into
commands, refusals included. `input_controls_page_check.js`: the dialog's rows, choices and source lines from a
stand-in state, and the messages its controls send. On the Linux test machine, `input_controls_live_check.py`: the
input reopened exclusively and the digital controls read back at 0 dB from the mixer; reopened shared and PipeWire's
volume read back at the base volume; an analog position set and read back; the channels swapped on a tone in one
channel.

"""

edits = [
    ("| 99 | `SHUTDOWN` |", rows + "| 99 | `SHUTDOWN` |"),
    ("- Every client: the control mapping's layout version is 6; version 6 added Windows' volume settings to the stream status\n"
     "  after its reserved word (Section 22.1), a stream status being 688 bytes and the state record 5776 bytes.",
     "- Every client: the control mapping's layout version is 7; version 7 added `input_controls_mapping` (64 bytes,\n"
     "  zero-terminated, Section 28) to the state record after `devices_mapping`, the state record being 5840 bytes;\n"
     "  version 6 added Windows' volume settings to the stream status\n"
     "  after its reserved word (Section 22.1), a stream status being 688 bytes and the state record 5776 bytes."),
    ("\n## References\n", "\n" + section.rstrip("\n") + "\n\n## References\n"),
]
for old, new in edits:
    if s.count(old) != 1:
        sys.exit("passage not found once: " + old[:70])
    s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("interfaces.md: Section 28, codes 67-69 and 75, layout version 7")
