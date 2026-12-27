### 159.29 The user's choice of Section 159.27: the three changes to the app's logs, as built

The user approved the three changes that Section 159.27 put forward, so that the lines of the next Stop are certain to
be read. The test phone is not available at present, so this subsection records them as built and as checked by the
build; the trial on the phone follows. All three lie in `ProgramService.java`, which both programs' services share.

**The log of the run before is kept.** At a Start, `startProgram` now renames each program's log to
`<program>.previous.log`, in place of the one before, and then starts the new log empty as before; if the rename
fails, the log is emptied all the same. The lines of the last run, a Stop's among them, thus outlive one Start, which
in the second trial of Section 159.27 came four seconds after the Stop and erased them. The activity's console needs no
change: its reader starts again from the beginning when a log is shorter than what it has read (`Tail.read` in
`MainActivity.java`).

**The line of a destroyed service object only when no stop was asked.** `stopProgram` now notes in the run's state,
which is kept per process, that a stop was asked, and `onDestroy` writes that Android has destroyed the service object
while the program runs only when no stop was asked in that process; the line now ends with "with no stop asked". The
gateway's service object, which Android destroys at every end of the gateway once the engine's service unbinds it
(Section 159.27), therefore no longer writes it, and a line that does appear tells of a destruction that no stop
explains, the case for which the run is kept per process.

**Each object named with its process.** `id()` now gives the object's identity hash and its process, as in "7bcc330 in
process 18137", since the hash tells objects apart within one process only.

**Built, not yet run on the phone.** On the Linux test computer, from HEAD with this file alone
(`send_own_paths_linux.py`), a tree that holds the engine's side of Section 159.28, `build_android.sh --checks`
compiled what had changed without a warning, and `build_apk.sh --debuggable` built an APK of 22,669,311 bytes. The
trial, once the phone is available: Start, Stop and Start again, after which `engine.previous.log` should hold the
Stop's lines, naming the object and the process that took it, and `gateway.previous.log` should end with the gateway's
stop and without the line of a destroyed object.
