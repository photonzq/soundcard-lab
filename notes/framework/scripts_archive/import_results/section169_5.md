### 169.5 What was built, as the user chose

The user asked for both parts to be built, with the ZMA file sent to the gateway and read there (Z2), and with a
missing SNR passed over quietly. The user's answers to the choices of Section 169.4 were: the dB of an imported file
taken as a gain, as written (F1); a file of magnitude only given the minimum phase of its gain (F3); this page's own
CSV files and a generic file of three columns, with the layouts accepted documented (F4, option A); and an imported ZMA
file replaced by the device's next sweep (Z). The other three were left to the implementation and are recorded here:
an imported curve is drawn as a line, like a swept run, whatever its number of points (F2), since a file rarely says
whether it was swept or stepped; the time response of an imported response uses the input's sample rate, or 48 kHz
without one, as it does for any response (F5), since a rate entered at import would be one more field for a value that
only sets the time step of the inverse transform; and each import makes a new entry (F6), since a second copy is
deleted with one click while a merge would have to decide whose marks to keep.

**The ZMA file in the gateway.** Import ZMA… in the Impedance page's Sweep panel sends the file's name and its whole
text as the action `device_import`. The gateway reads it with `imp_zma_parse` (`impedance_calc.cpp`): a line per
frequency with the frequency in Hz, $|Z|$ in ohm and the phase in degrees, separated by spaces, tabs, commas or
semicolons; header and comment lines skipped; the points sorted, a repeated frequency kept once. The file then stands
in place of the device's sweep: the result is built from it with run 0 and a field `imported`, the impedance as written
with no calibration applied, its representations and the flags its values show (no signal, negative resistance), and
what only a measurement has (the measured ratio, the coherence, the uncorrected impedance, the fixture's parameters) as
nulls. The CSV names the file in its first comment line, and the ZMA, the Files page's trace and the T/S captures take
it as they take a sweep, a T/S capture naming the file in place of a run. The device's next sweep and Clear end it; a
change of the calibration leaves it as imported, since a ZMA file holds an impedance already corrected. The gateway
refuses a file while the device is being swept, so that the sweep's result does not replace it a moment later, and the
page greys the button then. interfaces.md, Section 13.1, gives the message, the rules and the fields.

**The FRD and CSV files in the FRA page.** Import… in the Measurements panel reads a file with `web/fra_import.js` and
adds it to the history as an entry of its own, built like Store's entry of a swept run (method `impulse`, marked
`stored_only`) with a mark `imported` naming the file, its format and whether its phase is computed. A header naming
`frequency_hz` picks this page's columns by name (Save's `gain_db`, `relative_gain_db` or `h1_db` and their phases,
Save norm.'s `gain_db_re_ref` and `phase_deg_re_ref`, and `snr_db`); otherwise the columns are the frequency, the gain
in dB and, where there is a third, the phase, which is an FRD file's layout. A file without a phase waits for the
gateway's minimum phase of its gain (action `min_phase`, its reply routed by the id `import:N`) and is added with it.
The missing SNR needed no change: an entry without `snr_db` already gives the curve fit no SNR, and the fit then gives
each point the noise $\sigma = |H|\,\epsilon$ of Eq. 459 with the floor $\epsilon$ alone, 0.003 by default
(`pz_fit.cpp`), weighing the points relatively, as for any result without one; a CSV of this page that carries
`snr_db` keeps it. The panel's information lists the layouts read, and interfaces.md, Section 30.6, gives them with the
entry's fields.

**What building it found.** Three things were not in the assessment and are handled in the code.

- A decimal comma would be misread. Both readers take a comma as a separator, so that "100,5 8,25 10,0" would become
  other numbers without a word. Both refuse a comma between two digits on a line whose fields are also separated by
  spaces, tabs or semicolons, and say so: "line 1 writes a decimal comma: the reader takes a decimal point".
- A page message is capped at 1 MiB. The gateway's WebSocket handler drops a longer message without a reply
  (`server.cpp`, `ws_data`), so a large ZMA file would have vanished. The page measures the message before sending it
  and refuses a larger one on the Sweep panel's line with its size. This program's own ZMA export, at 28 to 42 bytes a
line with its line end escaped, fits about 24 000 to 35 000 points.
- This page's own CSV has a text column. Save writes the calibration's description in a last column when the gain has
  physical units, so the FRA reader reads only the columns it uses and leaves the others, text included, alone.

**What it does not do.** It does not read other programs' CSV exports by their headers (F4, option B), take an offset
at import (F1), or merge a file imported twice (F6); an imported ZMA file has no coherence, measured ratio or
uncorrected impedance, so those readouts stay empty, and it is not corrected again when the calibration changes.

**The checks.** `gateway/checks/impedance_check.cpp`, Section 9, adds 41 checks of the reader and of the action
through the service (0 of 2204 failed); `ts_params_check` (78) and `files_check` (526) pass with the capture's new
field. `frontend/checks/fra_import_check.js` (28 checks) reads every layout and refusal;
`frontend/checks/fra_page_check.js` adds 19 for Import… and the minimum phase, and
`frontend/checks/impedance_page_check.js` 14 for Import ZMA…; all 34 Node checks pass. A static rendering of both pages
in a headless Edge, without a gateway, shows the two buttons in their rows. Neither import was tried against a running
engine and gateway with a real file; the gateway's part was checked through its message handler, the pages' through
their scripts with stand-ins.
