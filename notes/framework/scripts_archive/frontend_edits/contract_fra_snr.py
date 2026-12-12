"""Write the FRA's signal-to-noise ratio (framework_plan.md, Section 43) into the interface contract
(notes/framework/interfaces.md): the results mapping's layout version 4, the eleventh row of the `fra` slot, the impulse
slot's second channel, `snr_db` in `fra_gate`, the CSV columns, and the information bubble's height. Each replacement
must match once; prints each change.
Run:  python contract_fra_snr.py <path to interfaces.md>
"""
import sys
from pathlib import Path

path = Path(sys.argv[1])
text = path.read_text(encoding="utf-8")
changes = [
    ("| 8 | `layout_version` | 32-bit unsigned | 3 (version 2 added the fields from offset 128 of the result buffer; "
     "version 3 added slot 8, `harmonics`, after the others, and widened the meters' rows from 32 to 48 values, "
     "Sections 26.2 and 26.6) |",
     "| 8 | `layout_version` | 32-bit unsigned | 4 (version 2 added the fields from offset 128 of the result buffer; "
     "version 3 added slot 8, `harmonics`, after the others, and widened the meters' rows from 32 to 48 values, "
     "Sections 26.2 and 26.6; version 4 gave the `fra` slot an eleventh row, the SNR, and the `impulse` slot a second "
     "channel, the noise impulse, Section 13) |"),
    ("`at_peak`, `gate_resolution_hz`, `rows` (frequency in Hz, magnitude in dB, phase in degrees), "
     "`unwrapped_phase_deg` and `revision`; or `error` and `revision` |",
     "`at_peak`, `gate_resolution_hz`, `rows` (frequency in Hz, magnitude in dB, phase in degrees), "
     "`unwrapped_phase_deg`, `snr_db` (the SNR in dB on the same frequencies, only when the impulse came with a noise "
     "impulse, Section 13) and `revision`; or `error` and `revision` |"),
    ("the stepped-sine result with ten named columns (`frequency_hz`, then `h1_db`, `h1_phase_deg`, `h2_db`, "
     "`h2_phase_deg`, `coherence` with a reference input, `relative_gain_db`, `relative_phase_deg` when normalized or "
     "`gain_db`, `phase_deg` otherwise, and `thd_dbc`, `hd2_dbc`, `hd3_dbc`, `hd4_dbc`, the names of the FRA page's "
     "Export CSV), `fra_impulse`, the impulse of the newest swept measurement, `fra_gated`, the newest gated response "
     "a page asked for,",
     "the stepped-sine result with eleven named columns (`frequency_hz`, then `h1_db`, `h1_phase_deg`, `h2_db`, "
     "`h2_phase_deg`, `coherence` with a reference input, `relative_gain_db`, `relative_phase_deg` when normalized or "
     "`gain_db`, `phase_deg` otherwise, and `thd_dbc`, `hd2_dbc`, `hd3_dbc`, `hd4_dbc`, `snr_db`, the names of the FRA "
     "page's Export CSV; a result of ten rows has no `snr_db`), `fra_impulse`, the impulse of the newest swept "
     "measurement, `fra_gated`, the newest gated response a page asked for (with an `snr_db` column when it has one),"),
    ("The `fra` slot of kind 3 stores ten float32 rows (`kFraRows`): frequency (Hz), gain (dB), wrapped phase (degrees),\n"
     "H2 gain, H2 phase, coherence, THD (dB) and the 2nd, 3rd and 4th harmonics (dBc). In two-channel mode the first gain\n"
     "and phase are H1; with one input, H2 and the coherence are missing.",
     "The `fra` slot of kind 3 stores eleven float32 rows (`kFraRows`): frequency (Hz), gain (dB), wrapped phase\n"
     "(degrees), H2 gain, H2 phase, coherence, THD (dB), the 2nd, 3rd and 4th harmonics (dBc), and the signal-to-noise\n"
     "ratio of the point (dB; framework_plan.md, Section 43.2: the response over the variance of its own estimate, from\n"
     "the scatter of the measuring window's segments, -30 dB where no response stands above the noise). In two-channel\n"
     "mode the first gain and phase are H1; with one input, H2 and the coherence are missing."),
    ("The `impulse` slot of kind 5 stores one float32 row in time order. `ImpulseResultInfo` at buffer byte 152 (96 bytes)",
     "The `impulse` slot of kind 5 stores one float32 row in time order, the impulse response, and after it, when the\n"
     "run has a noise estimate, a second row of the same length on the same frames, the noise impulse\n"
     "(framework_plan.md, Sections 43.3 to 43.5: the alternating sum of the periods for the periodic excitations, the\n"
     "frames after the impulse from a record longer by $E$ frames for the sweeps, the frames before the trigger for the\n"
     "external trigger); `channels` is 2 then, 1 otherwise. The gateway gates the noise impulse with the impulse's gate\n"
     "and sends the SNR of Eq. (152) of the plan in `fra_gate` as `snr_db`. `ImpulseResultInfo` at buffer byte 152 (96 bytes)"),
    ("   shows at a time. A click on an icon or a bubble inside a summary does not fold or unfold the box.",
     "   shows at a time. A click on an icon or a bubble inside a summary does not fold or unfold the box. A bubble is at\n"
     "   most 400 px high (or the window's height less 16 px) and scrolls inside beyond that, without passing the scroll on\n"
     "   to the page, so that a long description leaves the plots it explains in view (the user's choice); it opens at its\n"
     "   start."),
]
for old, new in changes:
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"expected one '{old[:80]}', found {n}")
    text = text.replace(old, new)
    print("changed:", old[:70])
path.write_text(text, encoding="utf-8", newline="")
