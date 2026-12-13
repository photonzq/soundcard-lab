"""Writes plan Section 57 (the stepped sine with any number of points, and the overview of other limits in
limits_review.md), updates the contract (interfaces.md, Sections 8.3's impedance message and 13) and two older plan
sentences that named 128 points as the FRA's largest, and adds this work's rows to the scripts archive's README. Run once
from notes/framework; refuses if an anchor is missing."""

from pathlib import Path

HERE = Path(__file__).resolve().parent.parent.parent  # notes/framework
PLAN = HERE / "framework_plan.md"
IFACE = HERE / "interfaces.md"
README = HERE / "scripts_archive" / "README.md"


def edit(p, pairs):
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        if s.count(a) != 1:
            raise SystemExit(f"{p.name}: anchor found {s.count(a)} times: {a[:70]!r}")
        s = s.replace(a, b)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", p.name)


SECTION = r"""## 57. The stepped sine with any number of points, and the other limits a user can hit

The user found that the FRA page's stepped sine stopped at 127 points, said that the number should have no limit, and
asked for an overview of other limits of that kind so that they could be removed. The overview is in
`limits_review.md`: about 150 limits, each with its value, where the code sets it and what forces it, grouped as
arbitrary (nothing needs the value), held by a fixed buffer (an array, a results slot or a field of the command record
that could grow), and genuine (Nyquist, full scale, file-format fields, memory guards). This section removes the first
one; the user decides which of the others go.

**Why 127.** Nothing in the measurement needed it. The engine kept the run's table in fixed arrays of 128 columns and
copied the whole table, after every point, into the FRA's results slot, which was sized once for 128 columns
(`kFraMaxPoints`); one column was kept for the 1 kHz point added inside the range, so the pages offered 127. Under
that, the generator's step schedule held at most 1024 steps in fixed arrays (`kMaxSteps`). A larger slot would only
have moved the limit, and copying the whole table after each point grows as the square of the points.

**The design taken.** The run's table lives in the engine in growing vectors, one column of eleven values per point,
limited only by memory, and each result carries a window of it:

1. After each point the worker publishes the newest `kFraWindowColumns` = 128 columns, with `first_column`, the
   window's first column, and `columns`, the table's columns so far, in `FraResultInfo` (results layout version 6).
2. A column never changes once published: $H_1$ travels un-normalized, and `norm_db` and `norm_deg` carry the
   measured value at 1 kHz, which the reader subtracts when `normalized` is 1. Before, the whole table was divided
   again whenever the 1 kHz point arrived.
3. The gateway appends each window's columns to its own table of the run. A window that starts beyond the columns it
   holds leaves a gap: it gave up reading for a while, or it started after the run had begun. It then asks for the
   first column it lacks with the status command it already sends every 0.25 s (code 72, `iargs[0]` = 1 + that
   column), and asks again at its next tick until it holds them all.
4. During the run the worker's next window starts at the column asked for; the request is served once and stays until
   then, so that two gateways on one engine do not clear each other's request. After the run the command thread
   publishes the window at once: complete for a complete run, partial for a cancelled or failed one.
5. The step schedule is allocated with the source, at the run's length, in one block that is freed with it; the run
   keeps its own copies of the frequencies and phase steps, since the source may be freed while the run still reads.

The window of 128 columns spans at least 11 s of measuring, since the shortest step (10 ms settle, 50 ms dwell, ramps
and gap) lasts about 90 ms and the gateway reads every 0.25 s; a gateway falls behind only when it attaches late or
stalls. The gateway sends a large table's partial results less often, at most about 4000 columns a second, since each
message carries the whole table; the complete result always goes out. The only refusals left are "Points: at least 2.",
"Too many points for the range." (the frequencies must stay distinct as float32, and the step count fits 32 bits) and
"No memory for that many points.". The Impedance page's points (its gateway clamp and its field) lose the cap too.

**Checks.** `gateway/checks/fra_check.cpp` (123 checks) feeds the gateway three windows: the first held, one beyond the
columns held left out and asked for (`iargs[0]` = 4), then the missing columns with the complete result, normalized:
all 7 columns, $H_1$ less the 1 kHz value and the phase wrapped (170° + 20° = 190° read as −170°), nothing asked for
once complete. The Impedance service's reference data now keeps the 500 points its settings message asks for.
`dsp_checks.cpp` refuses one point ("Points: at least 2.") and $2^{32} - 1$ points ("Too many points for the range.").
All 29 gateway check programs, the engine's diagnostic checks and the FRA, Impedance and page-logic page checks pass.

**Live.** `frontend/checks/fra_points_live_check.py` measures 300 points from 200 Hz to 10 kHz on the Windows test
computer, normalized at 1 kHz, with gateway A from the start, gateway B started while the run measured (after A held
more than 140 columns) and gateway C started after the run. A received 127 partial results, which grew past 128
columns and never shrank, and a complete table of 301 columns (the 300 points and the 1 kHz point added between them)
with the frequencies rising from 200 Hz to 10 kHz and the 1 kHz column at $3.6 \times 10^{-7}$ dB and
$-3.3 \times 10^{-6}$°. B, which first saw only the newest window, and C both ended with tables identical to A's
(largest difference 0). All checks passed.

"""


def main():
    edit(PLAN, [
        ("## References\n", SECTION + "## References\n"),
        ("""a residual delay of 0.25 ms (12 frames at 48 kHz), at 128 points from 20 Hz to 20 kHz (the FRA's largest stepped
sine), with""",
         """a residual delay of 0.25 ms (12 frames at 48 kHz), at 128 points from 20 Hz to 20 kHz (then the FRA's largest
stepped sine; Section 57 removed that limit), with"""),
        ("""| Which results | Stepped sine (up to 128 points) and swept""",
         """| Which results | Stepped sine (any number of points since Section 57) and swept"""),
    ])
    edit(IFACE, [
        ("`dbfs`, `low_hz`, `high_hz`, `points` (2 to 127), `settle_ms`",
         "`dbfs`, `low_hz`, `high_hz`, `points` (2 or more), `settle_ms`"),
        ("`iargs`: logarithmic point count, zero-based output, response and reference channels",
         "`iargs`: logarithmic point count (2 or more, no upper limit: framework_plan.md, Section 57), zero-based "
         "output, response and reference channels"),
        ("completed and total stages or steps. The reply gives the current status or failure message.",
         "completed and total stages or steps. The reply gives the current status or failure message. `iargs[0]`: 1 + "
         "the first column of the stepped table the caller lacks, or 0 for none (Section 13.2)."),
        ("""`FraResultInfo` at buffer byte 152 holds the run ID, level, settle, actual dwell, pilot
offset, channel selections and normalization flag.""",
         """`FraResultInfo` at buffer byte 152 holds the run ID, level, settle, actual dwell, pilot
offset, channel selections and normalization flag, and since results layout version 6 the window's first column, the
table's columns so far and the 1 kHz value (`norm_db`, `norm_deg`) that $H_1$ is to be divided by (Section 13.2)."""),
        ("""  With 1 kHz outside the range it is measured last, so the results so far stay unnormalized until the complete one.
""",
         """  With 1 kHz outside the range it is measured last, so the results so far stay unnormalized until the complete one.
- *Stepped sine, any number of points (framework_plan.md, Section 57):* the run keeps its table in memory, one column
  per point, limited only by memory, and each result holds a window of it: at most `kFraWindowColumns` = 128 columns
  from `FraResultInfo::first_column`, with `columns` the table's columns so far (all of them in the complete result).
  The window is the newest columns, or those from the first column a gateway lacks, which it asks for with `iargs[0]`
  of the status command (code 72: 1 + that column, 0 for none). The worker serves such a request with its next window,
  once, and a status command without one leaves it in place; after the run the command thread publishes the window at
  once, complete for a complete run and partial for a cancelled or failed one. $H_1$ (rows 1 and 2) travels
  un-normalized, so that a column never changes once published: `norm_db` and `norm_deg` give the 1 kHz value, which
  the reader subtracts when `normalized` is 1.
"""),
        ("""**In the gateway.** A partial stepped result goes to the pages as `fra_result` with `"partial": true`,""",
         """**In the gateway.** The gateway appends each window's columns to its own table of the run; a window beyond the
columns it holds leaves a gap, which its next status command asks for at the next tick. It divides $H_1$ by the 1 kHz
value and sends the whole table, a result still lacking columns as partial; a large table's partial results go out at
most every $2.5 \\times 10^{-4}$ s per column (about 4000 columns a second), a complete one always. A partial stepped
result goes to the pages as `fra_result` with `"partial": true`,"""),
    ])
    rows = """| `limits/engine_fra_unbounded.py` | The engine's side of the unbounded stepped sine (Section 57): growing table, windows of 128 columns, $H_1$ un-normalized with the 1 kHz value in the info, the status command's request, the step schedule allocated to the run's length, results layout version 6. | Historical |
| `limits/engine_fra_want_once.py` | A request for missing columns stays until served once, and a status command without one leaves it alone (two gateways on one engine). | Historical |
| `limits/gateway_fra_unbounded.py` | The gateway's side: the windows assembled into its own table, $H_1$ normalized, the request, partial results of large tables sent less often; the 127-point caps of the Impedance service and the two pages removed. | Historical |
| `limits/fra_check_windows.py` | Adds the window checks to `gateway/checks/fra_check.cpp`. | Historical |
| `limits/impedance_reference_points.py` | The Impedance service's reference data with the 500 points its settings ask for. | Historical |
| `limits/dsp_checks_points.py` | The FRA reply checks in `dsp_checks.cpp` with the new refusals. | Historical |
| `limits/notes_limits.py` | Inserts plan Section 57, updates the contract and these rows. | Historical |
"""
    raw = README.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    if "`limits/engine_fra_unbounded.py`" in s:
        raise SystemExit("README rows already present")
    s = s.rstrip("\n") + "\n" + rows
    README.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited README.md")


if __name__ == "__main__":
    main()
