"""Inserts plan Section 69.5 (section69_5.md beside this script) before the References, points Section 69.4 at it (in
the plan and in the inserted copy section69.md), and adds this change's rows to the archive's README. Each anchor must
occur exactly once; the files' line endings are kept. Argument: the repository root.

    python notes_usbmon.py <repository root>"""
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
    print(f"{path.name}: {len(pairs)} edits")


OLD_694 = """USB audio driver and the device's own buffer both hold the playback's timing; whether the two packets of silence came
from the driver or from the device is not yet told apart. A recording
of the USB traffic during a slip (`usbmon` on the computer, which needs administrator rights) would show whether the host
sent the two packets as zeros. A digital loop channel, as on the E2x2, shows a slip exactly and at once; a program that
reserves one loop channel for a timing pilot could detect every slip and correct its alignment, which is a choice for the
user.
"""
NEW_694 = """USB audio driver and the device's own buffer both hold the playback's timing. A recording of the USB traffic during
two slips tells which of them inserts the silence: the device (Section 69.5).
"""

ROW_ANCHOR = ("| `../research_records/e2x2_link/` | The probes' records: `run1`, `run_48000`, `run_96000` and `run_replug` "
              "with the bad connection (plan Section 69.2), `run_fixed` and `slip192_1` to `slip192_4` the five openings of "
              "Table 135, the rate counts of Table 134 and the slip's window. | Plan Section 69 |\n")
ROWS = ROW_ANCHOR + """| `e2x2_rate/usbmon_openings.sh` | Opens the E2x2's streams up to N times with `e2x2_chop_probe.py` while `tcpdump -i usbmon3` records USB bus 3, keeping a recording only for an opening whose digital loop slipped, until two have (plan Section 69.5). Needs the `usbmon` module and read access to `/dev/usbmon3`. | `../research_records/e2x2_link/usbmon/usbmon_series.txt` |
| `e2x2_rate/pcap_slip.py` | Reads a usbmon recording (pcap, link type 220): the packet sizes and silent packets of each direction, and the capture packets' error statuses and their times. Argument: the pcap. | `usb_<k>.pcap.slip.json` |
| `e2x2_rate/pcap_slip2.py` | Joins the playback packets the host submitted and the capture packets the device returned into two signals, demodulates every cycle of the tone on channels 1 and 3 of each, lists lasting phase steps and runs of zeros, and saves both directions' samples within 10 ms of the first zero run on the returned digital loop. Argument: the pcap. | `usb_<k>.pcap.wire.json`, `usb_<k>.pcap.window.npz` (plan Table 136) |
| `e2x2_rate/fig_wire.py` | Figure 170 of plan Section 69.5: the host's playback and the device's returned digital loop around a slip, from the USB wire. Argument: the window file. | `framework_e2x2_wire` |
| `e2x2_rate/notes_usbmon.py` | Inserts plan Section 69.5 from the file beside it, points Section 69.4 at it, and adds these rows. | Historical |
| `e2x2_rate/section69_5.md` | The text of plan Section 69.5, as inserted. | Plan |
| `../research_records/e2x2_link/usbmon/` | The four recorded openings of Table 136: the series' output, each opening's probe report and analysis, tcpdump's counts, and for openings 2 and 4 the summaries of both readers and the samples around the slip (the recordings themselves, 360 MB each, are not kept). | Plan Section 69.5 |
"""


def main():
    plan = ROOT / "notes" / "framework" / "framework_plan.md"
    section = (HERE / "section69_5.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n"
    edit(plan, [(OLD_694, NEW_694), ("\n## References\n", "\n" + section + "\n## References\n")])
    edit(HERE / "section69.md", [(OLD_694, NEW_694)])
    edit(ROOT / "notes" / "framework" / "scripts_archive" / "README.md", [(ROW_ANCHOR, ROWS)])


if __name__ == "__main__":
    main()
