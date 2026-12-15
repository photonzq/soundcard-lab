"""Adds plan Section 75.7 (the playback-first test on the Linux computer: how the option quirk_flags of snd-usb-audio
is set for the E2x2, checked, used for the slip test and undone, with the driver code behind each step, and the end of
the run of 1200 s), reference U20 after U19, and the archive row of this script.

    python notes_playback_first.py REPO_ROOT

Each anchor must occur exactly once; the script stops without writing anything otherwise. The plan and the archive
index keep their own line endings (CRLF in a Windows checkout with autocrlf, LF otherwise)."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
archive = root / "notes/framework/scripts_archive/README.md"

END = """- Openings at 48 kHz under Linux: by Eq. (265) the lattice keeps a period near 11.5 s if it comes from the clock
  offset, while a cause tied to frames would change it.
"""

SECTION = r"""
### 75.7 The playback-first test on the Linux computer: how the flag is set, checked and undone

The first observation of Section 75.6 starts the E2x2's playback before its capture, with about 12 ms of playback
queued. It is recorded here as it was set up on the evening of 14 December 2026, whatever it shows, so that it can be
repeated and traced. The run of 1200 s had stopped after 20 openings, during the 21st at 18:53 by the computer's
clock. Its complete file, the 19 openings of Section 74.7 and a 20th with slips of 49 frames at 0.74 s and of 47
frames at 199.82 s, is `research_records/e2x2_link/slip_test/linux_1200s/slip_results_all20.jsonl`, and the E2x2 was
free.

The option `quirk_flags` of `snd-usb-audio` can be written while the module is loaded (`sound/usb/card.c`, line 129,
mode 0644) and takes entries of the form `VID:PID:FLAGS`, the flags given by name or as a hexadecimal number
(`Documentation/sound/alsa-configuration.rst`, the option `quirk_flags`; `sound/usb/quirks.c`,
`snd_usb_init_quirk_flags_parse_string`, lines 2588 to 2675 [U20]). The driver reads it when a device is probed
(`card.c`, `snd_usb_init_quirk_flags`, lines 714 to 736, called at line 797), so the E2x2 has to be detected again after
the option is written, and the flag adds to the one the built-in table gives every device of the vendor 152a,
`dsd_raw` (`quirks.c`, line 2445). The driver compares flag names whole with `strcasecmp`
(`snd_usb_quirk_flags_from_name`, lines 2536 to 2549), so the string must be written without the newline that `echo`
appends. `playback_first` is bit 4, 0x10.

The flag is set by

```
printf '152a:8752:playback_first' | sudo tee /sys/module/snd_usb_audio/parameters/quirk_flags; echo
```

and the driver's debug messages, which the checks below read, are switched on by

```
echo 'module snd_usb_audio +p' | sudo tee /sys/kernel/debug/dynamic_debug/control
```

The E2x2 is detected again without unplugging it by withdrawing its USB authorization and restoring it. Its USB device
was 3-1, bus 3 and port 1, when the test was set up; after a cable has been plugged in again,
`grep -l 152a /sys/bus/usb/devices/*/idVendor` finds it.

```
echo 0 | sudo tee /sys/bus/usb/devices/3-1/authorized; sleep 2; echo 1 | sudo tee /sys/bus/usb/devices/3-1/authorized
```

The flag has taken effect when the kernel's log shows "From module param apply quirk flag playback_first for device
152a:8752" beside the line for `dsd_raw` (`quirks.c`, `snd_usb_apply_flag_dbg`, lines 2551 to 2571). Were it to show
"unknown flag" instead, the hexadecimal form `152a:8752:0x10` would be written in the first step.

```
sudo dmesg | grep -i "quirk flag" | tail -4
```

The slip test then runs with the settings of the openings of 500 s of Section 74, into a results file of its own:

```
cd ~ && nohup python3 ./scm-linux/frontend/checks/loopback_slip_test.py --openings 20 --seconds 500 --label playback_first --results slip_results_playback_first.jsonl > output_pf.log 2>&1 < /dev/null & tail -f output_pf.log
```

Once the first opening has started, the log shows whether the playback started first: with the flag the driver
reports "12 URBs submitted for EP 0x1" when the playback starts (`endpoint.c`, line 1644), without it "No URB
submission due to implicit fb sync" (line 1598). The debug messages are switched off afterwards.

```
sudo dmesg | grep -E "EP 0x1|implicit fb" | tail -6
echo 'module snd_usb_audio -p' | sudo tee /sys/kernel/debug/dynamic_debug/control
```

The flag does not survive a reboot. It is cleared by writing an entry that names no device, followed by the detection
above. Writing a number instead, such as 0, would take the option's older meaning, flags for a card by its position,
and that bypasses the built-in table, `dsd_raw` included (`card.c`, lines 720 to 725).

```
printf ';' | sudo tee /sys/module/snd_usb_audio/parameters/quirk_flags; echo
```

Without the flag, 60 of the 64 openings of 500 s slipped and all 20 openings of 1200 s, at 0.0020 slips per second from
20 s on (Sections 74.1 and 74.7). Because the early slips differed between the night's run and the afternoon's
(Table 155), a run without the flag at a similar time of day gives the fairer comparison. The test's results go to
`research_records/e2x2_link/slip_test/linux_playback_first/` when they are copied from the computer.
"""

REF_ANCHOR = """  5.19-rc6, 2022): https://lore.kernel.org/all/20220624101132.14528-1-tiwai@suse.de/T/
"""
REFS = """- [U20] Linux v7.0, `sound/usb/card.c`: the option `quirk_flags` (lines 112 to 130, mode 0644), its reading at
  probe (`snd_usb_init_quirk_flags`, lines 714 to 736, the older numeric meaning at lines 720 to 725; called at line
  797); `sound/usb/quirks.c`: `snd_usb_quirk_flags_from_name` (lines 2536 to 2549), `snd_usb_apply_flag_dbg` (lines
  2551 to 2571), `snd_usb_init_quirk_flags_parse_string` (lines 2588 to 2675), the vendor entry for 152a (line 2445);
  `sound/usb/endpoint.c`, the debug messages at lines 1598 and 1644; `Documentation/sound/alsa-configuration.rst`,
  the option `quirk_flags` (line 2299 onwards: the string form, flag names, bit 4 `playback_first`).
  https://github.com/torvalds/linux/blob/v7.0/sound/usb/card.c ;
  https://github.com/torvalds/linux/blob/v7.0/Documentation/sound/alsa-configuration.rst
"""

ROW = ("| `e2x2_rate/notes_playback_first.py` | Adds plan Section 75.7 (the playback-first test on the Linux computer: "
       "the option `quirk_flags` of `snd-usb-audio` set for the E2x2, the device detected again, the flag checked in the "
       "kernel's debug messages, the slip test's command, the undoing, with the driver code behind each step; the end of "
       "the run of 1200 s), reference U20, and this row. Argument: the repository's root. | Historical |\n")


def eol(path):
    """The file's own line ending, kept on writing."""
    return "\r\n" if b"\r\n" in path.read_bytes() else "\n"


def main():
    p = plan.read_text(encoding="utf-8")
    a = archive.read_text(encoding="utf-8")
    p_eol, a_eol = eol(plan), eol(archive)
    if "### 75.7 " in p:
        sys.exit("Section 75.7 is already there")
    for what, old in (("Section 75.6's end", END), ("reference U19", REF_ANCHOR)):
        if p.count(old) != 1:
            sys.exit(f"{what}: anchor found {p.count(old)} times")
    if not p.endswith(END):
        sys.exit("Section 75.6 no longer ends the plan")
    row_anchor = "| `e2x2_rate/notes_usb_path.py` |"
    if a.count(row_anchor) != 1:
        sys.exit("archive anchor not found once")
    p = p.replace(REF_ANCHOR, REF_ANCHOR + REFS) + SECTION
    j = a.index("\n", a.index(row_anchor)) + 1
    plan.write_text(p, encoding="utf-8", newline=p_eol)
    archive.write_text(a[:j] + ROW + a[j:], encoding="utf-8", newline=a_eol)
    print("Section 75.7 added; reference U20 added; archive row added")


if __name__ == "__main__":
    main()
