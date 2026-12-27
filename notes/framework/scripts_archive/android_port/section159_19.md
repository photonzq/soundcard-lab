### 159.19 Step 3 on the test phone: the four checks pass, and the gateway and a recorder reach the engine through the hub

The user asked for step 3 to be tried together on the test phone, each command shown before it ran. This subsection
records what ran and what it showed; the fault that the generator's output met, and its fix, are the subject of Section
159.20.

**The files and the shell's environment.** The four checks that touch the hub went to the folder of the port's runs on
the phone, `/data/local/tmp/scm`, with the recorder program beside them: `platform_checks`, `engine_link_check`,
`recorder_check`, `rec_trigger_check` and `recorder`, 139.6 MB together, as built, with their debug information, so that
a crash would name its functions. The two checks that run the recorder find it beside their own program, through
`/proc/self/exe`, as the gateway does. adb's shell gives `HOME=/`, which its user cannot write, and
`TMPDIR=/data/local/tmp`. The gateway's checks and the programs ran with `HOME=/data/local/tmp/scm/home`, as the app's
service will give them a home of its own (Section 159.9), so that the gateway's default folder for recordings,
`~/soundcard-recordings`, can be written. None of the four checks reads the checks' reference data.

**The checks.**

- `platform_checks`: all passed, exit status 0. The hub across two processes passed its nine checks: a copy of the
  check opened the check's region through the socket, found its bytes and wrote one that the check then read; a region
  that a copy registered was still in the hub's list after the copy had ended, with its bytes, as the user chose (no
  clean-up after a client that ends); a region registered and then closed was no longer listed. The names carry the
  shell user's prefix, `/scm-2000`.
- `engine_link_check`: 0 of 16 failed. The gateway's link attached to a stand-in engine of its own process, followed its
  heartbeat, saw an engine's process killed, and refused a directory left by a stopped engine and one naming a process
  number that no process has, above the largest the Linux kernel gives by default, 4,194,304.
- `recorder_check`: 0 failed. The recorder, a process of its own, opened the stand-in engine's two streams through the
  hub and recorded them with the pre-roll and the size limit asked, and the gateway exported them; a recorder without a
  time limit registered and stopped when it was named. The downloads (WAV, RF64, raw, ZIP64), the Files page's list and
  deletion, the export's error line and the folder's rules passed, and the HDF5 endpoint answered as the build's
  capability says.
- `rec_trigger_check`: 91 checks, 0 failed. Every event file that the recorder wrote, input and output, holds exactly
  the frames the stand-in published, no sample other than its base plus its index, and the output lies 37 frames
  earlier by the time stamps, as the stand-in's records ask.

**The engine and the gateway.** The engine of step 3 and the gateway ran from adb's shell, the gateway with `--host` at
the phone's Wi-Fi address (the choice that the app's interface will make, Section 159.17) and its pages in `web/` beside
it. The gateway found the engine and attached its input controls, the filtered input stream and its results, all
opened through the hub, and the pages, opened in the computer's browser, showed the scope and the spectrum of the
phone's microphone. The generator's tone did not play on the output's default settings (Section 159.20). With the fix
of Section 159.20 the output ran on its default settings, and a recording started from the Record panel attached to the
engine as its second client, a third process reaching the engine through the hub. The programs stopped on SIGINT, the
gateway first.

**From adb's shell, for later runs.**

- `adb shell` reads its standard input and passes it to the phone: in a script that a shell reads from its standard
  input, the lines after an `adb shell` line are taken by adb and never run. `adb shell -n` reads none.
- `exec ./program` makes the program the process that adb runs, so that a signal reaches it and its own exit status
  comes back; `NAME=value ./program` sets the variable for that program alone.
