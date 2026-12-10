"""Section 36.8: the end-to-end test of both gateways before the switch (Table 76), planned to run after the Python
gateway's faults (Section 36.7) are fixed. Inserted before the References; item 5 of Section 36.7's open items points
to it. Argument: the repository root.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
s = p.read_text(encoding="utf-8")

OLD_ITEM5 = """5. The live checks that need a tone heard should be run again on both gateways with a loopback cable or the speaker
   loud enough. The lock-in page's CSV exports, ported last, have passed `files_check` but not yet a live run."""
NEW_ITEM5 = """5. The live checks that need a tone heard should be run again on both gateways with a loopback cable or the speaker
   loud enough, and several pages have no live check through a gateway yet. Section 36.8 plans that test."""

SECTION = """### 36.8 The end-to-end test before the switch

The check programs of Section 36.7 compare the compiled gateway with the Python code on stand-ins and reference
values; only the live checks run it with the real engine, the real interface and the pages. Before the compiled
gateway replaces the Python one, both should pass one end-to-end test on the same engine build, the same interface and
the same setup, run back to back, so that any difference between them is the gateway's. The test runs once the Python
gateway's faults of Section 36.7 are fixed and merged, so that the Python side is the corrected reference.

**The setup.** This session's runs failed every check that needs a tone heard, on both gateways, because the tone
reached the microphone only 3 to 9 dB above the room (Section 36.7). Two setups are possible, and the choice is the
user's:

1. A loopback cable from an output to an input of the interface. The tone then arrives tens of dB above the noise, the
   FRA and impedance checks see a known path, and the room does not enter. It needs an interface with a line input,
   or a cable suited to a combined headset jack.
2. The built-in speaker and microphone, with the volume raised and the microphone close to the speaker. Nothing to
   connect, but the room's noise and reflections stay in the results, and the levels must be set so that the tone
   rises at least 12 dB, the threshold of `end_to_end_check.py`.

**The steps.**

1. Merge the Python fixes into main and the compiled gateway's branch; rebuild the engine and both configurations of
   the compiled gateway from that commit; run all 15 check programs of Table 75.
2. Run the engine's own live checks once (`engine_results_check`, `fra_parallel_check`, `genfilter_live_check`,
   `phase_coherence_check`, `passthrough_live_check`, `volume_live_check`). They talk to the engine directly, so they
   test the build and the setup, not a gateway.
3. Run the 13 live checks through a gateway (`gateway/tools/live_suite.py`) against the Python gateway, then against
   the compiled one, with the same setup, and compare them check by check.
4. Write the missing live checks of Table 76, each starting its gateway through `gateway_cmd.gateway_command()`, and
   run them against both gateways in the same way.
5. Render every page against each gateway in a headless Microsoft Edge with a fresh profile, operate its main
   controls, and compare the screenshots side by side.

The test passes when every check gives the same result on both gateways, and the only differences are those Section
36.7 lists as deliberate. A difference found here is either fixed in the compiled gateway or recorded there with its
reason.

*Table 76. The live checks of the end-to-end test: those that exist and run through a gateway, and those still to
write. "Tone" means the check needs a tone heard (setup 1 or 2 above).*

| Check | What it covers through the gateway | Needs | State |
|---|---|---|---|
| `end_to_end_check` | Scope, spectrum, tone on, moved and off, averaging and hold | Tone | Exists |
| `tone_bin_lock_check` | The tone locked to an FFT bin, its re-snap | Tone | Exists |
| `counters_reset_check` | The streams' counters reset (command 66) | None | Exists |
| `input_processing_check` | Windows' processing of a shared-mode input | None | Exists |
| `input_filter_end_to_end_check` | The input filter in the engine and the filtered ring | None | Exists |
| `delta_end_to_end_check` | The offset Delta measured through the gateway | Tone | Exists |
| `lockin_end_to_end_check` | Lock-in: generator reference, auto-phase, PLL | Tone | Exists |
| `feedback_end_to_end_check` | The feedback controller holding a setpoint | Tone | Exists |
| `calibration_end_to_end_check` | Calibration chain, exports, the equaliser in the engine | Tone | Exists |
| `sweeper_live_check` | The general sweeper, harmonic demodulator and meters' harmonics | Tone | Exists |
| `page_render_check` | The main page drawn and operated in a browser | None | Exists |
| `lockin_page_render_check` | The lock-in page drawn and operated | None | Exists |
| `persistence_render_check` | The scope's persistence picture | None | Exists |
| FRA through the gateway | Stepped and swept sine on the path, the response, `/fra/impulse`, the gated response, the CSV exports | Tone, loopback best | To write |
| Impedance through the gateway | A run on a known resistor, the result, its CSV and ZMA | A resistor and its wiring | To write |
| Recorder and Files page | Record a few seconds, list it, download raw, zip, WAV (and HDF5 when built); a snapshot, its files and zip; the trace CSVs | None | To write |
| Meters page | The level, rms and peak readings of a known tone | Tone | To write |
| Generator page | Rows added and removed, a source with a filter read back from the output ring, the pass-through rows | None | To write |
| Page screenshots | Every page against each gateway, side by side | None | To write |

"""

for old, new in ((OLD_ITEM5, NEW_ITEM5),):
    n = s.count(old)
    if n != 1:
        sys.exit(f"expected one match, found {n}: {old[:70]!r}")
    s = s.replace(old, new)
anchor = "\n## References\n"
if s.count(anchor) != 1:
    sys.exit("References heading not found once")
s = s.replace(anchor, "\n" + SECTION + "## References\n")
p.write_text(s, encoding="utf-8", newline="")
print("framework_plan.md: Section 36.8 inserted, item 5 updated")
