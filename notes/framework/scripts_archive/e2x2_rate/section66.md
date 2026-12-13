## 66. The E2x2's front panel reaches the host over a vendor HID channel

The E2x2 has its own mixer between the program's channels and its sockets: an output source, a monitor mix, loopback
sources and a direct-monitoring switch (MON) per input. A setting changed on the front panel or by the vendor's
application changes what the program measures without the program knowing. The same channel could also let the
program use the MON buttons, their lamps and the Monitor Mix knob as its own controls and indicators. This section
records how the front panel and the host talk, what is published about it, and the cases for using it; nothing of it
is built.

### 66.1 The descriptors show one vendor HID interface beside the audio interfaces

The device's descriptors, read from Linux's `sysfs` and decoded with `scripts_archive/e2x2_rate/parse_desc.py`, hold
the interfaces of Table 129. The Audio Control interface has no endpoint, so the audio class's own way for a device to
announce a changed control, an interrupt endpoint on that interface, is absent. A front-panel change can reach the
host only through the HID interface.

*Table 129. The interfaces of the E2x2 (USB ID 152a:8752, `bcdDevice` 01.13), from its descriptors.*

| Interface | Class | What it holds |
|---|---|---|
| 0 | Audio Control, USB Audio Class 2 | An internal programmable clock (ID 41) and its selector (ID 40); Feature Unit 10 on the playback path and Feature Unit 11 on the capture path, each with mute and volume per channel and for the master, read and written by the host; no endpoint |
| 1 | Audio Streaming, playback | Six channels in 4-byte subslots: 32-bit PCM, 24-bit PCM, or raw data; isochronous, asynchronous, one packet per 125 µs microframe |
| 2 | Audio Streaming, capture | Six channels, 24 bits in 4-byte subslots; the playback's implicit feedback |
| 3 | Device Firmware Upgrade | "Topping DFU": firmware download; never opened by the program |
| 4 | HID | A 27-byte report descriptor: one Generic Desktop collection with eight unnamed usages, a 16-byte input report and a 16-byte output report, no report ID; interrupt endpoints 0x82 (in) and 0x02 (out), 64-byte packets, every 4 ms (`bInterval` 6 at high speed, $2^{5}$ microframes [U4]) |

Linux's ALSA driver shows the two Feature Units as "E2x2 Playback" and "Mic Capture" switches and volumes from
$-127$ to 0 dB in steps of 1/16 dB; when read here all stood at 0 dB and on. They are digital gains in the device that
the program does not set; a lowered one changes a measured gain. Linux's generic HID driver binds interface 4 and makes
`/dev/hidraw0`, readable and writable by root only by default, and an input device "Topping E2x2" with one
`ABS_MISC` axis.

### 66.2 The frames are published, from captures of the vendor's application

Two independent projects describe the HID channel from captures and replays of Topping's own application's traffic:
toppingctl for the E2x2 [U1], checked against E2x2 hardware V1.14 with firmware V1.13, and a proposed Linux HID driver
for the Topping M62, whose author reports the same frame from the E2x2 OTG [U2]. Every report holds a 15-byte frame
and a pad byte:

```
22 33 20 01 01 | GG | PP | V3 V2 V1 V0 | C1 C0 | 66 77 | 00
header           group param  value, s32     CRC-16  trailer  pad
                              big-endian     big-endian
```

[U1] gives the CRC as CRC-16 with the reflected polynomial 0xA001 and initial value 0 over bytes 0 to 10, XORed with
0x785A; [U2] gives CRC-16/MODBUS (initial value 0xFFFF) over bytes 2 to 10. The two agree on all of 10 000 random
frames (`scripts_archive/e2x2_rate/hid_crc_check.py`). The host may send 00 00 as the CRC; the device's frames carry
the real one [U1]. Levels are linear gains in the value $V$,

$$
g = \frac{V}{2^{25}} , \tag{254}
$$

so 0x02000000 is a gain of 1 (0 dB) and 0x14000000 a gain of 10 (+20 dB).

The device sends a frame of zeros about 250 times a second while nothing changes, one per 4 ms report. It sends a
register's frame on its own only when that register changes and only for the registers behind buttons (MON, INST,
48 V, the phone output's level switch), and when the Monitor Mix knob turns; levels, crosspoints, sources and settings
written by the host are applied without an answer, and the device has no published way to read its whole state [U1].
[U2] adds that its M62 stays silent until the host subscribes and stops reporting if the host does not repeat the
subscription every 2 s; [U1] does not describe a subscription for the E2x2. Table 130 lists the registers this
section needs.

*Table 130. Registers of the E2x2's HID channel that matter here, as published in [U1]; none was sent or read on this
unit.*

| Group, parameter | Value | Direction | Meaning |
|---|---|---|---|
| 21 01, 22 01 | on, off | written; reported on change | MON of input 1, input 2: direct monitoring into the mix; its lamp follows it |
| 21 02, 22 02 | on, off | written; reported on change | 48 V phantom power: never sent by the program |
| 21 03, 22 03 | on, off | written; reported on change | INST (high impedance) |
| 21 04, 22 04 | gain, Eq. (254), 0 to +20 dB | written only | Input gain; 0 also mutes it and a negative value inverts it |
| 11 01 | 0 to 100, 50 in the middle | reported when the knob turns | Monitor Mix balance |
| 11 02 | on, off | written; reported on change | Phone output level, +17 dBu or 0 dBu |
| 31 01, 31 02 | gain, 0 dB at most | written only | Line output level, left and right |
| 31 05 | a source | written only | Line output source: mix A, B or C, input 1, input 2, inputs 1 and 2, or playback 1/2, 3/4 or 5/6 |
| 32 05, 33 05 | a source | written only | Loopback 1/2 and 3/4 sources |
| 10 06 | 1 | written; answered | Device information: firmware (10 04) and hardware (10 03) versions, settings, Monitor Mix |
| 1a 03 | 0 | written | Store the state in the device's flash memory: never sent by the program |
| 21 05, 22 05, 31 03 and 04, 41 to 43 | tenths of a dB | reported | Input, output and playback meters |

The headphone volume knob is analog and has no register; no report of the input gain is published [U1].

### 66.3 The MON lamp cannot light without switching MON

The published protocol has no separate lamp command: a lamp follows its MON register. A program that lights a MON lamp
as an indicator therefore also switches direct monitoring of that input. Whether that disturbs a measurement depends
on the device's mixer. With the line outputs fed from a mix that holds the inputs, MON closes a loop in the test setup
of Section 65: output 1 reaches input 1 at $-20$ dB and input 1 reaches output 1 through the mix, so the program
measures the closed loop instead of the cable. With the line outputs and the loopback channels fed from the playback
directly (register 31 05 set to playback 1/2), MON and the Monitor Mix knob stay out of every path the program
measures; what they then change in the headphone output was not checked.

Figure 163 shows the path. Table 131 lists the ways the program could use it; the user chooses among them.

![Figure 163](figures/framework_e2x2_hid.png)

*Figure 163. The E2x2's front panel and the program: button presses and knob turns arrive as frames on the HID
interface through the operating system's own HID driver; a reader in the gateway, proposed and not built, would turn
them into the pages' controls and write the MON register for a lamp. The device's mixer decides whether MON reaches the
measured paths. Drawing: `scripts_archive/e2x2_rate/fig_e2x2_hid.py`.*

*Table 131. Ways the program could use the E2x2's front panel; none is chosen.*

| Case | What it takes | Consequence |
|---|---|---|
| None | Nothing | The front panel and the vendor's application stay the device's; a setting changed there changes a measurement unseen |
| Read only | Frames read from the HID interface; the Feature Units read through the audio class | The pages can show MON, the output source and the gains and warn when one would alter a measurement; the source registers are never reported, so only changes the device announces are seen |
| MON button as a start and stop key | The reader, and the line outputs fed from the playback | A press also toggles direct monitoring in the device; the program can switch it back, with a short change in the headphone output |
| MON lamp as an indicator | Writes of the MON register | Two lamps; each switches direct monitoring with it; a press or the vendor's application changes it under the program |
| Monitor Mix knob as a level or step control | The reader | 101 positions; the knob also sets the monitor mix's balance |

Every case that reads or writes the HID channel needs access to it. On Linux that is a udev rule giving the logged-in
user the hidraw node, `SUBSYSTEM=="hidraw", ATTRS{idVendor}=="152a", ATTRS{idProduct}=="8752", TAG+="uaccess"` [U3],
which the user installs once with administrator rights. On Windows the HID interface is served by the operating
system's own HID class driver, not by the audio driver; whether a user-mode program may open it there was not checked.
The vendor's application and the program would both write the same registers [U1].

### 66.4 Confirming the channel on this unit needs no part of the vendor's software

Three steps, in this order, would confirm Table 130 on this unit. First, with the udev rule in place, read the HID
interface passively while pressing MON and turning the knobs; nothing is sent. Second, to see what the vendor's
application sends for one of its settings, record the USB traffic of that application on its own computer (on Windows
with USBPcap and Wireshark, filtered on interface 4's endpoints 0x02 and 0x82). Third, only then send frames, one
register at a time, never 21 02 or 22 02 (phantom power), never 1a 03 (the flash memory), and never anything to
interface 3 (firmware upgrade).
