### 110.20 As built: the ASIO driver among the devices, a buffer list in every mode, and time stamps of design C

Section 110.19 recorded what the user decided for the pages; this section records what was built from it, what the
checks found, and what remains open.

**What the Settings dialog offers.** The input's and the output's device lists list each ASIO driver installed on the
engine's computer after the system's endpoints, as "ASIO: " followed by the driver's name in the registry
(`HKEY_LOCAL_MACHINE\SOFTWARE\ASIO`). Section 110.19 had the name followed by "(ASIO)"; while this was built the user
wrote "ASIO:<name> is also good, not need to stick to (ASIO)", and the prefix was taken, since it is the name the engine
gives a stream on the driver and it stays visible where the narrow list cuts a long name off.

- Choosing a driver in either list sends the mode ASIO with the driver's identifier, at the direction's present rate
  when the driver accepts it, else at the rate the driver runs at, and with the buffer asked so far. Both mode lists
  then show ASIO, which they offer only while a driver serves the streams; the rate lists hold the rates the driver
  accepts; the buffer lists hold its sizes in frames, the size in use selected and the driver's preferred size marked
  (for the E2x2's driver the size it was last opened with, below).
- Choosing a Windows device in either list while the driver is in use sends that device with the mode the direction
  used last off the driver, or exclusive if it had none. Choosing a mode sends it without a device from the input's
  list and with the driver's identifier from the output's; the engine reads either as the endpoint used before the
  driver.
- Off a driver, the buffer list offers Default and 1, 2, 3, 5, 10, 20, 50, 100, 200 and 500 ms; a value asked otherwise,
  such as `--buffer-ms 7.5`, is added to it. The selection is the buffer asked, which the stream status now publishes,
  so that every page shows the same; the list's tooltip gives the size in use in frames and milliseconds.
- On a driver every change reopens both directions: the dialog asks first when a tone or a source plays or when the
  page keeps something of the input (the average, the spectrogram), and names both.
- The ASIO Compatible logo, the SDK's artwork unaltered and 80 px wide, stands beside the device lists while they hold a
  driver, with an information icon whose text explains the choices and ends with Steinberg's trademark sentence; its
  first "ASIO" carries the ® sign. Steinberg's Usage Guidelines [L11, Section 1 f] ask for the logo "in every
  dialog that enables/configures ASIO" where ASIO is only activated manually, which is the case here.
- The main page's Input and Output panels and the Generator page's Output panel name the mode ASIO.

**The engine.** Codes 60 and 64 take the mode ASIO, 3, with the text `asio:NAME`:

- `args[0]` is the rate (0: the rate the driver runs at now if it is the driver in use, else the driver's own), and
  `args[1]` the buffer in frames per half (0: the size asked so far, which `--asio-size` sets at the start; a negative
  value: the driver's preferred size). A size that would break the arithmetic is refused ("buffer out of range"), as
  `--asio-size` refuses it.
- The engine closes what runs: it cancels an FRA run, takes the pass-through's input back, frees the live processing
  and stops every tone and source. It keeps the WASAPI streams' endpoints and modes for the way back, opens the driver on
  the ASIO control thread, opens both slots on it and starts it. If the driver cannot be opened, what ran before is
  opened again: the WASAPI streams, or the driver in use at its rate and size. The reply is "input and output
  reopened", or "ASIO failed; see the console", the driver's own reason then in the engine's console; the gateway marks
  every tone and source as stopped after either, as it does after an output reopen.
- A WASAPI mode while a driver is in use closes the driver and opens the direction asked on the endpoint named, else on
  the one it used before the driver, else on the default endpoint. The other direction goes back to what it used before
  the driver, else to the default endpoint in the engine's own mode for it; if neither opens, the engine runs without it
  (Section 62). If the direction asked cannot be opened, the driver opens again as it was ("reopen failed; ASIO as
  before").
- An input that leaves a Windows endpoint whose enhancements the engine had switched off puts them back first, as a move
  to another endpoint does.
- A stream on a driver is named "ASIO: " and the driver's name in the registry, the name the device list gives; before,
  it carried the name the driver reports of itself, which for the E2x2's driver is the same, "TOPPING Pro USB Audio
  Device" (`research_records/asio_plan/asio_probe_e2x2.txt`, lines 4 and 5).
- The drivers are described once: at start-up each is loaded on the control thread, described and unloaded, and its
  description kept. A refresh of the device list loads only drivers not described yet, and none while a driver is open,
  since loading a second driver could disturb the one in use; a driver that cannot be described is listed by its name
  alone. After each move onto a driver or off it the engine writes the drivers' records again
  (`device_list_set_extra`), the driver in use from its open stream, at the rate it runs at, the others as kept, and
  loads none; the system's endpoints are not probed again.
- At 48 kHz the E2x2's driver reports sizes up to 8192 frames but refuses 4096 and 8192 (Section 110.16). The Buffer
  list offers what the driver reports, so choosing one of those then fails with "ASIO failed; see the console" and the
  driver opens again as it was.
- In the other modes `args[1]` is the buffer in milliseconds, for both codes and every mode. The engine keeps the buffer
  asked for each direction, as it keeps the rate, passes it to the stream as `--buffer-ms` does, and keeps the previous
  one when a reopen fails. What the value means follows Table 268: in WASAPI's event-driven exclusive mode the device's
  buffer, equal to its period, which Windows raises to the device's shortest; in the timer-driven modes and in WASAPI's
  event-driven shared mode the stream's buffer; on Linux, event-driven, the period of ALSA's buffer of three or four
  periods, and timer-driven the buffer.
- The stream status publishes the buffer asked in the word that was reserved after `buffer_frames`: `buffer_asked_us`,
  in microseconds, 0 for the mode's default and on a driver. The layout keeps version 6, since a reader that does not
  know the word read no field there.
- `--asio NAME` still opens the driver at the start; the pages can then leave it as above.

**The E2x2's preferred size is the size of its last buffers.** The live check below found the driver's preferred size
at 8192 frames at one engine's start and at 512 frames at the next, each the size the driver had last been opened
with: 8192 by a check earlier that day, 512 by the first run's last switch. Five probes in a row confirm it
(`research_records/asio_plan/asio_probe_preferred_size.txt`): in each the preferred size the driver reports is the
size of the buffers created last, in the step before (8192, 32, 2048, 8192 and 128), at 192 kHz throughout, and the
value outlives the driver's unloading. Setting the rate does not change it. The "(preferred)" mark of the Buffer list
therefore names the size the driver was last used with, and a negative `args[1]` asks for that size. Section 110.16
had given 2048 frames at 192 kHz as the preferred size, and before that 8192; it now says this, and so does the
frame-drops note's Section 12.4.

**Design C.** Two parts, as Section 110.17 defined them.

*(B) The smoothed time.* At each buffer switch the core takes the switch's performance-counter time $t_m$ and feeds it
to Adriaensen's second-order delay-locked loop [L12], whose state is $t_1$, the time it predicts for this switch, and
$e_2$, its estimate of a half's duration. With the loop's bandwidth $B$ (Hz) and halves of $N$ frames at the rate
$f_s$, the loop runs $F = f_s/N$ times a second, once per half of duration $T = 1/F = N/f_s$, and its constants are
[L12, Section 3, Eqs. (9) to (12)]

$$
\omega = \frac{2\pi B}{F} = 2\pi B T, \qquad b = \sqrt{2}\,\omega, \qquad c = \omega^2 .
$$

At each switch [L12, Section 4]

$$
e = t_m - t_1, \qquad t_0 = t_1, \qquad t_1 \leftarrow t_1 + b\,e + e_2, \qquad e_2 \leftarrow e_2 + c\,e ,
$$

and $t_0$, the smoothed time of this switch, is what the input's block and the output's record carry. At the first
switch, and again after a position back or a restart, the loop starts as the paper's does: $t_0 = t_m$, $e_2 = T$ and
$t_1 = t_0 + e_2$. When the position jumps, $t_1$ first moves on by the skipped frames times $e_2/N$. The times are kept
in units of 100 ns from the loop's start, in double precision (`asio_core.cpp`, `asio_core_smoothed_time`). With
$B = 0.5$ Hz, $N = 256$ and $f_s = 192$ kHz: $F = 192\,000/256 = 750$ s⁻¹, $T = 1.333$ ms,
$\omega = 2\pi \times 0.5/750 = 4.19 \times 10^{-3}$, $b = \sqrt{2} \times 4.19 \times 10^{-3} = 5.92 \times 10^{-3}$ and
$c = (4.19 \times 10^{-3})^2 = 1.75 \times 10^{-5}$.

How much the loop smooths follows from its noise bandwidth. Per update it adds $b\,e$ to its prediction and $c\,e$ to
its estimate of the period, so in continuous time it is the second-order loop with proportional gain $bF$ and integral
gain $cF^2$, whose characteristic polynomial is $s^2 + bF s + cF^2$. Its natural frequency is
$\omega_n = \sqrt{c}\,F = \omega F = 2\pi B = 3.14$ rad/s, and its damping $\zeta = bF/(2\omega_n) = b/(2\omega) = 1/\sqrt{2}$
(the paper calls this setting critically damped). The one-sided noise bandwidth of such a loop, the integral of
$|H(j2\pi f)|^2$ over $f > 0$ for its closed-loop response $H(s) = (bFs + cF^2)/(s^2 + bFs + cF^2)$, is (a numerical
integration gives the same 1.666 Hz)

$$
B_L = \frac{\omega_n}{2}\left(\zeta + \frac{1}{4\zeta}\right) = \frac{3.14}{2}\,(0.707 + 0.354) = 1.67\ \text{Hz}.
$$

Times that scatter about their line by $\sigma$ rms, independently from switch to switch, have a one-sided density of
$2\sigma^2 T$ (s² per Hz); the loop passes the band $B_L$ of it, so the smoothed times scatter by

$$
\sigma_\text{out} = \sigma\sqrt{2 B_L T} = \sigma\sqrt{2 \times 1.67 \times 1.333 \times 10^{-3}} = 0.0667\,\sigma .
$$

The core's check feeds 30 s of switches at $N = 256$ and 192 kHz from a clock 40 ppm slow, scattered uniformly by
$\pm 0.6$ ms ($\sigma = 0.6/\sqrt{3} = 0.346$ ms), with a jump of three halves at 15 s and a switch 5 ms late at 20 s.
The expected scatter is $0.0667 \times 346 = 23.1$ µs; the smoothed times lay 21.6 µs rms and at most 70.4 µs off the
true line, against 348.9 µs rms for the switches' own times.

*(A) The FRA on the tied rings.* After every switch that wrote the input, the core publishes the rings' shift
$s = n_\text{in} - n_\text{out}$, the input ring's count at the half's first frame minus the output's index of the same
half; a restart makes it unknown until the next such switch. When an FRA run starts on a driver, the engine maps the
output frame $n$ onto the input frame $n + s + L_\text{in} + L_\text{out}$, the driver's latencies in frames, instead of
mapping through the time stamps (`fra_run.cpp`, both places that took `capture_origin`). The error of the driver's
latencies (Section 110.17: the analog loop's true delay was $D - 52.7$ frames at 256 frames) stays in the mapping, as
it stays in the stamps; the FRA's search for its pilot takes it up as it takes up any delay.

**The gateway.** The input message takes the action `asio`, the output message the mode `asio`, both with the
driver's identifier as the device; both take `buffer` (ms, frames on a driver, -1 the default), which goes into
`args[1]`, and without `rate` and `buffer` the command carries no arguments, as before. The state's device list gives
each record's `backend` (`system` or `asio`), the driver's `sizes` and its `preferred_size`; a driver's sizes are every
power of two from the smallest to the largest for a granularity of -1, the one size for 0, and for steps the smallest,
the largest, the preferred and the powers of two between that the steps reach. Each stream gives `buffer_asked_ms` and
`asio`.

Presets save, for a stream on a driver, the driver's name, the mode `asio`, the rate and the buffer in frames; for a
stream on an endpoint, also the buffer asked in milliseconds (0 for the mode's default). Loading looks for the mode
`asio` among the drivers only and for the other modes among the endpoints only; a rate or a size the driver does not
offer is skipped with the reason; once the input is on the driver the output is found open on it; a preset's buffer of
0 asks for the default (-1), and a preset without a buffer keeps the one in use.

**The device list's version 2.** Records of 448 bytes: the 416 bytes of version 1, then `backend` at 416,
`asio_min_size` at 420, `asio_max_size` at 424, `asio_preferred_size` at 428 and `asio_granularity` at 432 (32-bit
each, as `ASIOGetBufferSize` gives them), and three reserved words. The drivers' records follow the system's endpoints.

**Building and the package.** `build.ps1 -Asio on` builds the engine with ASIO (`-Asio off`, the default, leaves it
out), and `build-info.txt` says which. The Windows package's preset now builds with `ENGINE_WITH_ASIO`, as D1 decided,
and `licenses/` gains the SDK's `LICENSE.txt` (as `ASIO-SDK-LICENSE.txt`), the host files' own licence, which a binary
distribution must reproduce (`ASIO-SDK-host-LICENSE.txt`, taken verbatim from the five host files, which carry the same
text), and the text of the GPLv3 (`GPL-3.0.txt`: the FSF's text with its `http://` links, 35 147 bytes, SHA-256
`8ceb4b9ee5adedde47b31e975c1d90c73ad27b6b165a1dcd80c7c545eb65b903`, a byte-identical copy that two installed Python
packages carry). `licenses/README.txt` says that the Windows package is distributed under the GPLv3, and the package's
README has a paragraph on the ASIO drivers ending with the trademark sentence. The logo goes only into a package whose
engine has ASIO, since the guidelines bind it to ASIO-compatible products; `package_check_windows.py` checks the new
files.

**Checks.** On Windows, `build.ps1 -Asio on -RunChecks -Fresh` compiled everything with no warning and passed the 11
engine diagnostics, the 39 gateway check programs and the 29 page checks. With main merged in, which brought a 40th
gateway check program, the branch's last commit passed the same run without `-Fresh` (no warning in what it compiled:
11, 40 and 29). On Linux, `git archive` exports of the merged branch and of its last commit built with
`build.sh --run-checks` and a scratch home folder: no warning, 11 engine diagnostics, 40 gateway check programs and 29
page checks passed each time (286 s).
Among them:

- `asio_core_checks`: the earlier cases and design C's (the numbers above): smoothed scatter 21.6 µs rms against a
  tolerance of 30 µs, at most 70.4 µs against 100 µs, the switches' own scatter 348.9 µs against $346.4 \pm 20$ µs, the
  rings' shift known and 0.
- `layout_check.py`: 279 comparisons, no difference, among them the 448-byte record with its new fields, the device
  list's version 2 and `buffer_asked_us` at offset 44.
- `preset_check`: 123 checks, 14 of them new: a preset saved from streams on the driver and from endpoints with a
  buffer asked; through a device list that holds a driver, a preset on the driver loaded as one code 60 with the mode 3,
  96 kHz and 512 frames, the output found open on it; a size the driver does not offer and a driver that is not there,
  each skipped with its reason; a buffer of 0 asked as -1.
- `page_logic_check.js`: 19 new checks of the Settings dialog: the driver in both lists as "ASIO: " and its name, the
  logo shown and hidden, ASIO hidden in the mode lists off a driver, the buffer lists in milliseconds and in frames
  with the preferred size marked, a buffer asked outside the list added, the requests for a driver, a buffer, a rate
  and a Windows device or a mode off the driver, the question naming the output's tone, and the Output panel naming
  the mode ASIO. The Mode list's words check now expects the hidden ASIO choice.

`asio_switch_live_check.py` (new) drives the gateway as the dialog does, with the engine on the E2x2's endpoints at
192 kHz in exclusive mode and nothing played; its 23 checks passed. Both streams moved onto the driver at 256 frames,
were named "ASIO: TOPPING Pro USB Audio Device", the device list marked the driver in use in both directions with its
records rewritten at 192 kHz, the live processing followed, and 3 s after the switch the input's measured rate over its
session read 191 968 Hz (191 986 Hz in an earlier run). A second
size from the output's list (512 frames), a Windows endpoint from the input's list (both directions back on the
endpoints they used before), a buffer of 20 ms asked off the driver and the default asked again, the driver from the
output's list and a mode from it, and a driver that does not exist (refused, the streams as they were) all behaved as
described. Off the driver, the E2x2's endpoint granted 60 ms (11 520 frames) for the 20 ms asked in exclusive
timer-driven mode, which the list's tooltip shows. The check's first attempt failed at the page's connection: on this
computer port 8769 belongs to Windows' HTTP service (the System process), so the check uses 8779.

Not run live: an FRA run through the tied rings, a move off a driver when the endpoint used before it is gone, and a
driver's reset while in use.

**Open.**

1. **The logo beside the other places that name ASIO.** Steinberg's Usage Guidelines [L11, Section 2] ask that "in all
   cases" the logo "appear in relevant context, adjacent to or associated with the use of the term". The Settings
   dialog has it (Section 1 f). The main page's Input and Output panels and the Generator page's Output panel name a
   stream on a driver "ASIO: " and the driver's name, with the mode ASIO, without the logo. (a) As built: the logo in
   the dialog alone; the panels keep their narrow width. (b) A small logo beside a panel's summary while its stream
   runs on a driver: the term is then always next to the logo; it takes room in the narrow panels, and the logo's own
   trademark line cannot be read at that size, so its title would carry the sentence. (c) The panels avoid the term,
   naming the driver and a mode without the word: no logo needed there, but the panels then say less plainly what runs.
   For the user to decide.
2. **The FRA through the tied rings**, live: a short stepped run on the E2x2's digital loop (output 3 to input 3) on the
   driver would show whether the pilot is found at the tied offset and what delay remains (the noise run found the
   digital loop at $D - 75$ frames at 256 frames, Section 110.17).
3. **The slip test with buffers of 8192 frames**, which the user put off.
