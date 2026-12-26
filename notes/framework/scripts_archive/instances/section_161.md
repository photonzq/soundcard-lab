## 161. Two copies started close together share instance 1: the launcher picks its instance before its engine is named (design)

The package check on the Linux test computer, run on main 22949651 on 26 December 2026, failed its case 8, "A second
copy while the first runs" (Section 148.8), once, and passed it in a second run of the same package. In the failed run
both copies took instance 1: both engines printed `directory: /scm-1000-engine`, the second copy's gateway attached to
the first engine's mappings and the first copy's gateway to the second engine's, and Shut down on the second page
stopped the first copy's engine. The same run failed case 7, "Both ports of --port-tries 2 held", where the engine that
its launcher stopped printed no `stopped`. Neither failure comes from the changes since the last run that passed, at
1ff16dfe, none of which touches the launcher or the engine's directory: both are races in the order in which the
launcher, the engine and the gateway start, and the first can happen to a user who starts two copies within a second or
so of each other. This section reads their causes in the code (Section 161.1, Figure 473), sets out five ways out with
the flow of each (Section 161.2, Figures 474 to 478, Table 382) and puts the cases to the user (Section 161.3). Nothing
is built.

### 161.1 The launcher picks its instance before its engine is named, and an engine writes over a live entry

Four facts of the code make the race of case 8:

- **The launcher picks from the directories.** `pick_instance` (`launcher/launcher.cpp`, lines 201–209) takes the
  first instance whose directory names no live engine (`running_engine`, lines 180–191), or one whose live engine was
  started by hand (Section 148.7).
- **The launcher starts both programs at once and names the page when its gateway answers.** It starts the engine and
  then the gateway without waiting between them (lines 759 and 777 on Linux, 453 and 476 on Windows), and it names the
  page once its gateway holds a port of its range and answers there (lines 822–831 on Linux, 486–500 on Windows),
  whether or not its engine has named itself yet.
- **The engine names itself late.** It writes its entry into the directory (`engine/apps/engine_main.cpp`, line 1712)
  only after it has loaded the FFT wisdom, found its endpoints, opened its input and output and made its mappings,
  while its gateway binds a port and answers sooner.
- **The engine writes over any entry it finds.** `engine_dir_publish_at` (`engine/src/engine_dir.cpp`, lines 40–61)
  opens the directory if it exists and writes its own process number into it, with no test of whether the engine that
  the entry names still runs. Section 148.1 noted this for an engine started beside a running one; the launcher's pick
  keeps such starts apart (Section 148.4), but only once the first engine is named.

So a launcher that picks between the first engine's start and its entry takes instance 1 too (Figure 473). Its engine
then writes its entry over the first's, each gateway attaches to whichever engine the directory names when it looks, and
one page drives the other copy's engine. When the second engine stops it withdraws the entry, which names it
(`engine_dir_withdraw`, lines 63–74), and the first engine is left without one. The package check starts the second copy
at the first copy's Page line (`packaging/package_check_linux.py`, lines 283–285), which can come before or after the
first engine's entry: in the logs of the failed run the launcher's Page line stands before the engine's line
`directory: ...` in two of the earlier cases and after it in a third. The window is the engine's start; in the failed
run the first gateway found no directory at 00:36:26 and the first engine took its first command at 00:36:27, by the
log's timestamps to the second.

Case 7 has a cause of its own. The engine catches Ctrl+C, SIGINT and SIGTERM, from `plat_init` on (`engine_main.cpp`,
line 1106; `engine/src/platform_posix.cpp`, lines 78–91), after it has read its options and loaded the FFT wisdom,
whose file covers every length from 16 to 1 048 576 points. A stop that comes before ends the engine by the signal's
default action, so that it prints no `stopped` and runs none of its own end. Nothing is left behind then, since its
first mapping comes after `plat_init` (the removal of stale mappings at line 1111, then the control mapping). In case 7
the gateway ended 0.1 s after its start, both ports of its range being held, and the launcher stopped the engine at
once (`launcher.cpp`, line 804).

![Figure 473](figures/framework_instance_race_today.png)

*Figure 473. The race as it runs today: the second launcher reads instance 1's directory before the first engine has
named itself there, takes instance 1 too, and its engine writes its entry over the first's; each gateway attaches to
the engine named when it looks. Drawing: `scripts_archive/instances/fig_instance_race.py`.*

### 161.2 Five ways out, and what each covers

Two locks that the system lets go of when their holder ends carry cases A and B. On Linux `flock` locks an open file
description: a request with `LOCK_NB` fails with `EWOULDBLOCK` while another holds the lock, and the lock is let go
when every descriptor of that description is closed [LX9], which the end of the process does, whatever ends it, a
signal included [LX10]. Descriptors that `fork` or `dup` make share the lock, and it is kept across `execve` [LX9], so
the lock's descriptor is opened close-on-exec. On Windows a named mutex is shared by name between processes, and
`CreateMutex` with the name of an existing one opens it and reports `ERROR_ALREADY_EXISTS` [W23, W24].
`WaitForSingleObject` with a timeout of 0 returns at once, with `WAIT_TIMEOUT` while another thread owns the mutex, and
a mutex whose owning thread ended without letting go is abandoned: the next wait gets it and returns `WAIT_ABANDONED`
[W23, W25]. The system closes a process's handles when the process ends [W24].

**Case A: the engine claims its instance with a lock held while it runs (Figure 474).** As its first step, before the
FFT wisdom, the engine takes a lock of its instance: on Linux `flock` with `LOCK_EX | LOCK_NB` on a file beside the
directory, `/dev/shm/scm-<uid>-engine-lock` for instance 1 and `/dev/shm/scm-<uid>-engine-K-lock` from instance 2 on,
opened close-on-exec, names that the removal of stale mappings passes over (`shm_remove_stale`,
`engine/src/shm_posix.cpp`, removes only names `<prefix>-<kind>-<pid>-...` of a three-letter kind); on Windows a named
mutex, `Local\scm-engine-lock` and `Local\scm-engine-K-lock`, owned by the engine's main thread. It holds the lock until
it ends. An engine that finds the lock held prints that its instance is in use by another engine and ends with an exit
code of its own, 3 (the engine's codes today are 0, 1 for a start that failed and 2 for wrong options). The launcher
tests the lock of each instance, taking it and letting it go at once, before it reads the directory: a held lock is an
instance taken, by a running engine or by one still starting, and Section 148.7's rule for an engine started by hand
applies once that engine has named itself. Its own engine's exit code 3, which comes only when two launchers test the
same instance before either engine takes its lock, makes the launcher stop its gateway and start both programs again on
the next instance. Every way of starting an engine is covered: an engine started by hand, by `start.ps1` or by a check,
on an instance in use refuses instead of taking its directory over. A lock file left behind holds nothing and needs no
removal. The engine, the launcher, interfaces.md Section 3 (the lock beside the directory) and the checks change.

![Figure 474](figures/framework_instance_race_a_lock.png)

*Figure 474. Case A: each engine takes its instance's lock at its first step and holds it until it ends, a crash
included; the second launcher finds instance 1's lock held and takes instance 2, and an engine that finds its lock held
ends with code 3, after which its launcher takes the next instance. Drawing:
`scripts_archive/instances/fig_instance_race.py`.*

**Case B: launchers take turns, and each waits for its engine to be named (Figure 475).** A launcher takes a lock
shared by all of the user's launchers before `pick_instance` (a file flocked in the user's runtime folder on Linux, a
named mutex on Windows), starts its engine, and waits until its instance's directory names that engine, the engine
ends or a time limit passes; only then does it let go of the lock, start the gateway and name the page. A second
launcher waits for the lock and picks with the first engine named. Only launchers are covered: an engine started by
hand at the wrong moment can still take a directory over. The page is named once the engine is ready, later than today
by the engine's start, and a launcher whose engine hangs in its start holds the next launcher for the time limit. Only
the launcher and the checks change.

![Figure 475](figures/framework_instance_race_b_turns.png)

*Figure 475. Case B: launchers take turns from their pick until their engine is named, and start the gateway then; the
second launcher picks with the first engine named. An engine started by hand takes no turn. Drawing:
`scripts_archive/instances/fig_instance_race.py`.*

**Case C: the check waits (Figure 476).** `second_copy_case` starts the second copy only once instance 1's directory
names the first copy's engine. The check stops failing by chance, and the race stays for users. Only the package
checks change, on Linux and on Windows.

![Figure 476](figures/framework_instance_race_c_check.png)

*Figure 476. Case C: the package check starts the second copy once instance 1's directory names the first copy's
engine; the launcher and the engine stay as they are. Drawing: `scripts_archive/instances/fig_instance_race.py`.*

**Case D1: the engine catches Ctrl+C from its first step (Figure 477).** `plat_init` moves before the FFT wisdom, and
each step of the start tests the stop flag, so that a stop at any time ends the engine in order: it withdraws what it
has made and prints `stopped`. A user's Ctrl+C during a slow start, such as a device that takes long to open, ends the
same way. Only the engine changes.

![Figure 477](figures/framework_instance_race_d1_signal.png)

*Figure 477. Case D1: the engine catches Ctrl+C from its first step, and each step of its start tests the stop flag,
so that a stop during the start ends the engine in order. Drawing: `scripts_archive/instances/fig_instance_race.py`.*

**Case D2: the check counts a stop in the engine's start as such (Figure 478).** Case 7 expects `stopped` only from an
engine that printed `running`, and counts an engine that ended on the signal before it as stopped in its start. Only
the check changes, and an engine stopped early still ends by the signal's default action.

![Figure 478](figures/framework_instance_race_d2_check.png)

*Figure 478. Case D2: case 7 of the package check expects `stopped` only from an engine that printed `running`; the
engine is unchanged. Drawing: `scripts_archive/instances/fig_instance_race.py`.*

*Table 382. The ways out of the two races of Section 161.1: what each changes, what it covers, and what it leaves.*

| Case | Changes | Covers | Leaves or costs |
|---|---|---|---|
| A, the engine's lock | engine, launcher, interfaces.md Section 3, checks | every way of starting an engine; a refused engine's launcher takes the next instance | an engine started by hand while another starts is passed over, not used |
| B, the launchers' turn | launcher, checks | launchers started close together | an engine started by hand; the page named later, by the engine's start; a hung start holds the next launcher for the time limit |
| C, the check waits | package checks | the check's failures by chance | the race for users |
| D1, Ctrl+C from the first step | engine | a stop at any time, ended in order with `stopped` | nothing |
| D2, the check accepts a stop in the start | package checks | the check's failures by chance | an engine stopped early still ends by the signal's default |

### 161.3 The cases for the user

The two races are independent: one of A, B or C answers case 8's, and one of D1 or D2 answers case 7's. A and B can
also go together: A keeps every start from taking over a live engine's instance, and B makes the Page line mean that
the engine is ready and spares A's restart when two launchers start in the same instant. With A or B the package
check's case 8 needs no change, and with D1 its case 7 needs none.

Two values would then be the user's:

- **Case A's exit code** for an instance in use: 3, the first code the engine does not use, or another one.
- **Case B's time limit** for an engine to name itself, after which the launcher goes on as today: (a) 5 s, several
  times the start of about a second seen on the Linux test computer (Section 161.1), a slower start letting the next
  launcher pick before the engine is named; (b) 15 s; (c) 30 s, which waits out a slow device but holds a second
  launcher that long when a start hangs.

Recommendation: A with D1. A closes the race wherever an engine starts and leaves the launcher's start as it is; D1
makes every stop orderly; with both, the package check's cases 7 and 8 pass as they stand, whatever the timing.
