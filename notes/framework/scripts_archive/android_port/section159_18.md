### 159.18 Step 3 written: the hub in shm_android.cpp, built, and not yet run on the phone

The user asked for step 3 to be coded on the design of Section 159.17; the test on the phone is to be run together.
The hub and its clients are in `engine/src/shm_android.cpp`, behind the same interface of `shm.h`, and they build for
Android without a warning, the check programs included. On Linux the same tree passes all its checks, the 11 engine
diagnostics, the 43 gateway check programs and the 32 page checks, and the files it recompiled gave no warning. This
subsection records how the code carries out the design and what changed in the checks.

**The lists.** Every process keeps the regions it created in a list of its own, each with its name, descriptor and
size. In the engine, which serves, that list is the hub's and holds the regions the clients registered as well.
`shm_open_existing` looks in the process's own list first, so that a process opens its own regions by name as on Linux:
the engine opens a region the gateway registered without the socket, and a check that stands in for the engine opens
its own. Only a name the process does not list goes to the hub. `shm_create` refuses a name the process lists already,
as `shm_open` with `O_EXCL` refuses one on Linux; in a process that does not serve, it then registers the new region
with the hub and waits for the reply, and without a hub the region stays in the process's own list. `shm_close` takes a
region its process created off that list and, if the hub lists it too, withdraws it there.

**The socket and the messages.** The engine opens the socket `soundcardlab-engine` with `shm_serve_start` right after
`plat_init`, before its first region, and closes it with `shm_serve_stop` on every way out of its `main`, through a
small object whose destructor makes the call; both are Android's alone. A thread of the hub, with SIGINT and SIGTERM
blocked so that they reach the engine's other threads, waits on the listening socket, the clients' connections and a
pipe that the stop writes to. A request is 112 bytes: the operation, a size and a name of up to 95 characters. A reply
is 176 bytes: a result, the size and, on a refusal, a sentence. The descriptor travels with a registration and with
the reply to an opening. The hub hands out a copy of a listed descriptor, so that a withdrawal meanwhile cannot close
the one in flight. A client keeps one connection, opened at its first request; a request gives up after 3 s, and one
that found no engine leaves the next to connect again. A received region's size is read from its descriptor
(`ASharedMemory_getSize`), as Linux gives an object's.

**The checks.**

- The platform checks run their checks of shared memory and of the engine's directory on Android as on Linux, since a
  process now opens its own regions by name. Only the parts that are Linux's own stay out: a directory's name that
  outlives its holders, and the stale objects of `/dev/shm`. A new case runs on Android alone: the check serves, as the
  engine does, and runs copies of itself as clients. One copy opens a region of the check's through the hub, checks its
  bytes and writes one the check then reads; one registers a region of its own and ends without closing it, and the
  check opens it from the hub's list; one registers a region and closes it, after which the hub no longer lists it.
- `engine_link_check` and `recorder_check` build for Android again, without the removal of Linux's names. The two
  checks that run the recorder program against a stand-in engine, `recorder_check` and `rec_trigger_check`, serve the
  hub on Android, so that the recorder, a process of its own, reaches the stand-in's regions; the recorder program must
  then lie beside them on the phone.

**What the joint test is to show.** The platform checks and the three gateway checks run over adb; then the engine and
the gateway on the phone, the pages opened from the computer's browser at the phone's address, and a recording, so that
the recorder attaches as well.
