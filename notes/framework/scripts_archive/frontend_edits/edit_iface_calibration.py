"""interfaces.md: Section 22, calibration in physical units (the contract of framework_plan.md, Section 29): Windows'
volume settings in the stream status (layout version 6) and the event EV_VOLUME_CHANGED; the equaliser in the input
filter's slot; the calibration file; the gateway's messages; the Calibration page; the units on the other pages. And
the layout version line of the build status. Keeps the line endings. Run from the repository root."""
import pathlib

P = pathlib.Path("notes/framework/interfaces.md")


def once(t, old, new):
    n = t.count(old)
    assert n == 1, f"expected one occurrence, found {n}: {old[:90]!r}"
    return t.replace(old, new)


SEC22 = r"""## 22. Calibration in physical units

The contract of `framework_plan.md`, Section 29, with the decisions of its Table 56. Full-scale units stay in the
engine; the engine runs the response compensation, an IIR equaliser of peaking and shelving biquads, in the input
filter's stage, and reports Windows' volume settings; the gateway keeps the calibration file, runs the procedures,
designs the equaliser and converts what the pages show. A calibration holds for one state of the interface, and
nothing here reads the interface's own controls.

### 22.1 Windows' volume settings in the stream status

The stream status (layout version 6, `engine/src/shm_layout.h`) gains, after the reserved word at 652:

| Offset | Field | Type | Content |
|---|---|---|---|
| 656 | `volume_known` | 32-bit unsigned | 1 when the endpoint's volume could be read |
| 660 | `volume_mute` | 32-bit unsigned | 1 while the endpoint is muted |
| 664 | `volume_hardware` | 32-bit unsigned | 1 when the endpoint states a hardware volume control (`ENDPOINT_HARDWARE_SUPPORT_VOLUME`) |
| 668 | `volume_changes` | 32-bit unsigned | Changes seen since the stream opened |
| 672 | `volume_db` | 64-bit float | The endpoint's master volume level, dB |
| 680 | `volume_scalar` | 64-bit float | The same on Windows' 0 to 1 slider scale |

A stream status is then 688 bytes and the state record 5776 bytes. For every open stream, capture and render, the
engine activates the endpoint's `IAudioEndpointVolume` from the stream's device and reads the level, the scalar, the
mute and the hardware support once a second on its main thread, as it lists Windows' effects (Section 17.4). When the
level or the mute changed it writes the event 20, `EV_VOLUME_CHANGED`, with the stream's slot, `index` the stream's
write count, `arg0` the mute and `arg1` the level in millidecibels as a signed 64-bit integer. The gateway adds each
stream's `volume` to the state's `input` and `output` records: `known`, `mute`, `db`, `scalar`, `hardware`,
`changes`.

### 22.2 The equaliser in the input filter's slot

The gateway designs one equaliser for each input channel that has a curve, at the input's sample rate, and loads it
with that channel's high-pass and low-pass (Section 20) as one filter: the filter's sections first, the equaliser's
after them, all within the 16 sections of codes 90 and 91, under the channel's own mask. A channel with a curve and no
filter loads the equaliser alone; a channel without a curve loads as before. When the sections do not fit, the gateway
refuses the compensation for that channel and says so. After a new sample rate or a new engine the gateway designs and
loads the equalisers again, as it does the filters. The filter slot (Section 20.3) shows all the sections; the state's
`filter` adds `compensation` (per channel `on`, `biquads`, `max_error_db`). The Filters page's analysis stays that of
the high-pass and low-pass alone.

The equaliser is designed by `frontend/scm_client/calibration.py`. Its target is $-20 \log_{10} |C_n(f)|$ (plan,
Eq. 80) on a log-spaced grid over the curve's range, with the range rule (taper to 0 dB or hold the edge value) beyond
it and the optional boost limit; its biquads are a low shelf, a high shelf and peaking sections of the Audio EQ
Cookbook's forms, whose frequencies, gains and widths `scipy.optimize.least_squares` sets so that the biquads' digital
response meets the target. The gateway adds peaking sections one at a time while the largest error exceeds the
tolerance (a setting, 0.1 dB by default) and sections remain, and keeps the result with its largest error.

Readers of the raw ring get the equaliser's response at their own frequencies from the gateway. An FRA result on the raw
input is multiplied by $H_\mathrm{eq,response}(f)/H_\mathrm{eq,reference}(f)$ ($H_\mathrm{eq,reference} = 1$ against the
generator), and its harmonic levels by $\lvert H_\mathrm{eq}(kf)\rvert/\lvert H_\mathrm{eq}(f)\rvert$; an FRA result on the
filtered input is divided by the high-pass and low-pass alone (Section 20.4), so the equaliser stays in it. The lock-in
message gives, per demodulator, the complex factor that turns its $X + iY$ into compensated physical units (Section
22.6).

### 22.3 The calibration file

The gateway keeps the calibrations in the data folder's `calibration` folder, one JSON file per state named by the user,
and the name of the one in force. A file holds `format` (`scm-calibration-1`), `name`, `note`, `created`, `f_cal_hz`
(1000 by default), `devices` (the input's and output's `id`, `name` and `rate` when made), `volume` (the input's and
output's `db` and `mute` when made), `instruments` (free text), `compensation` (`on`, `tolerance_db`), and:

- `outputs`: per channel `channel`, `k_v_per_fs`, `v_dmm`, `a_fs`, `date`;
- `inputs`: per channel `channel`, `k_v_per_fs`, `v_dmm`, `x_rms_fs`, `fs_spl_db`, `l_cal_db`, `s_v_per_pa`, `date`,
  and `curve`: `source` (`loopback`, `csv` or `mic`), `file` (the name it came from), `points` ($[f, \mathrm{dB}]$ or
  $[f, \mathrm{dB}, \mathrm{deg}]$), `range_rule` (`taper` or `hold`), `boost_limit_db` (null for none), and the
  equaliser it gave, `sos`, `max_error_db`.

Absent values are null. Each part imports and exports alone as CSV in the columns of the plan's Table 54; curves read
REW's calibration format (frequency in Hz, gain in dB, optional phase in degrees, separated by commas, semicolons, tabs
or spaces, only lines that begin with a number read, frequencies rising, at least two points), with a line
"Sensitivity $x$ dBFS" or "Sens Factor $=x$ dB" read as the microphone's sensitivity.
`GET /calibration/{part}.csv` (`outputs`, `inputs`, `spl`, `curve-<channel>`) and `GET /calibration/file/{name}.json`
download them.

### 22.4 The gateway's messages

**Page to gateway**: a message of type `calibration` with `action`:

| Action | Fields | What the gateway does |
|---|---|---|
| `tone` | `output`, `freq_hz`, `dbfs`, `on` | Plays tone 0 on that output at the peak level (code 20) or stops it (code 21), for the DMM |
| `read` | `input`, `freq_hz`, `seconds` | Takes a block of the raw input and measures the tone's rms in FS as the level sweep does (Section 21.2); answers `x_rms_fs` and `level_dbfs` |
| `set_output` | `output`, `v_dmm`, `a_fs` | $K_\mathrm{out} = \sqrt{2}\, V_\mathrm{DMM}/a$ (plan, Eq. 77) |
| `set_input` | `input`, `v_dmm`, `x_rms_fs` | $K_\mathrm{in} = V_\mathrm{DMM}/x_\mathrm{rms}$ |
| `set_spl` | `input`, `l_cal_db`, `level_dbfs` | $L_\mathrm{FS} = L_\mathrm{cal} - L_\mathrm{dBFS}$ (plan, Eq. 79) |
| `set_sensitivity` | `input`, `s_v_per_pa` | $L_\mathrm{FS}$ from $S$ and the input's $K$ (Eq. 79) |
| `curve_from_fra` | `input` | The latest single-channel FRA result, gain and phase, as the input's loopback curve |
| `curve_csv` | `input`, `source`, `file`, `text` | Reads a curve, or a microphone file with its sensitivity |
| `curve_settings` | `input`, `range_rule`, `boost_limit_db`, `clear` | Sets the rule and the limit, or removes the curve |
| `compensation` | `on`, `tolerance_db` | Designs and loads the equalisers, or removes them |
| `import_csv` | `part`, `text` | Reads factors or SPL offsets |
| `file` | `op` (`new`, `save`, `load`, `delete`), `name`, `note`, `f_cal_hz`, `instruments` | Keeps the calibration files |

**Gateway to page**: the state message's field `calibration`: `name`, `note`, `f_cal_hz`, `files` (the names in the
folder), `outputs` and `inputs` (per channel $K$ and, for inputs, $L_\mathrm{FS}$ and the curve's summary: points,
range, rule, limit, the equaliser's biquads and largest error), `compensation` (`on`, `tolerance_db`, `loaded`),
`volume_ok` (false when a Windows volume setting differs from the file's), `volume_message`, `message` (the reply to the
last request) and `reading` (the last `read`). And the message `calibration_view` to the Calibration page: per input with
a curve, `f`, the target in dB and the equaliser's realised response in dB.

### 22.5 The Calibration page

`/calibration` is `frontend/web/calibration.html` and `calibration.js`, with the shared header, whose links gain
Calibration as the ninth. Its panels: the file (name, note, calibration frequency, instruments, new, save, load, delete,
the CSV imports and exports); outputs (per output, a tone at the calibration frequency and level, the DMM's reading,
$K_\mathrm{out}$); inputs (per input, a reading of the tone, the DMM's reading, $K_\mathrm{in}$); sound pressure (per
input, the calibrator's level and its reading, or the microphone's sensitivity, giving $L_\mathrm{FS}$); curves (per
input, from the latest FRA result, a CSV or a microphone file; the range rule; the boost limit; a plot of the target and
the equaliser); the compensation (on or off, the tolerance); and Windows' volume settings against the file's, with the
warning.

### 22.6 Units on the other pages

Every page shows full-scale units until the user picks physical ones on that page; the choice is kept per page in the
browser. A page offers only what the calibration in force allows: V, dBV and dBu where the channel has $K$, dB SPL and
Pa where it has $L_\mathrm{FS}$, and shows the warning while `volume_ok` is false. The conversions are those of the
plan's Eqs. (75), (76) and (79): the scope's traces and measurements in V; the spectrum's levels in dBV, dBu or dB SPL
and its density in V/√Hz; the meters' readings in V, dBV, dBu or dB SPL; the lock-in's $X$, $Y$ and $R$ in V rms,
multiplied by $K_\mathrm{in} H_\mathrm{eq}(h f_r)$, the factor that the lock-in message gives per demodulator as `cal`
($[\mathrm{re}, \mathrm{im}]$, null without $K$); the generator's levels shown in V rms and dBu at the connector, and set in
them with $a = \sqrt{2}\, V/K_\mathrm{out}$; and the frequency-response page's gain in V/V (plan, Eq. 82) and the level
sweep's axes in dBu. Exports carry both units and the calibration's name.

### 22.7 Checks

`frontend/checks/calibration_check.py`: the conversions, the CSV readers (REW's example file, each separator and
comment style, the sensitivity lines), the equaliser (a smooth curve within the tolerance, the boost limit and the range
rules kept, 0 dB at $f_\mathrm{cal}$, every pole inside the unit circle) and the gateway's actions through a stand-in for
the engine; `calibration_page_check.js`; and live: the scale at two Windows volume settings in each mode, and the chain
of an output calibrated with a DMM and read back through the input.

"""


def edit(t):
    t = once(t, "\n## References", "\n" + SEC22.rstrip("\n") + "\n\n## References")
    t = once(t, "- Every client: the control mapping's layout version is 5.",
             "- Every client: the control mapping's layout version is 6; version 6 added Windows' volume settings to the "
             "stream status\n  after its reserved word (Section 22.1), a stream status being 688 bytes and the state "
             "record 5776 bytes.")
    return t


raw = P.read_bytes()
crlf = b"\r\n" in raw
t = raw.decode("utf-8").replace("\r\n", "\n")
out = edit(t)
out = out.replace("\n", "\r\n") if crlf else out
assert P.read_bytes() == raw
P.write_bytes(out.encode("utf-8"))
print("interfaces.md edited")
