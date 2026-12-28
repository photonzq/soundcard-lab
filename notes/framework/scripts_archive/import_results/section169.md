## 169. Importing FRD, CSV and ZMA files: the FRA history needs only a reader in the page, and a ZMA file first needs a choice of where it lives

The user asked how difficult the import that Section 20's row "Export and import of results" still lists would be:
external `.frd` and `.csv` responses loaded into the FRA page's measurement history, for overlays, ratios, the curve fit
and the time response, and `.zma` files loaded into the Impedance page. This section answers from the code at main
ede9b99d; nothing is built. The FRA part is work in the page alone, since everything it would feed already takes a
response that the page hands it. The ZMA part is either a small overlay in the Impedance page or a medium change of the
gateway's impedance service, and the user would choose between them (Table 394, Figure 493).

### 169.1 The FRA history already holds responses that the page made itself

The measurement history is the page's own (`web/fra_history.js`; interfaces.md, Section 30.6). It keeps each entry,
`{id, no, key, saved_at, result}`, in the browser's IndexedDB, `result` being a `fra_result` message, and it already
takes entries that did not come from the gateway through `addOwn`: the response of the old Store, moved in once by
`migrateStored` in `web/fra.js`, and a curve fit's synthesized response (`web/fra_fit.js`). The old Store's entry is the
pattern an imported file would follow: a `fra_result` with `stored_only` set, `reference` −1, `normalized` false, and
rows of frequency, gain in dB and phase in degrees, with the unwrapped phase beside them; its result line says that it
holds H1's gain and phase only.

Such an entry already works wherever the page computes alone: it is drawn in its colour with the others, it can be the
reference of the relative view (Section 51.7), the 1k Norm switch takes it where its points lie on both sides of 1 kHz
(Section 88), Save writes it as CSV, and the Nyquist pop-up draws it. The three functions that ask the gateway take it
too, because each sends the response itself rather than a run's number:

- *The curve fit* sends `f`, `re`, `im` and `snr_db` with the action `fit` (`startFit` in `web/fra_fit.js`). A file has
  no SNR; the fit's panel then says "no SNR", and the gateway's fit takes each point's uncertainty as its magnitude
  times the floor, 0.003 by default (`gateway/src/pz_fit.cpp`), which weights the points relatively.
- *The time response* sends `f`, `mag_db`, `phase_deg` and `sample_rate` with the action `time_response`, mode `ifft`. A
  file has no sample rate either; the page's default is the input's rate, or 48 kHz without an input (`fsDefault` in
  `drawTimeResponse`).
- *The minimum phase* sends `f`, `mag_db` and the unwrapped `phase_deg` with the action `min_phase`.

What an imported curve cannot have is anything tied to a run: the measured impulse and its gate, the harmonics and the
room parameters of a synchronised sweep, H2, the coherence and the SNR, none of which a file holds.

### 169.2 What the FRA import would add

All of it is in the page; the gateway, the engine and the packages are unchanged.

- *A reader* in a module of its own. It would take an FRD file, three columns of frequency, magnitude in dB and phase in
  degrees with comment lines; the page's own CSV (`frequency_hz,gain_db,phase_deg` after the `CsvTime` header lines, or
  the relative and normalized columns that Save norm. writes); and a CSV with a frequency, a dB and a phase column found
  by name or by place. It would sort the points by frequency, drop those not finite or not above 0 Hz, refuse a file
  with fewer than two points, and unwrap the phase (`unwrapPhase` in `web/fra_math.js`).
- *The entry*, made as `migrateStored` makes the old Store's, marked as imported with the file's name, and added by
  `addOwn`, which shows it, picks it and keeps it in IndexedDB across reloads. The list's text would name the file.
- *A button* in the history's row and a file picker, as the Impedance page's set import has (`set-import`, `set-file`),
  with the page's own refusal on the history's note line.
- *The drawing.* The page draws every result not measured by an impulse with a dot at each point, since a stepped sine's
  points are few; 23 places in `web/fra.js` tell the two kinds apart by `method === "impulse"`. A dense imported curve
  would be marked as the old Store's entry of a swept run is, with the method `impulse` and its ends, and each of those
  places read again for what an imported entry should do there.
- *Checks and notes*: the reader's cases and the entry in `page_logic_check.js`, an imported curve drawn, fitted and
  turned into a time response in a render check, and interfaces.md Section 30.6.

### 169.3 What the ZMA import would need

A ZMA file holds frequency, |Z| in ohms and phase in degrees on each line, as the gateway writes it (`imp_zma_text` in
`gateway/src/impedance_calc.cpp`); reading one is as small as the FRD reader. Where the curve goes is the question. The
Impedance page has no history: it shows the gateway's one device result, the corrected sweep that
`gateway/src/impedance.cpp` keeps with its arrays and sends as `impedance_result`, with the representations (Rs, Xs, Cs,
Ls, Gp, Bp, Cp, Lp, Rp, Q, D) computed in the gateway, and the T/S parameters computed from it
(`gateway/src/ts_params.cpp`). Two ways, either or both:

- *Z1, an overlay in the page.* The imported curve kept in the browser and drawn beside the measured one: |Z|, the phase
  and the Nyquist plot from its real and imaginary parts. The other representations would need their formulas in the
  page as well, and the T/S parameters would not be computed for it. Page work only, small.
- *Z2, the device's result in the gateway.* A new action of the impedance service, as `set_import` already takes a
  calibration set from a file, would make the imported curve the device's result, so that the representations, the T/S
  parameters, the CSV and ZMA files and the Files page's trace follow from it as from a sweep. The service would have to
  mark the result as imported: it has no raw readings to correct again when the calibration changes, no coherence and no
  flags, and a new sweep or a change of settings would have to replace it or keep it by a rule of its own. The T/S
  parameters' second, loaded sweep would need the same choice. Gateway work with its checks, the page's button and
  interfaces.md Section 13.1: a medium change, larger than the whole FRA import.

![Figure 493](figures/framework_import_flow.png)

*Figure 493. Where an imported file would go. An FRD or CSV file is read in the FRA page and becomes an entry of its
measurement history holding H1's gain and phase, as the old Store's entry does; the page's overlay, reference, 1k Norm
and Save take it as they are, and the curve fit, the time response and the minimum phase send the response itself to the
gateway as they do now. A ZMA file has two ways, either or both: an overlay in the Impedance page, or the device's
result in the gateway, from which the T/S parameters and the files follow as for a sweep.*

### 169.4 The work, piece by piece, and the choices it leaves

*Table 394. The pieces of an import of FRD, CSV and ZMA files: where each runs, what it reuses, what it adds, and its
size compared with the others.*

| Piece | Where | What it reuses | What it adds | Size |
|---|---|---|---|---|
| FRD and CSV into the FRA history | The FRA page | The history's `addOwn`, the old Store's entry, the fit, time-response and minimum-phase requests | A reader, a button, the entry's mark, the drawing of a dense imported curve, checks | Small to medium, page only |
| ZMA as an overlay (Z1) | The Impedance page | The page's plots of the result | A reader, a button, the overlay's traces, the representations' formulas if wanted | Small, page only |
| ZMA as the device's result (Z2) | The gateway's impedance service, and the page | The result's representations, the T/S parameters, the files | A new action, the imported result's rules against recalibration and new sweeps, checks | Medium |

The choices for the user, before anything is built:

- *F1, what the imported dB means.* Taken as the gain of H1 in dB, as written in the file, so that a file of SPL in dB
  shows as a gain offset by its reference, which the reference and the 1k Norm switch remove; or with an offset entered
  at import.
- *F2, how a dense imported curve is drawn.* As a line, like a swept run, always; or as dots like a stepped run when it
  has few points.
- *F3, a file of magnitude only.* Refused; taken with the phase-based functions off; or given the minimum phase, which
  the gateway already computes.
- *F4, which CSV layouts.* The page's own files and a generic three-column file only, or other programs' exports by
  their headers as well.
- *F5, the sample rate for the time response.* The input's rate or 48 kHz as now, or a rate entered at import.
- *F6, the same file imported twice.* One entry, or a new entry each time.
- *Z, the ZMA file's place.* Z1, Z2 or both.
