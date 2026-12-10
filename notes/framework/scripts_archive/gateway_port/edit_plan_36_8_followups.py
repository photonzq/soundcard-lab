"""Section 36.8's open items after the follow-ups: the WAV content type unified, the start-up time mismatch no longer a
break (the user's decisions), the Files page's list naming the FRA's impulse and gated response, and the contract's
text brought up to both gateways. Argument: the repository root.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
s = p.read_text(encoding="utf-8")

old = """2. The WAV download's content type is `audio/x-wav` from the Python gateway and `audio/wav` from the compiled one.
3. The page status reads "running, with breaks in the input" on either gateway when the engine's input counters show
   one time mismatch at the stream's start; whether that first mismatch should count, as the first discontinuity of a
   session already does not, is the user's decision.
4. The existing render checks' refused WebSocket connections are not yet explained.
5. The contract's text lags behind both gateways in places the new checks found: the page's `fra` message and its
   replies are not in Section 8's table; a run's phase ends in `complete`, not `idle`; `fra_impulse.sweep_s` is the
   length played; Section 13 still says the FRA slot has six rows (both gateways send ten); `files.available` never
   lists `fra_impulse` or `fra_gated`, which `/api/trace` serves; the Meters page's peak frequency follows the main
   page's measurement band, which the Meters page cannot set; recording names are limited to 64 characters by both
   gateways but 80 by the listing; and the refusal texts of the Generator page's rows are not fixed.
6. The impedance check through a gateway needs a known resistor wired to the interface."""
new = """2. The existing render checks' refused WebSocket connections are not yet explained.
3. The impedance check through a gateway needs a known resistor wired to the interface.

**Settled after the test.** The user decided that a time mismatch at a stream's start is no break in the input: both
gateways now count time mismatches, as discontinuities, only beyond one per stream session (interfaces.md, Section
8.4), and with one mismatch at start-up every page reads "running". WAV downloads are `audio/wav` from both gateways
(the Python gateway's file response had guessed `audio/x-wav`), the type most programs recognise. The Files page's list
of traces names the swept impulse response and the gated response when they exist, as `/api/trace` serves them, in
both gateways. The contract's text now matches both gateways where the checks found it behind: the page's `fra`
message and the five FRA messages to pages (Section 8), the status rule (8.4), the WAV type (8.2), the ten rows of an
FRA result, a run ending in `complete`, `cancelled` or `failed`, and `sweep_s` as the length played (13), a
recording's name (15.5), the Meters page's peak frequency following the main page's band (19.4), and the rows'
refusal texts with the inputs' rows set up but not playing (25.4)."""
if s.count(old) != 1:
    sys.exit("open items not found once")
s = s.replace(old, new)
p.write_text(s, encoding="utf-8", newline="")
print("framework_plan.md: Section 36.8's open items updated")
