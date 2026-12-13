"""Inserts plan Sections 65 and 66 (section65.md and section66.md beside this script) before the References, a paragraph
at the end of Section 24.6 on the same 48-frame step in a stepped run, the rate in the Linux table's row "The rate when
none is asked for", references [U1] to [U4] at the end of the reference list, the rows of this folder in the
archive's README, and the loopback check's paragraph in frontend/README.md. Each anchor must occur exactly once; the
files' line endings are kept. Argument: the repository root.

    python notes_e2x2.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
HERE = Path(__file__).resolve().parent


def edit(path, pairs):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"{path.name}: anchor found {n} times: {old[:70]!r}")
        t = t.replace(old, new)
    path.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(f"{path.relative_to(ROOT)}: {len(pairs)} edits")


def text(name):
    return (HERE / name).read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n"


PARA_246 = """A longer pilot at startup cannot track a subsequent phase change.

**The same step in a stepped run.** One of four stepped FRA runs at 192 kHz on the E2x2 carried the same extra delay
of 48 frames at every point, with the gain unchanged. Section 65.4 shows that 48 frames are two packets of the
streaming endpoints, 250 µs at any rate, and that the engine's counters did not see the step."""

ROW_OLD = "| The rate when none is asked for | 48 kHz, PipeWire's default clock rate, for a card and for the shared PCM. As built first |"
ROW_NEW = ("| The rate when none is asked for | 48 kHz, PipeWire's default clock rate, for a card and for the shared PCM. As "
           "built first; `--rate` and the Rate lists ask a card opened exclusively for another (`interfaces.md`, "
           "Section 17.6) |")

REFS = """
- [U1] ktoulgaridis, toppingctl, `PROTOCOL.md`, sections "Frame" (16-byte reports, the header, group, parameter,
  big-endian signed value, CRC-16 with the reflected polynomial 0xA001, initial value 0 and final XOR 0x785A over bytes
  0 to 10, the trailer 66 77), "Echo" (frames only for changed button registers and the Monitor Mix knob), "Value
  encodings" (levels as $V/2^{25}$, meters in tenths of a dB), the register tables, "Open questions" (no full-state
  read) and "Verified against" (E2x2 hardware V1.14, firmware V1.13; the frames from the project's own captures and
  replays); `README.md`, "Known limits" (the phone volume analog only); release v0.3.0, commit b526a115, 26 November
  2026; Apache-2.0 or MIT licence.
  https://github.com/ktoulgaridis/toppingctl/blob/b526a115309b70e2e3adb1433e788beea950124b/PROTOCOL.md
- [U2] LWN.net, "The Topping M62's vendor controls, on the component framework": the cover letter of version 8 of the
  hid-topping series (the vendor controls on the HID interface's interrupt endpoints, the control pipe's report
  requests stalling, the frame and its CRC-16/MODBUS over bytes 2 to 10, the subscription the host repeats every 2 s,
  the frames of the vendor's application driving an E2x2 OTG the same as the M62's, by its author's captures).
  https://lwn.net/Articles/1098441/
- [U3] ktoulgaridis, toppingctl, `packaging/linux/70-toppingctl.rules` and `packaging/linux/README.md` (the hidraw
  node of 152a:8752 given to the logged-in user with `TAG+="uaccess"`; installed with administrator rights), same
  commit as [U1].
  https://github.com/ktoulgaridis/toppingctl/blob/b526a115309b70e2e3adb1433e788beea950124b/packaging/linux/70-toppingctl.rules
- [U4] USB Implementers Forum, Universal Serial Bus Specification, Revision 2.0 (April 2000), Section 9.6.6, Table 9-13,
  `bInterval` (for high-speed isochronous and interrupt endpoints a period of $2^{\\mathrm{bInterval}-1}$ microframes of
  125 µs). https://www.usb.org/document-library/usb-20-specification
"""

README_ROWS = """

## The exclusive rate and the E2x2 test setup (`e2x2_rate/`)

Scripts of the exclusive-mode rate choice, the measurement band above DC's main lobe and the E2x2 test setup (plan
Sections 24.6, 65 and 66). The edit scripts replace exact pieces of text and refuse to write if a piece does not occur
as counted; they are the record of those edits, and the files in the repository are the current state. Run them with
the repository root as their argument unless a row says otherwise.

| Script | What it did | Status |
|---|---|---|
| `e2x2_rate/edit_pages_rate.py` | The Rate lists of the input and the output on the main page and the Generator page: the rows, `rates.js`, the lists filled from the device list and a chosen rate sent with the `input` or `output` message (`interfaces.md`, Section 17.6). | Historical |
| `e2x2_rate/resolve_engine_merge.py` | The merge of main's lost-device handling and engine without a device (plan Sections 61 and 62) into the rate choice in `engine_main.cpp`: the endpoints also by name, the rate's check before main's opening of a stream when none is open. | Historical |
| `e2x2_rate/edit_measure_dc_lobe.py` | The measurement band starts above DC's main lobe in `gateway/src/measure.cpp` and `scm_client/measure.py` (plan Section 65.3). | Historical |
| `e2x2_rate/regen_measure_references.py` | `main_measure.json` written again from `main_reference.py`'s measurement part for the band above DC's lobe, keeping the reference's own keys (maintained, not frozen). | `gateway/checks/data/main_measure.json` |
| `e2x2_rate/regen_sweep_measure.py` | The measured values of `sweep_calc.json` (`spectrum_case.measure_hit`, the spectrum fields of `fill_case` and of the scenarios' points) recomputed with the Python sweeper of the commit before its retirement, after checking that its power spectrum still gives the stored bins (maintained, not frozen). | `gateway/checks/data/sweep_calc.json` |
| `e2x2_rate/window_floor.py` | The THD+N of an ideal tone in the main page's measurement by window and by the samples' precision. | Plan Table 128 |
| `e2x2_rate/pilot_duration.py` | The fractional-delay fit's scatter and echo bias against the pilot's length, on synthetic trials. | Plan Section 24.6 |
| `e2x2_rate/fra_phase_probe.py` | The FRA results the FRA page receives during one stepped run on the E2x2 at 192 kHz, and the phase it plots; reuses `loopback_page_check.py`'s start and stop. Arguments: the repository root, then the check's arguments. | Plan Section 65.4 |
| `e2x2_rate/fra_phase_probe2.py` | The whole loopback check with the FRA page's received results recorded and, before the FRA screenshot, the phase the page holds and plots. Arguments as above. | Plan Section 65.4 |
| `e2x2_rate/parse_desc.py` | Decodes the E2x2's USB descriptors (the base64 of `sysfs`'s `descriptors` file) into configurations, interfaces, endpoints, audio-class units and the HID descriptor. Argument: the base64 file. | Plan Table 129 |
| `e2x2_rate/hid_crc_check.py` | The two published descriptions of the HID frames' CRC compared on 10 000 random frames. No argument. | Plan Section 66.2 |
| `e2x2_rate/fig_e2x2_hid.py` | Figure 163 of plan Section 66: the E2x2's front panel and the program (flow diagram, layout check). No argument. | `framework_e2x2_hid` |
| `e2x2_rate/notes_e2x2.py` | Inserts plan Sections 65 and 66 from the two files beside it, a paragraph of Section 24.6, the Linux table's rate row, references [U1] to [U4], these rows and the loopback check's paragraph in `frontend/README.md`. | Historical |
| `e2x2_rate/section65.md` | The text of plan Section 65, as inserted. | Plan |
| `e2x2_rate/section66.md` | The text of plan Section 66, as inserted. | Plan |
"""

README_FRONT_OLD = """every page rendered in a headless Edge (framework_plan.md, Section 36.8). The tone checks take `--dbfs` for a quiet
room.
"""
README_FRONT_NEW = README_FRONT_OLD + """
`frontend/checks/loopback_page_check.py` checks an interface whose output 1 is cabled to inputs 1 and 2, at one
exclusive rate, through the pages in a headless browser (framework_plan.md, Section 65): it chooses the interface and
the rate in the main page's lists, plays tones and reads the gains and the measurements (also with the 7-term
Blackman-Harris window, where a digital loop must show at least 120 dB below the tone), measures the output-to-input
offset, runs a stepped FRA, and chooses the devices the engine started on again. It refuses to start while another
engine runs and plays sound on the interface's outputs:

```
python frontend/checks/loopback_page_check.py --device E2x2 --rate 192000 --out DIR
python frontend/checks/loopback_page_check.py --device E2x2 --rate 48000 --high-freq 15000 --high 20000 --out DIR
```

`frontend/checks/e2x2_gain_stability.py` records the gain and phase of such a loop with the lock-in for an hour
(framework_plan.md, Section 53), with the columns `scripts_archive/lockin_gain_stability.py` reads.
"""


def main():
    plan = ROOT / "notes" / "framework" / "framework_plan.md"
    sections = text("section65.md") + "\n" + text("section66.md") + "\n## References\n"
    raw = plan.read_bytes().decode("utf-8").replace("\r\n", "\n")
    last_ref = raw.rstrip("\n").rsplit("\n- [", 1)[1].split("\n")[0]  # the first line of the list's last entry
    edit(plan, [
        ("A longer pilot at startup cannot track a subsequent phase change.", PARA_246),
        (ROW_OLD, ROW_NEW),
        ("\n## References\n", "\n" + sections),
    ])
    raw = plan.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    if t.count("\n- [" + last_ref) != 1 or not t.endswith("\n"):
        raise SystemExit("the reference list's last entry is not where it was expected")
    t = t + REFS.lstrip("\n")
    plan.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print("framework_plan.md: references [U1] to [U4] appended")

    readme = ROOT / "notes" / "framework" / "scripts_archive" / "README.md"
    raw = readme.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n").rstrip("\n") + README_ROWS
    readme.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print("scripts_archive/README.md: the e2x2_rate rows appended")

    edit(ROOT / "frontend" / "README.md", [(README_FRONT_OLD, README_FRONT_NEW)])


if __name__ == "__main__":
    main()
