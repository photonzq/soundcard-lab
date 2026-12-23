r"""The correlation page's interfaces as built, engine and gateway (framework_plan.md, Section 145): interfaces.md's new
Section 41 (what the engine computes, codes 23 to 26, the gateway's messages and state, the binary message of kind 12,
the results slot, the trace "correlation", presets, checks), Section 5's rows for the codes, code 37's row and Section
30.1 without the correlation forms; preset_file_format.md's audio_interface "active" lists and section "correlation"
(Table 2, Sections 6.1 and 7.10). The page's own subsection follows when the page is built. Anchored edits; a file
already edited is left as it is; the files keep their line endings.

Usage: python notes_correlation_interfaces.py <repository root>"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "decay_views"))
from md_wrap import wrap_md  # noqa: E402

E = []


def edit(path, old, new):
    E.append((path, old, new))


def W(text):
    return wrap_md(text)


IF = "notes/framework/interfaces.md"
PF = "notes/framework/preset_file_format.md"

# ---- Section 5's table: the codes 23 to 26, code 37 without the correlations ----------------------------------------------
edit(IF, "| 21 | `TONE_OFF` | tone number 0 to 3 | none | `results[0]`: output index of the ramp-out | Ramps the tone out |\n",
     "| 21 | `TONE_OFF` | tone number 0 to 3 | none | `results[0]`: output index of the ramp-out | Ramps the tone out |\n"
     "| 23 to 26 | `CORR_SET`, `CORR_ENTRIES`, `CORR_OFF`, `CORR_AVERAGE` | none | Section 41.2 | Section 41.2 | The "
     "correlation page's averager (framework_plan.md, Section 145) |\n")
edit(IF, "`iargs[0]` form (0 off, 1 magnitude, 2 real part, 3 and 4 the correlations, 5 the real part with its sign, "
         "linear)",
     "`iargs[0]` form (0 off, 1 magnitude, 2 real part, 5 the real part with its sign, linear; 3 and 4, the "
     "correlations, are refused as out of range: Section 41)")

# ---- Section 30.1: the correlation moved ---------------------------------------------------------------------------------
OLD30 = "### 30.1 Correlation against lag between two inputs\n"
NEW30_HEAD = "### 30.1 Correlation against lag: moved to the correlation page\n"
edit(IF, OLD30, NEW30_HEAD)

S41 = [
    "## 41. The correlation page and the active channels",
    W("The correlation page (framework_plan.md, Section 145, as decided in 145.7 to 145.17) shows the autocorrelations of "
      "single signals and the cross-correlations of pairs of them, averaged by an averager of the engine's own, whatever "
      "the main page's spectrum does; the main page's Cross-spectrum box keeps the magnitude and the real parts "
      "(Section 30.1). The list of active channels, held by the gateway for every page, decides which signals the page "
      "offers."),
    "### 41.1 What the engine computes",
    W("The averager (`engine/src/correlation.h`, `correlation.cpp`) runs on the processing thread and takes the pieces of "
      "the (filtered) input the spectrum takes. A setting names entries, each two signals $a$ and $b$ ($a = b$: the "
      "autocorrelation of $a$). A signal is an input channel (id 0 to 1023) or an output channel of the output stream "
      "(id $1024 + j$): the input's frame $n$ is paired with the output's frame $n - \\Delta$ (framework_plan.md, Eq. 14), "
      "read from the output's ring; the whole part of $\\Delta$ picks the frames and the fraction delays the output's "
      "transform by $e^{-i 2 \\pi k f / M}$. $\\Delta$ is none (0), command 35's offset, or the FRA's delay kept (code "
      "79), as the setting chooses; the main loop hands the averager the one in force before each poll, and a new value "
      "starts its average again."),
    W("Each signal an entry uses is cut into records of $N$ frames (1024 to 524 288, a power of two) advanced by the hop "
      "(the overlap at most 31/32), the record's mean removed. The circular estimator puts the record under Hann and "
      "transforms $M = N$ points; a row holds the lags $-N/4 \\ldots N/4$ ($N/2 + 1$ values), the plain form divided by "
      "Hann's own circular correlation at each lag (clamped below at $10^{-3}$). The linear estimator transforms the "
      "record padded with $N$ zeros ($M = 2N$); a row holds the lags $-(N - 1) \\ldots N - 1$ ($2N - 1$ values), the "
      "plain form's sum at lag $\\tau$ divided by its $N - |\\tau|$ products (framework_plan.md, Eq. 527). Each signal is "
      "transformed once a record."),
    W("The average keeps, for each autocorrelation, $|X_a|^2$; for each pair, $G_{ab} = \\overline{X_a} X_b$ (with $b$ "
      "inverted, its negative); for each signal, its record energy; all with the same weights: the mean since the start "
      "(linear, stopping at the count when one is set), the exponential mean of time constant the count after the first "
      "count records, or the latest record. A record holding an input sample at or above 0.999 FS on any input channel "
      "is left out when asked. A row is the inverse transform of its average over the square root of its signals' mean "
      "record energies (the plain form: one signal on both reads 1 at its lag, an autocorrelation exactly 1 at lag 0), "
      "or, for a pair's phase transform, of $G_{ab}/|G_{ab}|$, not divided (bins below $10^{-12}$ of the largest "
      "zeroed). A positive lag means $b$ is later than $a$. In the latest-record mode the records completing before the "
      "next publication are not transformed. A result is published at most every 1/30 s of capture, when a linear "
      "average completes, and after a setting, a hold, a clear, a new offset or a change of the averager's state."),
    "### 41.2 Commands",
    "| Code | Name | Target | Arguments | Results | Effect |\n|---|---|---|---|---|---|\n"
    "| 24 | `CORR_ENTRIES` | none | `iargs[0]` the first entry's index, `iargs[1]` the load number, `iargs[2]` the "
    "entries in this record (1 to 8); `args[0..7]` the entries, each a whole number: signal $a$ in bits 0 to 10, $b$ in "
    "bits 11 to 21, invert bit 22, phase transform bit 23 (`corr_entry_bits`) | none | Stages the entries of the next "
    "setting; a new load number drops those staged before |\n"
    "| 23 | `CORR_SET` | none | `iargs[0]` $N$, `iargs[1]` the entries (1 to 1024, staged under the load number), "
    "`iargs[2]` the load number, `iargs[3]` bits: 0 the estimator (0 circular, 1 linear), 1 to 2 the average (0 linear, "
    "1 exponential, 3 the latest record), 3 leave out a clipped record, 4 to 5 the offset (0 none, 1 command 35's, 2 the "
    "FRA's delay kept); `args[0]` the overlap, `args[1]` the count in records (linear: it stops there, 0 never; "
    "exponential: the time constant), `args[2]` a tag the results carry back, `args[3]` the shortest time between "
    "results (s) | `results[0]` the setting's generation, `results[1]` the lags a row holds, `results[2]` the most "
    "entries the slot holds at this $N$ and estimator, `results[3]` the hop | A new averager for the staged entries |\n"
    "| 25 | `CORR_OFF` | none | none | none | Stops the averager and frees its memory; the slot says it is off (no "
    "rows) |\n"
    "| 26 | `CORR_AVERAGE` | none | `iargs[0]` 0 Clear, 1 Stop (records cut but not added), 2 Continue | none | Acts on "
    "the average |",
    W("Code 23 is refused (`result_code` 3, the reason in `reply`) for a setting out of range (\"record length out of "
      "range\", \"overlap out of range\", \"average mode out of range\", \"correlation setting out of range\"), entries "
      "not all staged under its load number (\"entries not staged\"), an input not in the stream (\"entry K: channel not "
      "in the stream\"), an autocorrelation with invert or the phase transform, and more entries than the slot's room "
      "holds (\"too many entries: at most K at N points circular\"; framework_plan.md, Section 145.17); without an input "
      "stream with code 1. The engine keeps the last setting and sets it again, as a new averager, after a reopen of the "
      "input. An output signal is taken whatever the output stream; the averager waits, its state saying why, while the "
      "output is not open at the input's rate, lacks the channel, the offset chosen is not known, or the output has not "
      "written the frames yet."),
    "### 41.3 The gateway",
    W("**Page to gateway.** `{\"type\": \"active_channels\", \"table\": {\"inputs\": {DEVICE: [channels]}, \"outputs\": "
      "{...}}}` replaces the table of active channels; `{\"type\": \"active_channels\", \"direction\": \"input\" | "
      "\"output\", \"device\": DEVICE, \"channels\": [...]}` sets one device's list. A device is named as a preset names "
      "it (the device's name; an ASIO driver's name on a driver), the channels from 1; a device the table does not name "
      "has every channel active, and a device whose USB instance number changed is still matched (preset_file_format.md, "
      "Section 6.2). `{\"type\": \"correlation\", \"action\": \"settings\", \"settings\": {...}}` merges the fields "
      "given over the settings kept (the defaults when none): `nfft`, `estimator` (`circular`, `linear`), `overlap`, "
      "`average` (`none`, `linear`, `exponential`), `length_by` (`unbounded`, `count`, `seconds`), `count`, `seconds`, "
      "`reject_overload`, `offset` (`none`, `delta`, `fra`) and `entries`, a list of `{a, b, invert, phat}` with `a` "
      "and `b` `\"in<k>\"` or `\"out<k>\"` from 1; a value refused is kept as it was and named in the reply. "
      "`{\"type\": \"correlation\", \"action\": \"clear\" | \"stop\" | \"continue\"}` sends code 26, refused while no "
      "entry runs."),
    W("**What runs.** The entries whose signals are active and present (an output's at the input's rate) go to the "
      "engine, each once: staged by code 24 in records of eight under a new load number, then code 23 with the count in "
      "records (a duration converted with the hop, as the spectrum's); none: code 25. They are sent again when the "
      "settings, the table or the streams change, and to an engine found later; nothing is sent again for the same "
      "setting. An entry whose signal is inactive keeps its tick and waits."),
    W("**The state.** `correlation_settings` (null until a page sends its browser's copy, then the settings), "
      "`active_channels` (null until a page sends its table, then the table), `active` (`input_device`, `inputs`, "
      "`output_device`, `outputs`: the devices open and their active channels) and `correlation`: `state` (`off`, "
      "`running`, `no_offset`, `no_output`, `output_behind`), `entries_running`, `entries_dropped` (ticked, waiting for "
      "their channels), `generation`, `held`, `complete`, `max_entries`, and `message` and `level` (the reply to the "
      "last setting or action, path `correlation.message`, Section 8.3)."),
    W("**To the pages.** Each pass the gateway reads the newest result of the slot `correlation` and sends it to the pages "
      "that show the view `correlation` as a message of kind 12 (cached, so that a page that starts showing the view "
      "gets it at once), with each row's automatic peak (`meas_correlation_peak_range`): a pair's value of largest "
      "magnitude within `kCorrSearchFraction` = 0.7 of its lags ($0.7\\,N/4$ circular, $0.7 (N - 1)$ linear), an "
      "autocorrelation's largest value past its first zero crossing after lag 0, none when it does not cross zero there; "
      "each refined by a parabola through it and its neighbours where it is a local maximum, the height keeping its "
      "sign."),
    "### 41.4 The binary message",
    "Kind 12, little-endian:\n\n"
    "| Offset | Field | Type | Content |\n|---|---|---|---|\n"
    "| 0 | kind | uint32 | 12 |\n"
    "| 4 | rows | uint32 | The rows: the entries running; 0 when off |\n"
    "| 8 | lags | uint32 | Values a row holds |\n"
    "| 12 | flags | uint32 | Bit 3 a linear average complete, bit 6 held, bit 7 the input filtered |\n"
    "| 16 | x0 | float64 | The first lag (s) |\n"
    "| 24 | dx | float64 | The lags' spacing, $1/f_s$ (s) |\n"
    "| 32 | rate | float64 | The input's rate (Hz) |\n"
    "| 40 | equivalent | float64 | What the average is worth in independent records, overlap counted |\n"
    "| 48 | offset | float64 | The $\\Delta$ pairing the outputs' frames (frames); NaN for none |\n"
    "| 56 | tag | float64 | The setting's tag |\n"
    "| 64, 72 | first, end | float64 | The capture indices of the averaged records |\n"
    "| 80 | center | uint32 | The index of lag 0 in a row |\n"
    "| 84, 88 | nfft, hop | uint32 | $N$ and the hop |\n"
    "| 92 | estimator | uint32 | 0 circular, 1 linear |\n"
    "| 96 | records | uint32 | Records averaged |\n"
    "| 100, 104 | average, count | uint32 | The engine's mode (0 linear, 1 exponential, 3 latest) and its count |\n"
    "| 108 | state | uint32 | 0 off, 1 running, 2 no offset, 3 no output, 4 output behind |\n"
    "| 112 | offset source | uint32 | 0 none, 1 command 35's, 2 the FRA's delay kept |\n"
    "| 116, 120 | generation, rejected | uint32 | The setting's number; records left out for a clipped sample |\n"
    "| 124 | most entries | uint32 | The most entries the slot holds at this $N$ and estimator |\n"
    "| 128 + 24 r | row r | uint32, uint32, float64, float64 | Its entry (`corr_entry_bits`), 1 when it has an automatic "
    "peak, the peak's lag (frames) and height |\n"
    "| 128 + 24 rows | values | float32 | rows × lags, row after row |",
    "### 41.5 The results slot",
    W("Slot 13, `correlation`, kind `RES_CORRELATION` = 14 (results layout version 14), room for $2^{22}$ 32-bit values "
      "(`kCorrValues`), laid out flat: the rows of lags, then one uint32 per row, its entry. `CorrResultInfo` at byte 152: "
      "`generation`, `rejected`, `output_lost` (input frames whose output frames were not found), `offset_frames` (NaN: "
      "none), `tag`, `rows`, `lags`, `center`, `estimator`, `state`, `offset_source`, `max_entries`. The header's `x0` is "
      "the first lag in seconds, `dx` $1/f_s$, `nfft`, `hop`, `window` (Hann or rectangular), `segments`, `average`, "
      "`average_count`, `equivalent_segments`, `first_index` and `end_index`; flags `RESF_COMPLETE`, `RESF_HELD`, "
      "`RESF_FILTERED`. The rows one setting can tick are bounded by the room: at 524 288 points 15 circular or 4 linear, "
      "at 131 072 points 63 or 16, at 8192 points 1023 or 256 (framework_plan.md, Section 145.17)."),
    "### 41.6 The trace",
    W("The Files page's and the REST front end's trace `correlation` (`/api/trace/correlation.csv`, "
      "`/api/v1/traces/correlation`) is the newest result while entries run: one column per row, named `in1` for an "
      "autocorrelation and `in1-in2` for a pair (`_phat` for the phase transform, `_inv` with the second signal "
      "inverted), against lag in seconds from `x0`; its header gives `estimator`, `nfft`, `segments`, `sample_rate`, "
      "`lag_limit_s` (the search limit), `offset_frames` when an offset paired outputs, `peaks` (each row's `entry`, "
      "`lag_frames`, `delay_s` and `peak`, null without one) and the `settings`. The REST front end keeps the binary "
      "message under `correlation`."),
    "### 41.7 Presets",
    W("`audio_interface` gives each direction's `active` channels, saved for the devices open and loaded right after the "
      "streams for the device the preset names (preset_file_format.md, Section 6.1); the section `correlation` gives the "
      "page's settings (Section 7.10)."),
    "### 41.8 Checks",
    W("`engine/diagnostics/correlation_checks.cpp` (the averager: peaks at known delays with both estimators, the "
      "coefficient $1/\\sqrt{2}$, the phase transform's narrower peak, autocorrelations at 1 in every mode, inversion, "
      "rejection, output signals paired by an integer and a fractional offset and the states, the room and the "
      "refusals, the equivalent count, the descriptors, the latest record, the linear estimator's reach); "
      "`spectrum_extras_checks.cpp` (forms 3 and 4 refused); `command_checks.cpp` and `layout_dump.cpp` (slot 13); "
      "`gateway/checks/correlation_check.cpp` (the table, the settings, the commands, kind 12 and its peaks, presets); "
      "`main_check.cpp` (the peak rule over a range of lags); `files_check.cpp` and `preset_check.cpp` (no correlation "
      "from the spectrum; the active lists saved)."),
]
edit(IF, "## 42. Modulation on the generator's rows\n", "\n\n".join(S41) + "\n\n## 42. Modulation on the generator's rows\n")

# ---- preset_file_format.md ----------------------------------------------------------------------------------------------
edit(PF, "| `impedance` | Impedance | The Impedance page's settings and the loudspeaker parameters' settings | 7.9 |\n",
     "| `impedance` | Impedance | The Impedance page's settings and the loudspeaker parameters' settings | 7.9 |\n"
     "| `correlation` | Correlation | The correlation page's settings | 7.10 |\n")
edit(PF, "`audio_interface` holds `input` and `output`, each `{name, mode, rate, buffer}`, `buffer` optional.",
     "`audio_interface` holds `input` and `output`, each `{name, mode, rate, buffer, active}`, `buffer` and `active` "
     "optional; `active` lists the device's active channels from 1 (interfaces.md, Section 41.3), saved for the devices "
     "open and set, after the streams, for the device the preset names when it is the one open (framework_plan.md, "
     "Section 145.13).")
S710 = ["### 7.10 Correlation",
        "| Field | Value |\n|---|---|\n"
        "| `nfft` | The record length, a power of two from 1024 to 524 288 |\n"
        "| `estimator` | `\"circular\"` or `\"linear\"` |\n"
        "| `overlap` | 0 to 0.96875 |\n"
        "| `average`, `length_by`, `count`, `seconds` | As the spectrum's (Section 7.3), `average` `\"none\"`, `\"linear\"` "
        "or `\"exponential\"` |\n"
        "| `reject_overload` | true or false |\n"
        "| `offset` | `\"none\"`, `\"delta\"` (the offset record) or `\"fra\"` (the FRA's delay kept) |\n"
        "| `entries` | A list of `{a, b, invert, phat}`, `a` and `b` `\"in<k>\"` or `\"out<k>\"` from 1 (`a` equal to `b`: an "
        "autocorrelation) |",
        W("A field refused keeps the value in force and is named in the report (interfaces.md, Section 41.3).")]
edit(PF, "## 8. A complete example\n", "\n\n".join(S710) + "\n\n## 8. A complete example\n")


def apply(root):
    root = Path(root)
    cache = {}
    done = already = 0
    for path, old, new in E:
        if path not in cache:
            raw = (root / path).read_bytes().decode("utf-8")
            cache[path] = [raw.replace("\r\n", "\n"), "\r\n" in raw]
        text = cache[path][0]
        if text.count(new) == 1:
            already += 1
        elif text.count(old) == 1:
            cache[path][0] = text.replace(old, new)
            done += 1
        else:
            raise SystemExit(f"{path}: the anchor is there {text.count(old)} times: {old[:70]!r}")
    # Section 30.1's body: the old text replaced by a short paragraph (between its heading and Section 30.2)
    t = cache[IF][0]
    a = t.index(NEW30_HEAD) + len(NEW30_HEAD)
    b = t.index("### 30.2 ")
    body = "\n" + W("The cross row's correlation forms, 3 and 4, moved to the correlation page (Section 41; "
                    "framework_plan.md, Section 145.9): command 37 refuses them as out of range, the spectrum's `cross` "
                    "takes `\"off\"`, `\"magnitude\"`, `\"real\"` and `\"real_signed\"` (another name sets nothing), the "
                    "readout has no `correlation`, and the trace `correlation` is the correlation page's (Section "
                    "41.6). The Cross-spectrum box keeps the magnitude, the real part and the signed real part.") + "\n\n"
    if t[a:b] != body:
        cache[IF][0] = t[:a] + body + t[b:]
        done += 1
    for path, (text, crlf) in cache.items():
        (root / path).write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print(f"{done} edits made, {already} found made already")


if __name__ == "__main__":
    apply(sys.argv[1])
