### 10.7 ASIO runs above the same USB layer: it cannot change what reaches the bus, but it removes Windows' audio engine and gives every channel at once

The user asked whether ASIO could work better under Windows, or whether it sits in another layer than the drops. It
sits above the layer where the slips of the Linux records arise, and below the one where the two steps of $-2$ frames
may have arisen.

Thesycon's driver keeps two layers of buffers: the USB streaming buffers, which exchange the isochronous packets with
the device, are driven by the USB clock and are sized in whole frames of 1 ms, and the ASIO buffers, which carry the
samples between the driver and an application; the driver computes the USB buffers from the ASIO buffer setting of
its control panel and the sample rate [FD1, Section 3.1, page 24]. The WDM interface, on which MME, DirectSound and
WASAPI run, sits on the same USB layer [U16]. A program that uses ASIO therefore reaches the bus through the same
queue as one that uses WASAPI, of the same depth for the same setting of the control panel, and the setting that
sets it is the ASIO buffer itself; a smaller ASIO buffer, chosen for latency, makes that queue shallower. What
Section 11 found to matter under Linux, how far ahead of the bus the playback is queued and how the device's FIFO
refills, ASIO cannot change beyond what that setting already does, and it leaves the device's margin of Section
10.1 as it is.

What ASIO does change lies above that layer:

- It bypasses Windows' audio engine, as WASAPI's exclusive mode also does (Section 5.5). The two steps of $-2$ frames
  under Windows came in shared mode, where that engine mixes the streams and matches them to the device (Section
  10.4); exclusive-mode openings of the slip test, which the engine can run now (Section 10.5), test the same thing.
- It hands a program the input and the output of one period in one callback (`framework_plan.md`, Section 24.2), so
  input and output stay aligned at the interface by construction. After a drop-out, Thesycon's driver moves the ASIO position forward so that it always
  reflects the device's stream and skips the callbacks that were missed, instead of issuing them in a loop to catch up
  [FD12, V4.86.0]: a missed deadline then loses whole periods on both sides and keeps the loop's alignment, where a
  silence inserted in the device, such as the E2x2's refill, still shows as a lasting step.
- It brings a deadline of its own: a program whose processing in the callback runs into the next period causes a
  drop-out in the playback unless the driver's safe mode is on [FD1, Section 3.1.2, page 25].
- It presents a device's channels as one set, as many as the device implements, where the WDM interface presents
  them as the driver's configuration exposes them, for example an 8-channel unit as 7.1 or as four stereo devices
  [FD1, Section 1.2, page 9]. Under WDM the E2x2 is three stereo devices each way (Section 5.5), so the slip test
  under Windows could not record the digital loop together with the analog one; through ASIO it could, and a step's
  run of exact zeros would show under Windows as under Linux. The driver can also define virtual loopback channels,
  routed inside the driver [FD1, Section 1.3, page 11], so the WDM devices named 'Loopback' may carry the driver's
  loopback rather than the device's channels 3 to 6; ASIO's channel names would tell.

ASIO is thus not the layer of the mechanism that Section 11 weighs; it is the better instrument for looking at it
under Windows, and for a program that needs input and output aligned, a cleaner interface. The engine does not use
ASIO yet: its build option only checks that Steinberg's SDK is in place (`engine/README.md`, "Drivers: WASAPI first,
ASIO later"), so the openings through ASIO wait for that work, while the openings in WASAPI's exclusive mode can run
now.
