"""Adds plan Section 75.15 (a USB recording of a stream's start with usbmon: what it decides, the commands for three
short openings with the playback-first flag set and three with it cleared, the reader usbmon_start_read.py and where
the results go) after Section 75.14, and the archive rows of usbmon_start_read.py and of this script.

    python notes_usbmon_start.py REPO_ROOT

Every anchor must occur exactly once; the script stops without writing anything otherwise. The plan and the archive
index keep their own line endings (CRLF in a Windows checkout with autocrlf, LF otherwise)."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
archive = root / "notes/framework/scripts_archive/README.md"

END_7514 = """the flag set now, and an entry for 152a:8752 in the kernel's quirk table for good. A firmware from Topping built on a
newer lib_xua would remove the cause.
"""

SECTION = r"""
### 75.15 A USB recording of a stream's start would show what the E2x2 receives with and without the flag

Section 75.14 leaves one question to a measurement: what reaches the E2x2 in the first milliseconds of an opening with
the playback-first flag set and with it cleared. Figure 191 draws it from the kernel's rules; a recording of the bus
with usbmon, the kernel's USB monitor [U11], shows it as it happened. For each transfer of the capture endpoint 0x81
and of the playback endpoint 0x01 it keeps the microframe the transfer started in, its packets' sizes and statuses and
the first bytes of its data. That decides four things:

- the offset between the two streams' first packets, by Figure 191 24 or 32 microframes without the flag and 0 or 8
  with it;
- the sizes of the first packets each way, 24 frames expected in both; a playback packet of 25 frames at the start
  would pass the device's prefill alone and leave the converters almost no margin (Section 75.14);
- whether the capture's first packets carry the zeros that lib_xua sends while its capture FIFO fills (Section 75.14);
- how many playback transfers stay outstanding, two to four without the flag and about 12 with it, and whether any
  packet comes back with a non-zero status at the start.

The recording is made on the Linux computer once the E2x2 is free: three short openings with the flag as it is set
now, three with it cleared, and the flag set again afterwards. usbmon and tcpdump, which writes the recording, need
the administrator's rights, and the slip test runs as the user; `sudo -v` asks for the password once, so that the
recording started in the background does not stop to ask for it. Bus 3 is the E2x2's (USB device 3-1).

```
sudo modprobe usbmon
command -v tcpdump > /dev/null || sudo apt install -y tcpdump
cd ~/scm-linux && mkdir -p ~/usbmon && sudo -v && for i in 1 2 3; do
  sudo tcpdump -i usbmon3 -s 256 -U -w ~/usbmon/flag_$i.pcap & P=$!; sleep 2
  python3 ./frontend/checks/loopback_slip_test.py --openings 1 --seconds 5 --label usbmon_flag --results ~/usbmon/slip_flag.jsonl
  sleep 1; sudo kill -INT $P; wait $P
done
```

The flag is then cleared and the E2x2 detected afresh (Section 75.7), and the same loop records `noflag_1.pcap` to
`noflag_3.pcap` with the label `usbmon_noflag` and the results file `slip_noflag.jsonl`:

```
printf ';' | sudo tee /sys/module/snd_usb_audio/parameters/quirk_flags; echo
echo 0 | sudo tee /sys/bus/usb/devices/3-1/authorized; sleep 2; echo 1 | sudo tee /sys/bus/usb/devices/3-1/authorized; sleep 5
```

Afterwards the flag is set again as Section 75.7 sets it. The option `-s 256` keeps 256 bytes of each event: the
64-byte usbmon header, the 8 descriptors of a transfer (128 bytes) and the first 64 bytes of its data, about 1 MB per
second of recording. `scripts_archive/e2x2_rate/usbmon_start_read.py` reads the files and prints, for each, the first
transfers of both endpoints, the offset between the streams' first packets, the playback transfers outstanding, the
packet sizes over the first 50 ms and over the whole recording, and every packet with a non-zero status; its option
`--self-check` decodes a synthetic recording of known contents, and all 5 of its checks pass. The recordings and the
reader's output go to `research_records/e2x2_link/usbmon_start/`.
"""

ANCHOR_ROW = "| `e2x2_rate/notes_playback_first_mechanism.py` |"
ROWS = (
    "| `e2x2_rate/usbmon_start_read.py` | Reads usbmon recordings of a stream's start on the E2x2 (pcap files of "
    "`tcpdump -i usbmonN`, link type 220; plan Section 75.15): the first transfers of the capture endpoint 0x81 and "
    "the playback endpoint 0x01 with their submission and completion times, start microframes, packet sizes and "
    "statuses, whether the capture's first data are zeros, the offset between the streams' first packets, the "
    "playback transfers outstanding, the packet sizes over the first 50 ms and the whole recording, and every packet "
    "with a non-zero status. Arguments: the pcap files, `--transfers N`; `--self-check` decodes a synthetic "
    "recording of known contents (5 checks). | `../research_records/e2x2_link/usbmon_start/` once recorded |\n"
    "| `e2x2_rate/notes_usbmon_start.py` | Adds plan Section 75.15 (the usbmon recording of a stream's start: what it "
    "decides, the commands, the reader) and this row and that of `usbmon_start_read.py`. Argument: the repository's "
    "root. | Historical |\n")


def eol(path):
    """The file's own line ending, kept on writing."""
    return "\r\n" if b"\r\n" in path.read_bytes() else "\n"


def main():
    p = plan.read_text(encoding="utf-8")
    a = archive.read_text(encoding="utf-8")
    p_eol, a_eol = eol(plan), eol(archive)
    if "### 75.15 " in p:
        sys.exit("Section 75.15 is already there")
    if p.count(END_7514) != 1:
        sys.exit(f"the end of Section 75.14: found {p.count(END_7514)} times")
    if not p[p.index(END_7514) + len(END_7514):].lstrip("\n").startswith("## 76."):
        sys.exit("Section 75.14 is followed by something other than Section 76")
    if a.count(ANCHOR_ROW) != 1:
        sys.exit("the archive row of notes_playback_first_mechanism.py not found once")
    longest = max(len(line) for line in SECTION.splitlines() if not line.startswith(("  python3", "echo 0", "```")))
    if longest > 120:
        sys.exit(f"a line of the new text has {longest} characters")
    p = p.replace(END_7514, END_7514 + SECTION)
    j = a.index("\n", a.index(ANCHOR_ROW)) + 1
    a = a[:j] + ROWS + a[j:]
    plan.write_text(p, encoding="utf-8", newline=p_eol)
    archive.write_text(a, encoding="utf-8", newline=a_eol)
    print(f"Section 75.15 added (longest prose line {longest}); two archive rows added")


if __name__ == "__main__":
    main()
