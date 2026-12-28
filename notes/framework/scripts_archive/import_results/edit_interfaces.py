"""interfaces.md for the import of FRD, CSV and ZMA files (plan Section 169): in Section 13.1 a part "A ZMA file
imported" (the action device_import, the reader's rules, the result and the state while the file stands, the files,
the T/S captures, the page's button and its limit, the checks) and the Thiele-Small part naming the captures' field
imported; in Section 30.6 a part "Import from a file" (the button, the layouts read, the entry made, the minimum phase
asked of the gateway, the note line, the result line and Save's name) and its checks. Exact replacements found once;
the file keeps its line ends.

    python edit_interfaces.py REPOSITORY_ROOT
"""
import sys
from pathlib import Path

P = Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"

ZMA = """\
- **A ZMA file imported** (framework_plan.md, Section 169; the user's choice: the file sent to the gateway and read
  there, standing as the device's result until the device's next sweep). Import ZMA… in the Sweep panel
  (`#imp-zma-import`, a hidden `#imp-zma-file`) sends `{type: "impedance", action: "device_import", name, text}`, the
  file's name and its whole text. A page message holds 1 MiB at most (`server.cpp`, `ws_data`), so the page refuses a
  larger message itself, on the Sweep panel's line until that panel's next action: "Not imported: big.zma is too large
  to send, 1.1 MiB as a message, 1 MiB at most." The gateway reads the text with `imp_zma_parse`
  (`impedance_calc.cpp`): a line per frequency, "frequency |Z| phase" in Hz, ohm and degrees, the fields separated by
  spaces, tabs, commas or semicolons, with a decimal point; a line whose first field is not a number (a header, a
  comment starting with `*`, `#` or `;`) and an empty line skipped, a UTF-8 byte-order mark left out; the points sorted
  by frequency, a frequency repeated kept once (its first line). It refuses, in the Sweep panel at the level `error`,
  "The file was not imported: " and the reason, a line that starts with a number but holds fewer than three, a value
  not finite, a frequency not above 0 Hz, a negative $|Z|$, a decimal comma (a comma between two digits on a line whose
  fields are separated by spaces, tabs or semicolons), more than 200 000 points or fewer than two; and while the device
  is being swept, so that the sweep's result does not replace the file the moment after ("the device is being swept;
  wait for its sweep or cancel it"; the page greys the button then). A file read replaces the device's sweep: the
  `impedance_result` is built from it (`imported_result_message`) with run 0, `measured_at` the time it was imported, a
  field `imported: {name, points}` (the name its last path component, without control characters, at most 200 bytes),
  the impedance as written with no calibration applied, the representations from it, the flags its values show (2 no
  signal for a value not finite, 512 negative resistance; `imp_import_flags`), `used` and `skipped` empty, and `raw_re`,
  `raw_im`, `coherence`, `h_re`, `h_im` and the `params` as lists of nulls of the same length. The state's `device`
  gives run 0, the time and `imported: NAME`, with `differs` empty. The CSV's first comment line names the file
  ("impedance imported from NAME (a ZMA file: |Z| and phase; no calibration applied, no coherence or measured ratio)")
  with the time it was imported (`imported:` and `imported_unix:`); the ZMA, the Files page's trace (its title and
  `info.imported` naming the file) and the T/S captures take it as they take a sweep. The device's next sweep result,
  and Clear of the device ("The imported file was cleared."), end it; a calibration change leaves it as imported. The
  page's result bar reads "Imported from NAME at 20:46:57 · 3 points · |Z| and phase as the file gives them, no
  calibration applied"; the readout of $H_m$ at the cursor reads "-", Uncorrected draws nothing for it, and Clear asks
  "Clear the imported file NAME? The file itself stays." Checks: `gateway/checks/impedance_check.cpp` (Section 9),
  `frontend/checks/impedance_page_check.js`.
"""

FRA = """\
**Import from a file** (framework_plan.md, Section 169; the user's choices). `#fra-hist-import` (Import…), first in the
row, with a hidden `#fra-hist-import-file`, adds a response read from a file by `web/fra_import.js` (`FraImport.parse`)
to the list as an entry of its own, shown and picked last, its key `import:` with the time and a number, so that each
import makes a new entry. The layouts it reads, which the panel's information lists too:

- a line per frequency, the fields separated by semicolons where the line has one, else by commas (an empty field a
  value missing), else by spaces and tabs; a decimal point, a decimal comma (a comma between two digits on a line
  separated by semicolons, or on one whose numbers are separated by spaces or tabs) refused; a UTF-8 byte-order mark
  left out; a line starting with `#`, `*` or `;` a comment;
- the first other line that does not start with a number, before any point, is a header: one naming `frequency_hz`
  and a gain column picks the columns by name, as this page's own CSV files of Save and Save norm. write them: the gain
  from `gain_db`, `relative_gain_db`, `h1_db` or `gain_db_re_ref`, the phase from `phase_deg`, `relative_phase_deg`,
  `h1_phase_deg` or `phase_deg_re_ref`, and `snr_db` where it is there, the other columns (the physical gain, the
  calibration's text) left out; any other header is skipped, and the columns are then the frequency in Hz, the gain in
  dB and, where there is a third, the phase in degrees (an FRD file's), further columns left out;
- a point needs a frequency above 0 Hz and a gain; one whose gain is missing (empty, NaN, inf, null or -) is left out,
  and so is one whose phase is missing while other points have one; the points are sorted by frequency, a frequency
  repeated is kept once (its first line); 2 to 200 000 points. A line that starts with a number and holds text in a
  column read, a frequency not above 0 Hz, or one column only refuses the file.

The dB are a gain, as written (the user's choice): a file of dB SPL becomes a gain of so many dB. The phase is unwrapped
along the sorted frequencies. The entry's `result` is `{type: "fra_result", run: 0, method: "impulse", output: 0,
response: 0, reference: -1, normalized: false, stored_only: true, imported: {name, format, min_phase, points,
skipped}, rows: [f, dB, deg], unwrapped_phase_deg, low_hz, high_hz}` with `snr_db` where the file has one: drawn as a
line like a swept run (method `impulse`, as Store's entry of a swept run), its phase not taken as continuous
(`stored_only`), `format` "FRD" (the extension `.frd`), "this page's CSV" (a header naming the columns), "text" or
"text, the first three columns". A file without a phase is not added at once: the page sends `{type: "fra", action:
"min_phase", id: "import:N", f, mag_db}`, the gateway's minimum phase of a gain (`fra.cpp`, `fra_min_phase` in
`fra_calc.cpp`: Bode's gain-phase relation on a uniform $\\ln f$ grid, the gain continued beyond the band by its edge
slopes), and adds the entry with the reply's `min_phase_deg` as its phase and `min_phase: true` when the reply
`{type: "fra_min_phase", id, ok, min_phase_deg}` with that id comes; without the gateway connected, or with a reply
that failed, the file is refused. The note line (`#fra-history-note`) says what Import… did until the next action in the
list: "Imported woofer.frd as #25: 4 points, 20 Hz to 2 kHz", with ", the phase its minimum phase" and ", 2 points left
out" where they apply; "Importing tweeter.csv: computing the minimum phase of its gain…" while it waits; "Not imported:
NAME: " and the reason, in the error colour. The list's row reads "#25 imported · woofer.frd · 20:53"; the result line
"Measurement 25 · imported from woofer.frd (FRD): 4 points, gain and phase", or "… gain and the minimum phase of its
gain", ", with its SNR" where it has one. Save writes it as `fra-N.csv`, without "-gated". Everything else reads it as
a measurement: Ref, 1k Norm, Save norm., the curve fit (without an SNR its points weighed relatively; the user's
choice: a missing SNR is passed over quietly), the time response (from the response, at the input's sample rate, or
48 kHz without one) and the plots relative to a reference. Checks: `frontend/checks/fra_import_check.js` (the reader)
and `frontend/checks/fra_page_check.js` (the button, the minimum phase, the notes).

`frontend/checks/fra_page_check.js` checks the list's order,"""

EDITS = [
    ("""- **Flags.** The bits are 1 ratio ($|Z|/R$ outside 0.01 to 100, the owner's choice),""",
     ZMA + """- **Flags.** The bits are 1 ratio ($|Z|/R$ outside 0.01 to 100, the owner's choice),"""),
    ("""  T/S state travels in view-scoped `impedance_ts` messages rather than `state.impedance`. Checks:""",
     """  T/S state travels in view-scoped `impedance_ts` messages rather than `state.impedance`; a capture of an imported
  ZMA file has run 0 and `imported` naming the file in its `free` or `loaded` summary, and the CSV's note names it
  ("free-air imported from NAME"). Checks:"""),
    ("""`frontend/checks/fra_page_check.js` checks the list's order,""", FRA),
]

raw = P.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
for old, new in EDITS:
    n = s.count(old)
    if n != 1:
        sys.exit(f"found {n} times: {old[:70]!r}")
    s = s.replace(old, new)
P.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("edited", P.name)
