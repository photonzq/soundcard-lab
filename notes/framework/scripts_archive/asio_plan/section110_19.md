### 110.19 The user's decisions for the pages: the ASIO driver as an entry of the device lists, every mode's buffer now, and time stamps of design C

On the way to steps 6 and 7 of Section 110.12 (the engine, the gateway and the pages), the user decided three things:

- **The ASIO driver is an entry of the device lists**, not a Driver list of its own as Section 110.5 drew it. In the
  Settings dialog, the input's and the output's device lists both offer each ASIO driver as the driver's name followed
  by "(ASIO)". Choosing it in either list opens the driver for both directions (D4), and while it is in use both mode
  lists show ASIO. Choosing a Windows endpoint in either list while the driver is in use closes the driver and opens
  that endpoint; the other direction goes back to the endpoint and mode it had before the driver was chosen, or to
  Windows' default endpoint if it had none.
- **Every mode's buffer comes now**, D6 in full. Each direction's row gains a Buffer list. With ASIO it lists the
  driver's sizes in frames, the same in both rows, since one driver serves both directions. Otherwise it lists
  milliseconds, and the size chosen reopens that direction with it: the device's buffer, equal to its period, in
  WASAPI's event-driven exclusive mode, and the stream's buffer in the timer-driven modes and in ALSA (Table 268).
- **The time stamps follow design C of Section 110.17.** The core smooths the callback's time with a delay-locked
  loop of about 0.5 Hz bandwidth, so that every client gets stamps that lie on a line instead of scattering by
  0.27 ms rms. Where the engine runs on ASIO, the FRA maps the output onto the input through the rings' offset, $D$
  plus the shift between the rings since the last restart, instead of through the stamps; the error of the driver's
  latencies (Section 110.17) remains in both.

The interface follows D7. Codes 60 and 64 gain the mode ASIO, 3, with the identifier `asio:` followed by the driver's
name, and both take the buffer in `args[1]`: milliseconds, or frames with ASIO, where 0 keeps the size asked so far
and a negative value asks for the default. The device list's version 2 marks the ASIO drivers and gives their buffer
sizes. The "ASIO Compatible" logo stands beside the device lists whenever they offer an ASIO driver, with the ® sign
and Steinberg's trademark sentence in its information text (D3).
