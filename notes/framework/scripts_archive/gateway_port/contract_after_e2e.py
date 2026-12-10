"""interfaces.md brought up to what both gateways do, where the end-to-end test's checks found the text behind
(framework_plan.md, Section 36.8, open item 5), and the two decisions taken after the test:

- Section 8: the page's `fra` message in the page-to-gateway table; `fra_reply`, `fra_status`, `fra_result`,
  `fra_impulse` and `fra_gate` in the gateway-to-page table.
- Section 8.4: the rule by which the page status reports breaks in the input (a time mismatch now counts only beyond
  one per session, as a discontinuity).
- Section 13: no idle generator needed to start (Section 8.5); the result's ten rows; a run ends in `complete`,
  `cancelled` or `failed`; `fra_impulse.sweep_s` is the length played.
- Section 8.2: the WAV downloads' content type.
- Section 15.5: a recording's name.
- Section 19.4: the Meters page's peak frequency follows the main page's measurement band.
- Section 25.4: the rows' refusal texts; the inputs' rows are set up, not playing, at the start.

Argument: the repository root.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"
s = p.read_text(encoding="utf-8")


def replace(old, new):
    global s
    n = s.count(old)
    if n != 1:
        sys.exit(f"expected one match, found {n}: {old[:70]!r}")
    s = s.replace(old, new)


def insert_after_line(prefix, text):
    """Inserts text (whole lines) after the one line that starts with prefix."""
    global s
    lines = s.split("\n")
    at = [i for i, l in enumerate(lines) if l.startswith(prefix)]
    if len(at) != 1:
        sys.exit(f"expected one line starting with {prefix[:60]!r}, found {len(at)}")
    lines[at[0] + 1:at[0] + 1] = text.rstrip("\n").split("\n")
    s = "\n".join(lines)


# ---- Section 8: the FRA's messages -------------------------------------------------------------------------------------
insert_after_line(
    "| `impedance` | the impedance page (Section 13.1), `action`:",
    "| `fra` | the FRA page (Section 13), from a page that shows the `fra` view: `action` `start` with `method` (`stepped` "
    "or `impulse`), `low_hz`, `high_hz`, `dbfs` (the level, dBFS), `outputs` (a mask; absent: the setting of Section 8.5), "
    "`output`, `response` and `reference` (input channels from 0; the reference −1 uses the generator), `filtered` (true: "
    "measured on the filtered input, Section 20.4); for `stepped` also `points`, `settle_ms`, `dwell_ms` and `normalize`; "
    "for `impulse` also `sweep_s`, `tail_s`, `trigger_level`, `excitation` (the codes of Section 13), `order` and `repeats`; "
    "a start is refused while a sweep of the Sweeps page runs. `cancel`. `gate` with `run`, `start_ms`, `end_ms`, "
    "`taper_ms`, `at_peak` (true: the phase from the peak) and `revision` (returned with the answer) |")
insert_after_line(
    "| `readout` | five times a second |",
    "| `fra_reply` | to the page that sent a `fra` `start` or `cancel` | `action`, `ok`, `message` (the engine's reply), "
    "`warning` (other signals on the driven outputs, Section 8.5), and after an accepted start `run` and `total` (the "
    "steps or stages), else null |\n"
    "| `fra_status` | when the measurement's status changes, to pages that show the `fra` view | `run`, `phase` (`idle`, "
    "`aligning`, `measuring`, `analyzing`, `complete`, `cancelled` or `failed`; a run ends in one of the last three, "
    "which the engine keeps until the next start), `done`, `total`, `message` |\n"
    "| `fra_result` | after a stepped sine, to pages that show the `fra` view, and to a page that newly shows it | `run`, "
    "`level_dbfs`, `settle_ms`, `dwell_ms`, `offset_frames`, `sample_rate`, `output`, `response`, `reference`, "
    "`normalized`, `filtered`, `rows` (the ten rows of Section 13, null where the engine has no value) |\n"
    "| `fra_impulse` | after a swept measurement, to pages that show the `fra` view, and to a page that newly shows it | "
    "`run`, `level_dbfs`, `low_hz`, `high_hz`, `sweep_s` (the length played, Section 13), `tail_s`, `first_frame`, "
    "`end_frame`, `peak_frame`, `sample_rate`, `output`, `response`, `reference`, `excitation`; the samples come from "
    "`GET /fra/impulse/{run}` |\n"
    "| `fra_gate` | to the page that sent a `fra` `gate` | the fields of `fra_impulse`, with `method`, `start_ms`, `end_ms` "
    "and `taper_ms` as applied (on whole samples), `at_peak`, `gate_resolution_hz`, `rows` (frequency in Hz, magnitude "
    "in dB, phase in degrees), `unwrapped_phase_deg` and `revision`; or `error` and `revision` |")

# ---- Section 8.4: the page status ---------------------------------------------------------------------------------------
replace(
    "*Table 8.4. The engine's accumulated statistics, their reset and the control on the pages.*",
    "The pages' status line says \"running, with breaks in the input (see the counters)\" while the input stream's "
    "counters show a break: gap events, repeated or refused packets, and discontinuities and time mismatches beyond one "
    "of each per stream session. The first packet of a session carries the driver's discontinuity flag in shared mode, "
    "and a stream's first time stamps may not yet agree with its positions, so one of each per session is not a break.\n\n"
    "*Table 8.4. The engine's accumulated statistics, their reset and the control on the pages.*")

# ---- Section 13 ---------------------------------------------------------------------------------------------------------
replace("while it runs. Start requires an idle generator and matching nominal sample rates.",
        "while it runs. Start requires matching nominal sample rates; other signals may play beside it (Section 8.5).")
replace("""The `fra` slot of kind 3 stores six float32 rows: frequency (Hz), gain (dB), wrapped phase (degrees), H2 gain,
H2 phase and coherence. In two-channel mode the first gain and phase are H1. A missing value is NaN in the mapping
and `null` in the JSON.""",
        """The `fra` slot of kind 3 stores ten float32 rows (`kFraRows`): frequency (Hz), gain (dB), wrapped phase (degrees),
H2 gain, H2 phase, coherence, THD (dB) and the 2nd, 3rd and 4th harmonics (dBc). In two-channel mode the first gain
and phase are H1; with one input, H2 and the coherence are missing. A missing value is NaN in the mapping and `null` in
the JSON. A run's status ends in `complete`, `cancelled` or `failed`, and the engine keeps it until the next start.""")
replace("""the ID, excitation and channel settings, signed first frame and signed peak frame. The gateway announces it with
`fra_impulse`.""",
        """the ID, excitation and channel settings, signed first frame and signed peak frame. The gateway announces it with
`fra_impulse`, whose `sweep_s` is the length played, not the one asked for: the synchronized sweep (excitation 0)
takes $L = \\max(1, \\mathrm{round}(f_1 T / \\ln(f_2/f_1)))/f_1$ for the length $T$ asked for and the band $f_1$ to $f_2$,
so that $f_1 L$ is a whole number, and plays $\\mathrm{round}(L \\ln(f_2/f_1) f_s)$ frames
(`gen_sweep_frames`, `engine/src/generator.cpp`).""")

# ---- Section 8.2: the WAV downloads ---------------------------------------------------------------------------------------
replace("### 8.3 What every page shares",
        "WAV downloads, a recording's stream and an impulse response alike, are sent as `audio/wav`.\n\n"
        "### 8.3 What every page shares")

# ---- Section 15.5: a recording's name -------------------------------------------------------------------------------------
replace("""recording's name, and it changes nothing in the engine. These are its interfaces; a change to any of them is made here
first.""",
        """recording's name, and it changes nothing in the engine. These are its interfaces; a change to any of them is made here
first. A recording's name is 1 to 64 of the characters A to Z, a to z, 0 to 9, `.`, `_` and `-`; the Files page's
listing also shows names of up to 80 such characters, so that files named by other means are listed.""")

# ---- Section 19.4: the Meters page's peak frequency -----------------------------------------------------------------------
replace("""harmonic readings of Section 26.6, and the CSV holds their rows.""",
        """harmonic readings of Section 26.6, and the CSV holds their rows. The peak frequency and the frequency from crossings
come from the gateway's readout (Section 18), whose band the main page's `measure` message sets (`f_lo`, `f_hi`): the
Meters page has no band of its own, so a room's hum below a tone is its peak unless the main page's band starts above
it.""")

# ---- Section 25.4: the rows ----------------------------------------------------------------------------------------------
replace("""each the pass-through of Section 23 (kind 11) from the start, from the filtered ring, at 0 dB, on the output of its number.""",
        """each the pass-through of Section 23 (kind 11) from the start, from the filtered ring, at 0 dB, on the output of its number, set up but not playing (`on` false) until the user switches it on.""")
replace("""kept settings; it is refused when every tone and source slot has a row.""",
        """kept settings; it is refused when every tone and source slot has a row ("every tone and source slot has a row").""")
replace("""`fra` cannot be removed.""",
        """`fra` cannot be removed ("the tone generator and the FRA excitation stay"), nor an input's row ("an input's row
stays; its On box switches it off"); a slot that cannot be stopped or whose filter stays on keeps its row, and its
message says "refused: it still plays, so the row stays" or "refused: its filter is still on, so the row stays".
Convert of `tone0`, `fra` or an input's row is refused ("this row has no choice of kind").""")
replace("""With no slot of that sort free it is
refused, and the row's message (the tone's or the source's `message`) says why.""",
        """With no slot of that sort free it is
refused, and the row's message (the tone's or the source's `message`) says why ("refused: no free tone slot (tones 2
to 4); remove a row first", or the same with "source slot (sources 1 to 8)").""")

p.write_text(s, encoding="utf-8", newline="")
print("interfaces.md updated")
