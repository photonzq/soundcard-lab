"""Finding 1 of fra_impulse_review.md, options B and D, in notes/framework/interfaces.md: a new Section 13.12 (the
excitation beyond the analysis band and the gate's own error), and the places that name it: command 73's row, the
impulse slot's paragraph and the synchronised sweep's rate, the results layout version 16, the fra_impulse and fra_gate
rows, and the fra_settings row.
Usage: python notes_interfaces_bd.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
path = root / "notes/framework/interfaces.md"

SECTION = r"""### 13.12 The excitation beyond the analysis band and the gate's own error

An impulse measurement played and analysed over the same band reads low at the band's ends once it is gated, by 3 to
5 dB at the last points, and its phase turns near the bottom of the band: the regularised division band-limits the
impulse, and a gate of a few milliseconds before the peak and some tens after it cuts the band limit's slow ringing
unequally (fra_impulse_review.md, finding 1, Tables R2 and R3). Two changes, the user's choice of options B and D
there, deal with it: the excitation may play beyond the band that is analysed, and every gated curve says where the
gate alone distorts it.

**The band played.** Command 73 carries two margins in `iargs[0]`, bits 17 to 26 below the band and bits 27 to 36
above it, in hundredths of an octave; the run takes 0 to 4 octaves each and refuses more, or a margin the bits cannot
hold (the gateway sends 10.23 octaves for a margin it is given outside 0 to 10.23), with "Excitation margins: 0 to 4
octaves.". The excitation then plays from $f_1 2^{-m_\mathrm{low}}$ to
$\min(f_2 2^{m_\mathrm{high}},\ 0.45 f_s)$, never below $f_2$, where $f_1$ and $f_2$ are the Start and Stop
(`fra_excitation_band`, `engine/src/fra_run.cpp`). The sweeps and the periodic noises play that band; the MLS plays
every frequency anyway. The division's regulariser takes it too, $\varepsilon = 10^{-8}\max|X|^2$ inside it and
$\max|X|^2$ outside, so that $|X|^2/(|X|^2+\varepsilon)$ is close to 1 across the analysis band. The speech-shaped noise
holds its seven octaves of IEC 60268-16 at most, so the margins widen it only within them. The external trigger, whose
excitation the device plays, ignores the margins. The analysis band stays $f_1$ to $f_2$: the gate's frequencies, the
harmonics' frequencies and the shown curve keep to it. A sweep of the same length spends less time in the analysis
band: its signal-to-noise ratio falls by $10\log_{10}\bigl(\ln(f_{2,\mathrm{ex}}/f_{1,\mathrm{ex}})/\ln(f_2/f_1)\bigr)$,
0.9 dB for 50 Hz to 14 kHz against 100 Hz to 10 kHz. The device receives energy outside the band the user set, which
can harm a driver at the low end; the margins are 0 unless the user sets them.

**What the impulse result carries.** `ImpulseResultInfo` (104 bytes since layout version 16) ends in `excite_low_hz`
and `excite_high_hz`, the band played, as 32-bit floats; `low_hz` and `high_hz` stay the analysis band. The run also
publishes the unity path's impulse on the frames of the impulse, the inverse transform of $|X|^2/(|X|^2+\varepsilon)$
with the run's own reference spectrum and $\varepsilon$, which is what the division gives for the reference divided by
itself (`fra_sweep_unity`, `fra_periodic_unity`, `engine/src/fra.cpp`): it is the impulse slot's last channel, after
the noise impulse when there is one, and the result's flag bit 12 (`RESF_UNITY`) says it is there. An external
trigger with one input divides nothing and has none. The synchronised sweep's rate $L$ follows from the band played
and the length played (Section 13), so the harmonics (Section 13.3) take their rate, the highest harmonic
$K = \min(5, \lfloor f_{2,\mathrm{ex}}/f_1 \rfloor)$ and each harmonic's range from the band played, and their
frequencies from the analysis band.

**The gate's own error.** The gateway puts the unity path's impulse, delayed to the impulse's peak, through the gate
the page asked for, with its phase origin at the peak whatever the measurement's origin (`fra_impulse_gate`,
`gateway/src/fra_calc.cpp`). A device that is a pure delay at the peak would measure exactly that, so its gain and
phase are what the gate alone makes of the band-limited impulse. `fra_gate` sends them as `gate_error_db` and
`gate_error_deg`, one value per frequency of `rows`, when the result has the unity channel and the gate holds the
peak; an echo gated without the peak has no such reference and gets none.

**The page and the settings.** The FRA page's impulse settings have Excite below Start and Excite above Stop, in
octaves, 0 by default, sent with the start as `excite_below_oct` and `excite_above_oct` and kept by the gateway in
`fra_settings` under those names, which a preset saves and loads. The magnitude and phase plots shade in grey, for the
measurement picked last, the frequencies where `gate_error_db` passes 0.1 dB or `gate_error_deg` passes 1° (the user's
choice; `gateErrorSpans`, `frontend/web/fra_math.js`), each span reaching halfway on a log scale to the next point
within those limits. The edge of the gate before the peak stays as the user sets it; the shading shows any error that
remains. Checks: `dsp_checks` (the band played, the unity path's impulse against the division of the reference by
itself, the refusals, the unity channel of an external trigger), `gateway/checks/fra_check.cpp` (the margins in
command 73, the channels read, the gate's error of known unity paths), `sweep_harmonics_check.cpp` (a sweep played
beyond the analysis band), `preset_check.cpp`, `frontend/checks/fra_math_check.js` and `fra_page_check.js`.

"""


def rewrite(fn):
    raw = path.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = fn(raw.decode("utf-8").replace("\r\n", "\n"))
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


def replace_once(s, old, new):
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"{n} matches for {old[:70]!r}; nothing written")
    return s.replace(old, new)


def edit(s):
    # the new section, before Section 14
    s = replace_once(s, "## 14. Requests from the front end to the engine: averaging and the cross-spectrum\n",
                     SECTION + "## 14. Requests from the front end to the engine: averaging and the cross-spectrum\n")
    # command 73's row
    s = replace_once(
        s,
        "`iargs`: the periods averaged (bits 0 to 15; 1 to 65535 for the periodic excitations) plus 65536 when the level "
        "is the rms, then the three channel selectors used by command 70. |",
        "`iargs`: the periods averaged (bits 0 to 15; 1 to 65535 for the periodic excitations) plus 65536 when the level "
        "is the rms plus the excitation's margins below and above the band in hundredths of an octave in bits 17 to 26 "
        "and 27 to 36 (0 to 4 octaves each; Section 13.12), then the three channel selectors used by command 70. |")
    # the impulse slot's paragraph
    s = replace_once(
        s,
        "external trigger); `channels` is 2 then, 1 otherwise. The gateway gates the noise impulse with the impulse's gate\n"
        "and sends the SNR of Eq. (163) of the plan in `fra_gate` as `snr_db`. `ImpulseResultInfo` at buffer byte 152 (96 bytes)\n",
        "external trigger); `channels` is 2 then, 1 otherwise. With flag bit 12 (`RESF_UNITY`) a last row follows, the unity\n"
        "path's impulse on the same frames, and `channels` counts it (Section 13.12). The gateway gates the noise impulse with\n"
        "the impulse's gate and sends the SNR of Eq. (163) of the plan in `fra_gate` as `snr_db`. `ImpulseResultInfo` at\n"
        "buffer byte 152 (104 bytes)\n")
    s = replace_once(
        s,
        "sine's; NaN for the external trigger), `periods` (the periods averaged; 0 for the sweeps) and `level_rms` (1 when the\n"
        "level was asked for as the rms). The gateway announces it with\n",
        "sine's; NaN for the external trigger), `periods` (the periods averaged; 0 for the sweeps), `level_rms` (1 when the\n"
        "level was asked for as the rms) and `excite_low_hz` and `excite_high_hz`, the band the excitation played (Section\n"
        "13.12). The gateway announces it with\n")
    s = replace_once(
        s,
        "takes $L = \\max(1, \\mathrm{round}(f_1 T / \\ln(f_2/f_1)))/f_1$ for the length $T$ asked for and the band $f_1$ to $f_2$,\n",
        "takes $L = \\max(1, \\mathrm{round}(f_1 T / \\ln(f_2/f_1)))/f_1$ for the length $T$ asked for and the band played $f_1$ to\n"
        "$f_2$ (the analysis band widened by any margins, Section 13.12),\n")
    # the results layout version
    s = replace_once(
        s,
        "flag bit 11, and gives a meters row its peak method in column 36 and an over in its flags' bit 3, Sections 10 and "
        "19.2). The current version is 15 |",
        "flag bit 11, and gives a meters row its peak method in column 36 and an over in its flags' bit 3, Sections 10 and "
        "19.2; version 16 gives the impulse result's info the band played and the `impulse` slot a third channel, the unity "
        "path's impulse, flag bit 12, Section 13.12). The current version is 16 |")
    # the fra_impulse and fra_gate rows
    s = replace_once(
        s,
        "`level` (`peak` or `rms`, as asked); the samples come from `GET /fra/impulse/{run}` |",
        "`level` (`peak` or `rms`, as asked), `excite_low_hz` and `excite_high_hz` (the band the excitation played, Section "
        "13.12); the samples come from `GET /fra/impulse/{run}` |")
    s = replace_once(
        s,
        "`snr_db` (the SNR in dB on the same frequencies, only when the impulse came with a noise impulse, Section 13) and "
        "`revision`; or `error` and `revision` |",
        "`snr_db` (the SNR in dB on the same frequencies, only when the impulse came with a noise impulse, Section 13), "
        "`gate_error_db` and `gate_error_deg` (the gate's own error on the same frequencies, only when the impulse came "
        "with the unity path's impulse and the gate holds the peak, Section 13.12) and `revision`; or `error` and "
        "`revision` |")
    # the fra_settings row
    s = replace_once(
        s,
        "`order`, `repeats`, `timeout_s`, `trigger_level`, `tail_s`, `filtered`, `gate`:",
        "`order`, `repeats`, `timeout_s`, `trigger_level`, `tail_s`, `excite_below_oct`, `excite_above_oct` (Section "
        "13.12), `filtered`, `gate`:")
    return s


rewrite(edit)
print("interfaces.md: Section 13.12 and its references written")
