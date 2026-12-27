The user chose L2: Android runs one engine anyway, so the lock is not needed there. Android keeps one instance of each
of the app's services, and the engine's service refuses a second start of the program in its process
(`ProgramService`), so the app never runs two engines; an engine started by hand from adb's shell while the app's
engine runs stops at the hub, whose name it cannot take (Section 159.17). On Android the three lock functions therefore
report the lock taken, not held and taken by no process, and the diagnostics leave `check_instance_lock` out, its
definition included, since it removes its file with `shm_unlink`. This goes in as a commit on top of the merge commit.
