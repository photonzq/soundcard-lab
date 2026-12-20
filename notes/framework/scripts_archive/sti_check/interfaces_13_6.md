
### 13.6 The speech transmission index from the impulse response

The speech transmission index (STI) of IEC 60268-16:2020's indirect method, from any complete impulse response of the
FRA page and the speech and noise levels at the listener, as `framework_plan.md`, Sections 106 and 106.10, derive it.

**What the gateway computes.** After the room parameters of Section 13.4, from the same impulse and over the same
range (`start_ms` to `end_ms`), the gateway filters each of the seven base-10 octaves from 125 Hz to 8 kHz (midband
$f_m = 1000 \cdot 10^{0.3m}$ Hz, $m = -3, \dots, 3$, edges $f_m 10^{\pm 0.15}$) by an 8th-order Butterworth band-pass
run on the time-reversed response (`gateway/src/sti.cpp`), and takes the modulation transfer
$m(F) = \left| \sum_n h^2[n]\, e^{-j 2\pi F n/f_s} \right| / \sum_n h^2[n]$ at $F = 10^{(n-2)/10}$ Hz,
$n = 0, \dots, 13$. If less than 50 ms remains after the start, or the 8 kHz octave's upper edge reaches half the
sample rate, `bands` is empty and `message` says why. The levels of the state's `sti` then lower the transfer: the
noise by $1/(1 + 10^{-\rho/10})$, $\rho$ the octave's speech level less its noise level, and, where the levels are in
dB SPL, masking from the octave below and the reception threshold by $I/(I + I_{am} + I_{rt})$ (plan Eqs. 434 and
435). The transfer is kept with the impulse and forgotten with it.

**The message.** `fra_sti` goes to sockets subscribed to the `fra` view after `fra_room`, is replayed in that order to a
new subscriber, and is sent again after every `sti` request, so that a change of the levels shows at once.

| Field | Meaning |
|---|---|
| `run`, `sample_rate` | The run of the impulse and its sample rate (Hz) |
| `start_ms`, `end_ms` | The analysed range relative to the origin (ms), that of `fra_room` |
| `low_hz`, `high_hz` | The band measured, $[20, 0.45 f_s]$ when the run gives none |
| `mod_hz` | The fourteen modulation frequencies (Hz) |
| `sti_response` | The STI of the response alone, without levels; `null` when none was computed |
| `sti` | The STI with the levels; `null` when the levels cannot be used (`levels_note` says why) |
| `noise_applied`, `auditory_applied`, `absolute` | Whether the noise's factor and the masking and threshold's factor were applied, and whether the levels are in dB SPL |
| `speech_source`, `noise_source` | `"curve"`, `"measured"` or `"typed"`; `"none"`, `"measured"`, `"typed"` or `"file"` |
| `levels_note` | What the user should know about the levels, or why they cannot be used |
| `bands` | Seven entries, 125 Hz to 8 kHz: `label` (`"125"` to `"8k"`), `centre_hz`, `low_hz`, `high_hz`, `mti_response`, `mti` (`null` without levels), `speech_db`, `noise_db` (the speech alone and the noise, dB SPL or dB re full scale; `null` when absent), `c_noise` and `c_aud` (the two factors, 1 when not applied), `inr_db` (the room parameters' impulse-to-noise ratio, `null` when unknown), `note` (an octave partly outside the band measured, an INR under 20 dB), `m` (the fourteen transfer values of the response) and `m_eff` (with the levels applied) |
| `message` | Empty, or why no STI was computed |

**The requests.** A page sends `{type: "sti", action, ...}`; a refusal or what a measurement gave appears in the state's
`sti.status.message`.

| `action` | Fields and effect |
|---|---|
| `"settings"` | Any of `speech: {source, dba, typed_db}` (`source` `"curve"`, `"measured"` or `"typed"`; `dba` 20 to 120; `typed_db` seven numbers from $-50$ to 150 dB or `null`), `noise: {source, typed_db, file, file_channel}` (`source` `"none"`, `"measured"`, `"typed"` or `"file"`; `file` a WAV file or recording of the data folder; `file_channel` `"1"`, `"2"`, … or `"mix"`; another file or channel forgets the file's levels) and `measure_s` (1 to 600 s). A field out of range is refused and the others are set |
| `"measure"` | `what`: `"noise"` or `"speech"` measures the FRA page's response input (`fra_settings.response`) for 0.25 s plus `measure_s`, refused while an FRA run goes or another measurement is under way; `"file"` analyses the whole file named in `noise.file` |
| `"cancel"` | Stops the measurement under way; the levels before it stay |
| `"clear"` | `what`: `"speech"` or `"noise"` forgets its measured levels (and the file's, for the noise) |

**The state.** `sti` holds the settings and the measurement's status; a preset saves the settings but not the measured
levels or the file (`preset_file_format.md`, Section 7.7).

| Field | Meaning |
|---|---|
| `measure_s` | The measuring time (s), 10 by default |
| `speech` | `source` (`"curve"` by default), `dba` (60), `typed_db` (seven levels, Table A.4 at 60 dB(A) by default), `measured_dbfs` (seven levels in dB re a full-scale sine, or `null`), `measured_at` (Unix seconds), `measured_channel` (the input from 0) |
| `noise` | `source` (`"none"` by default), `typed_db`, `file`, `file_channel`, `file_dbfs` (the file's seven levels), `measured_dbfs`, `measured_at`, `measured_channel` |
| `status` | `measuring` (`""`, `"noise"`, `"speech"` or `"file"`), `done_s` and `total_s` of the measurement under way, `message`, `input` (the response input from 0) and `input_fs_spl` (its dB SPL at full scale, `null` without a sound pressure calibration) |

**The levels used.** A measured level in dB re full scale becomes dB SPL with the response input's `input_fs_spl`;
typed levels and the curve are dB SPL. With both measured, the speech alone is the measured speech less the noise,
power from power, refused where an octave lies less than 0.1 dB above the noise. A measured level without calibration
beside a typed one is refused. Levels that are all relative leave the masking and the threshold out, and
`levels_note` says so.

**The page.** With the impulse method, the FRA page's foldable STI panel (`#fra-sti-panel`), under Room acoustics,
shows the STI, the STI of the response alone and the sources; a row per octave with `mti`, `mti_response`,
`speech_db`, `noise_db`, `c_noise`, `c_aud`, `inr_db` and `note`; and `m` of each octave against the modulation
frequency on a logarithmic axis. **Levels…** opens the non-modal Levels dialog (`#fra-sti-dialog`) with the sources,
the curve's level, the typed levels, the file and its channel, the measuring time, the measured levels, Measure noise,
Measure speech, Analyse and Cancel. **Save STI**, in the Measurements panel after Save room, writes `fra-N-sti.csv`: a
summary line, then a row per octave.

**The test noise.** The Generator's periodic noise (code 40, kind 8) takes sub-kind 2, IEC 60268-16's speech spectrum
(Table A.4): each octave from 125 Hz to 8 kHz at its level, pink within it, nothing outside the seven octaves, and only
the bins within the band set, so the band must hold 89.1 Hz to 11.22 kHz (plan Section 106.9).

**Checks.** `gateway/checks/sti_check.cpp`: Eq. 433 against exponential decays, the band-pass, the masking slope,
A-21's Steps 6, 13, 17 and 18, a decaying noise impulse, A-21's impulse response through the whole chain when
`a21.fb` is given as its argument, the octave meter, the levels from the settings and `fra_sti` in the poll and its
replay. `engine/diagnostics/dsp_checks.cpp`: the test noise's octaves. `gateway/checks/preset_check.cpp`: the `sti`
field of a preset and the speech spectrum of a Generator row. `frontend/checks/fra_page_check.js`: the panel, its
table and plot, its replay and the Levels dialog.
