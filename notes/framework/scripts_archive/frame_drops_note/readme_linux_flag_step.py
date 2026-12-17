"""Adds step 7 of the engine README's Linux machine set-up, the Linux USB audio driver's `playback_first` flag for the
Topping E2x2 (e2x2_frame_drops.md, Sections 8.7, 8.11 to 8.16), names it in the set-up's introduction, and adds it to
BUILDING.md's list of the optional steps. The kernel facts were read in the driver's source at the tags v5.14, v5.15,
v6.8, v6.12, v6.14 to v6.19 and v7.0 (sound/usb/card.c, quirks.c, usbaudio.h, endpoint.c): the option `quirk_flags`
first exists in 5.15 as a number per card slot, read when the driver loads (mode 0444), which replaces the device's
flags from the built-in table; from 6.18 it is text of VID:PID:flags entries, writable while the system runs (mode
0644), which adds to them. Each anchor must occur exactly once, or nothing is written; each file keeps its line endings.

    python readme_linux_flag_step.py   (run from anywhere; the paths are relative to this script)"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
ENGINE = ROOT / "engine" / "README.md"
BUILDING = ROOT / "BUILDING.md"

INTRO_OLD = ("real-time priority, and room for the build folders. Some machines need a fourth, a microphone jack that their BIOS\n"
             "leaves undeclared. The commands below")
INTRO_NEW = ("real-time priority, and room for the build folders. Some machines need a fourth, a microphone jack that their BIOS\n"
             "leaves undeclared, and a machine used with the Topping E2x2 needs a driver flag for it (step 7). The commands below")

STEP_ANCHOR = "\n## Building and checking on Linux\n"
STEP7 = r"""
### 7. The Topping E2x2: its playback started first (with an E2x2)

Under Linux the Topping E2x2 now and then inserts two USB packets of silence into its playback, 250 µs at 192 kHz, and
every later output sample then reaches the converters that much later: the lock-in's phase steps, and the alignment
that the FRA and the generator's trigger share moves (e2x2_frame_drops.md, Sections 1 and 5). The interface's
firmware does this when Linux's USB audio driver starts the playback after the first captured packets, as it does by
default for an interface of the E2x2's kind. The driver's flag `playback_first` starts the playback with the capture
instead and keeps about 12 ms of playback queued ahead of the bus, where 2 to 4 ms are queued without it. With the flag
the E2x2 had no playback slip in 22 openings, 5.8 hours in all, while 8 of 8 openings of a control without it, on the
same evening, slipped (e2x2_frame_drops.md, Sections 8.11, 8.12, 8.14 and 8.16). The flag applies to the E2x2 alone,
for every program that uses it; the kernel sets the same flag by itself for some interfaces of BOSS, Pioneer DJ and
Behringer. Other interfaces need nothing, and under Windows the E2x2 runs through Topping's driver, which the flag
does not concern (e2x2_frame_drops.md, Section 10).

How the flag is given depends on the kernel, which `uname -r` names:

| Kernel | The option | Read | The device's own flags |
|---|---|---|---|
| 6.18 and newer | `quirk_flags=152a:8752:playback_first` | When the E2x2 is detected; it can also be written while the system runs | Kept: the option adds to them |
| 5.15 to 6.17 | `vid=0x152a pid=0x8752 quirk_flags=0x8010` | When the driver is loaded, at the start | Replaced, so the number carries the built-in `dsd_raw` (0x8000) besides `playback_first` (0x10) |
| Older than 5.15 | None | | |

From 6.18 the option is text, entries of the form `VID:PID:flags` (`sound/usb/quirks.c`,
`snd_usb_init_quirk_flags_parse_string`); before, it is a number for each of the driver's card slots
(`sound/usb/card.c`, `quirk_flags`), and `vid` and `pid` reserve the first slot for the E2x2, which other interfaces
then pass over. `playback_first` is bit 4 and `dsd_raw`, which the driver's table gives every device of the vendor
152a, bit 15 (`sound/usb/usbaudio.h`, `QUIRK_FLAG_PLAYBACK_FIRST` and `QUIRK_FLAG_DSD_RAW`; `quirks.c`, the entry
`VENDOR_FLG(0x152a, ...)`). The source is Linux's, https://github.com/torvalds/linux/tree/v7.0/sound/usb, and
`v6.17` in the address gives the older form.

**For good.** A file of driver options, read at every start. Kernel 6.18 and newer:

```bash
echo 'options snd-usb-audio quirk_flags=152a:8752:playback_first' | sudo tee /etc/modprobe.d/e2x2-playback-first.conf
```

Kernel 5.15 to 6.17:

```bash
echo 'options snd-usb-audio vid=0x152a pid=0x8752 quirk_flags=0x8010' | sudo tee /etc/modprobe.d/e2x2-playback-first.conf
```

```bash
sudo reboot
```

**To try it without a restart (6.18 and newer).** The option can be written while the system runs and applies when
the E2x2 is next detected, so the E2x2's USB cable is unplugged and plugged in again afterwards. `printf` writes the
text without the newline that `echo` adds, which the driver would take as part of the flag's name:

```bash
printf '152a:8752:playback_first' | sudo tee /sys/module/snd_usb_audio/parameters/quirk_flags; echo
```

On a machine reached over SSH, withdrawing the E2x2's USB authorization for two seconds detects it again without
touching the cable:

```bash
for d in /sys/bus/usb/devices/*; do if [ "$(cat "$d/idVendor" 2>/dev/null):$(cat "$d/idProduct" 2>/dev/null)" = 152a:8752 ]; then echo 0 | sudo tee "$d/authorized"; sleep 2; echo 1 | sudo tee "$d/authorized"; fi; done
```

A setting made this way is gone after the next restart. It is cleared by writing an entry that names no device, then
detecting the E2x2 again; writing a number such as 0 would select the older meaning and replace the device's own
flags instead:

```bash
printf ';' | sudo tee /sys/module/snd_usb_audio/parameters/quirk_flags; echo
```

**Checking it.** The driver reports how it starts the playback in its debug messages, at every kernel from 5.15
(`sound/usb/endpoint.c`, `snd_usb_endpoint_start`). Switch them on, start a measurement on the E2x2, read the log, and
switch them off:

```bash
echo 'module snd_usb_audio +p' | sudo tee /sys/kernel/debug/dynamic_debug/control
```

```bash
sudo dmesg | grep -E "URBs submitted for EP 0x1|implicit fb sync" | tail -4
```

```bash
echo 'module snd_usb_audio -p' | sudo tee /sys/kernel/debug/dynamic_debug/control
```

With the flag the playback's start reads "12 URBs submitted for EP 0x1", endpoint 0x1 being the E2x2's playback;
without it, "No URB submission due to implicit fb sync". From 6.18, a detection of the E2x2 while the messages are on
also prints "From module param apply quirk flag playback_first for device 152a:8752" (`quirks.c`,
`snd_usb_apply_flag_dbg`).

**Undoing it.** Delete the file and restart:

```bash
sudo rm /etc/modprobe.d/e2x2-playback-first.conf && sudo reboot
```
"""

BUILD_OLD = ("Steps 3 to 6 of the engine README's machine set-up are optional: build folders on a larger drive, a headset microphone\n"
             "the BIOS leaves undeclared, a math font for the formulas, and Wi-Fi power saving.")
BUILD_NEW = ("Steps 3 to 7 of the engine README's machine set-up are optional: build folders on a larger drive, a headset microphone\n"
             "the BIOS leaves undeclared, a math font for the formulas, Wi-Fi power saving, and, with a Topping E2x2, the USB audio\n"
             "driver's flag that starts its playback first, without which it inserts silence into its playback now and then.")


def edit(path, pairs):
    raw = path.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = text.count(old)
        if n != 1:
            sys.exit(f"{path.name}: {old[:60]!r} occurs {n} times: nothing written")
        text = text.replace(old, new)
    return path, text.replace("\n", nl).encode("utf-8")


def main():
    engine_text = ENGINE.read_text(encoding="utf-8")
    if "### 7. The Topping E2x2" in engine_text:
        sys.exit("step 7 exists already: nothing written")
    outs = [edit(ENGINE, [(INTRO_OLD, INTRO_NEW), (STEP_ANCHOR, STEP7 + STEP_ANCHOR)]),
            edit(BUILDING, [(BUILD_OLD, BUILD_NEW)])]
    for path, data in outs:
        path.write_bytes(data)
        print("wrote", path.name)


if __name__ == "__main__":
    main()
