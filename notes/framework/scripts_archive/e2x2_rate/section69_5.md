### 69.5 The device inserts the silence: the host's playback ran on unbroken

A recording of the USB traffic of bus 3, the USB-C port's controller where the E2x2 was the only device, told the two
apart. The kernel's USB monitor was loaded (`sudo modprobe usbmon`), the user was given read access to its node
(`sudo setfacl -m u:a:r /dev/usbmon3`), and `scripts_archive/e2x2_rate/usbmon_openings.sh` ran `tcpdump -i usbmon3`
around each of four further openings with the probe of Section 69.1, 35 s each, keeping the recording of an opening
only when the digital loop slipped. Two did (Table 136). `scripts_archive/e2x2_rate/pcap_slip2.py` joins the playback
packets the host submitted (endpoint 0x01) and the capture packets the device returned (endpoint 0x81) into two signals
and demodulates every cycle of the tone, as the probe does.

*Table 136. Four openings of the E2x2's streams at 192 kHz recorded on the USB wire; times from the first packet of
the streams.*

| Opening | The returned digital loop (capture, channel 3) | The host's playback (channels 1 and 3) | Packets the recording dropped |
|---|---|---|---|
| 1 | No slip | Not kept | 0 |
| 2 | 48 zero frames and a step of $-48.00$ frames at 26.35 s | Unbroken: no step, no run of zeros | 0 |
| 3 | No slip | Not kept | 0 |
| 4 | 48 zero frames and a step of $-48.00$ frames at 26.59 s | Unbroken: no step, no run of zeros | 0 |

In both slips the host's playback ran through the whole recording without a phase step and without a run of zeros,
while the capture the device returned held the 48 zero frames on its digital loop and the same lasting step of
$-48.00$ frames on its analog input (Figure 170). Every packet carried 576 bytes (24 frames) or now and then 552 bytes
(23 frames), and the only capture packets with an error status (`EXDEV`, empty) came in the last 0.1 s, when the engine
stopped the streams. The silence therefore enters inside the E2x2, between its USB playback input and the point where
its digital loop and its converter part: the program and the Linux driver send an unbroken signal, and nothing on the
host can see the slip except in the returned signal.

Of the five slips whose time is known, four came between 23.3 and 26.8 s after the streams started (23.33 s in Section
69.3, 26.35 and 26.59 s here, 26.8 s in Section 24.6) and one at 3.59 s; the 2.15 h record of Section 67, which began
237.6 s after its stream started, had none. The program can live with this in several ways, none of them built and the
choice the user's: wait about 30 s after opening the streams before measuring anything that relies on the alignment, or
measure the offset of Section 24.5 again after that time; keep the streams open rather than reopening them; on an
interface with a digital loop, play a timing pilot on a loop channel, which shows every slip exactly and lets the
program correct its alignment; and report the behaviour, with these recordings, to the interface's maker. Runs of
exact zeros on the inputs do not reveal the slip in a measurement through the converters: in both slips of Table 135
the digital loop returned the inserted frames as exact zeros, but the analog input 1 had no run of even 8 exact zeros,
only a dip of two or three cycles and the same lasting step (`research_records/e2x2_link/run_fixed` and `slip192_2`),
because the silence passes the device's converters and comes back with their noise.

![Figure 170](figures/framework_e2x2_wire.png)

*Figure 170. A slip on the USB wire, opening 2 of Table 136. Top, channel 3 of the playback packets the host submitted
to the E2x2, from the first frame submitted at the packet time of the returned zeros; bottom, channel 3 of the capture
packets the device returned, its digital loop of output 3, from the first of the 48 zero frames (shaded). Script:
`scripts_archive/e2x2_rate/fig_wire.py`; data: `research_records/e2x2_link/usbmon/usb_2.pcap.window.npz`.*
