## 32. Filter coefficients designed by other tools

The generator filter (Section 25) and the input filter (Section 20) take coefficients designed with another tool, such
as pyfda, SciPy, MATLAB or Octave, so that a filter made there need not be rebuilt from blocks (plan, Section 64). Both
read them with the same code (`gateway/src/coeff_import.h` and `.cpp`) and edit them with the same page fields
(`frontend/web/coeffparse.js`).

### 32.1 A set of coefficients

A set is an object with these fields; only the form's own list is read.

| Field | Meaning |
|---|---|
| `form` | `sos` (second-order sections), `zpk` (zeros, poles and gain) or `fir` (FIR taps); `fir` when absent |
| `fs_hz` | The sample rate the coefficients were designed at (Hz); required |
| `gain` | A factor on the whole filter: SciPy's $k$, the product of MATLAB's scale values, or 1 (the default) |
| `label` | A name for the summary, for example the file's (at most 120 bytes; longer is cut) |
| `sos` | Rows of six numbers $b_0, b_1, b_2, a_0, a_1, a_2$ as SciPy and MATLAB write them; at most 48 rows |
| `zeros`, `poles` | Roots in the $z$-plane, each $[\mathrm{Re}, \mathrm{Im}]$ (or a real number); at most 96 of each |
| `fir` | Taps of any length up to 4095 and any shape |

A field that is not as the table says is refused with the part named, for example "block 2 (coefficients): section 3
is not six numbers b0 b1 b2 a0 a1 a2", "…: tap 2 is not a number", "…: the form must be sos, zpk or fir" or "…: more
than 4095 taps".

What a set makes at the stream's rate $f_s$: a section per row, each divided by its $a_0$, the gain folded into the first
row's numerator; for `zpk`, sections paired as `scipy.signal.zpk2sos` pairs them (`pairing="nearest"`; more zeros than
poles add poles at $z = 0$, more poles than zeros add zeros at $z = 0$), with the gain $k$; for `fir`, the taps times the
gain. A root within $100 \times 2^{-53}$ of its size of the real axis counts as real; each root above the axis needs one
below it within $10^{-9}$ of its size of its conjugate, and the pair is replaced by its mean and that mean's conjugate.
The refusals, after the part's name:

| Reply | When |
|---|---|
| "no design rate is given" | `fs_hz` absent, null or not above 0 |
| "designed for 44100 Hz, but the stream runs at 48000 Hz; design it again at that rate" | `fs_hz` differs from the stream's rate by more than $10^{-9}$ of it |
| "no sections are given", "no taps are given" | An empty list for `sos` or `fir` |
| "49 sections, more than 48" (or 16 in the input filter); "300 taps, more than 255" | The part's limit |
| "section 1 has a0 = 0" | A row whose $a_0$ is 0 |
| "the zero 0.5+0.5j has no conjugate; complex zeros come in pairs" (and the same for a pole) | A complex root without its conjugate |
| "the pole 1.01+0j lies on or outside the unit circle (\|p\| = 1.01), so the filter would not be stable" | A pole of a `zpk` set with $\lvert p \rvert \ge 1$ |
| "a pole lies on or outside the unit circle (\|p\| = 1.1), so the filter would not be stable" | A section whose largest pole modulus is 1 or more |
| "the coefficients are not finite" | A value that overflowed in the division or the product |

An FIR is linear phase when its taps are symmetric or antisymmetric within $10^{-9}$ of the largest tap's size; it then
has the constant delay $(L-1)/(2 f_s)$ (plan, Eqs. 245 and 246).

### 32.2 The generator filter's block

A block of kind `coefficients` carries the fields of Section 32.1 beside `kind` and `bypass`. Its sections join the
cascade in the blocks' order and its taps the FIR (convolved with the other FIR blocks'), within the limits of Section
25.1. Its summary reads, for example, "coefficients, 6 second-order sections (ellip.csv)", "coefficients, 5 zeros and
5 poles" or "coefficients, FIR, 64 taps, not linear phase", and a refusal names it ("block 1 (coefficients): …"). When
the filter's FIR is not linear phase, `delay_ms` is null in the view and in `generator.filters`, `phase_deg` keeps the
FIR's own delay, and `gd_ms` is the group delay of plan Eq. (247); a point where the FIR's sum $S$ is within $10^{-9}$ of
$\sum \lvert h[n] \rvert$ counts as a null, as a section's zero does. The Generator page's block list offers
"Coefficients (imported)"; its design line and filter box read "64 taps, not linear phase" for such an FIR.

### 32.3 The input filter's imported part

The settings (the page's message, the state's `filter.channels[c].cfg`, the view's `cfg`) gain `imported`: `on` and
the fields of Section 32.1. The state and the view carry it only while it is on; a page's request that holds it asks
for a preview. Fields that cannot be read become the design's problem ("the imported filter: tap 2 is not a number").
Its sections follow the high-pass's and the low-pass's in the chain, before the parallel group, and share the 16
sections with them and with the calibration's equaliser (Section 22.2), which counts them. Its taps, times the gain,
run with the Gaussian low-pass's when both are on, convolved, at most 255 together ("the Gaussian low-pass and the
imported taps together need $N$ taps, more than 255", $N$ the two lengths' sum less one). Its summary reads "imported FIR, 64 taps, not linear phase" and
so on, after the sides'. The settling time is the slowest pole's decay by 80 dB plus the FIR's length. The FRA's
correction uses the response with the imported part. For an imported part alone, the passband reference of the plots
is the frequency of its largest gain on their grid.

With imported taps the gateway loads the FIR tap by tap: code 98 (`FILTER_TAPS`, Section 20.1) for every eight taps of
the FIR, under the apply's load number, then code 91 with the taps' count in `args[2]` and 0 in `args[1]`. Without
imported taps nothing changes: the engine makes the Gaussian from its width.

### 32.4 The pages

Both pages edit a set with the fields of `coeffparse.js`: the form (Second-order sections; Zeros, poles and gain; FIR
taps) with an information icon on its label that holds the formats and the part's limits; Designed at (Hz), which a
new set takes from the output's rate on the Generator page and from the input's on the Filters page; Gain, one number
or several that are multiplied; a box per list (Sections: b0 b1 b2 a0 a1 a2 per line; Zeros and Poles; Taps), each
with a Load file button that reads a `.csv`, `.txt`, `.tsv`, `.dat` or `.fcf` file into it and takes the file's name as
`label`; and a reserved line under the boxes that says what was read ("6 sections from ellip.csv"), or, in the caution
colour, what could not be read ("Not read: line 3 has 5 numbers; a section has six: b0 b1 b2 a0 a1 a2; the
coefficients read last stay in use"). Text that cannot be read sends nothing. The text may hold rows separated by new
lines, by semicolons as in MATLAB, or between a Python list's inner lists, numbers separated by spaces, tabs or
commas, and semicolons between columns when every one of several lines holds one; brackets, NumPy's `array(...)` and
`dtype=...`, an assignment's start (`b = `), comments after `%`, `#` or `//`, and rows of words (headings) are skipped;
in sections, the rows after a line `Scale Values:` are scale values whose product becomes the gain; as taps, a text
that holds a heading with "denominator" is refused. Complex numbers are written `0.5+0.2j`, `(0.5-0.2j)` or
`0.5000 - 0.2000i` (spaces on both sides of the sign; `0.5 -0.2i` is two numbers, as in MATLAB). Switching the form
drops the other forms' lists. On the Filters page the panel "Imported coefficients" follows the low-pass's, with its
tick box in its heading; its fields are disabled while it is off, a preset leaves it as it is, and Revert takes back
the applied one.

### 32.5 Checks

`gateway/checks/coeff_import_check` compares both parts with SciPy's designs (reference data from
`notes/framework/scripts_archive/fir_import/coeff_reference.py` in `gateway/checks/data/coeff_import.json`) and checks
the commands the input filter sends; `frontend/checks/coeffparse_check.js` checks the parser;
`genfilter_page_check.js` and `filters_page_check.js` check the fields on the pages; `engine/diagnostics/simd_checks`,
`dsp_checks`, `command_checks` and `input_filter_check.py` check the engine's general FIR and code 98 (plan, Table
123).
