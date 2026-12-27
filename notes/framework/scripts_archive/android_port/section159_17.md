### 159.17 Step 3's design: the engine as the hub that hands out the shared memory's descriptors

Step 3 lets the gateway and the recorder reach the engine's shared memory on the phone. Android's regions have no names
another process could open (Section 159.11), so a region must be handed over as its descriptor. This subsection
records who shares which regions, the user's choices, and how the hub works; it adds no numbered item.

**Who shares what.** Every region that passes between processes has the engine on one side, and the engine has two
partners. The gateway opens the engine's directory, control and command regions, its streams, results, device list and
input controls (`engine_link.cpp`), and it creates two kinds of region that only the engine opens: the generator's
tables, `scm-arb-<pid>-<n>` (`generator.cpp`), and the playback rings, `scm-play-<pid>-<n>` (`stream_play.cpp`). The
recorder, a process of its own that the gateway starts, connects to the engine itself and opens its streams
(`engine_connect` and `stream_open` in `recorder_main.cpp`); it creates no region that another process opens. The gateway
and the recorder share nothing with each other.

**The user's choices.**

- **The engine as the hub.** The engine keeps the list of every shared region and hands each out on request: its own,
  and those the gateway gives it. The other way, each creating process serving its own regions, would give the gateway
  a second server and the engine a connection back to it, for regions no third process ever opens.
- **A fixed name.** The engine's socket has a name of its own in Linux's abstract namespace, `soundcardlab-engine`, the
  same from adb's shell and in the app, rather than one derived from the user id, the instance or the app's package
  name: one copy of the program runs on a phone.
- **No handling of a second engine.** In the app the engine runs in its one service (Section 159.10), so the app
  cannot start a second one. Only a developer starting an engine from adb's shell beside the app's could; that
  engine's socket cannot take the name, and it stops with the system's error, along the ordinary failure path.
- **The network interface chosen in the app.** The app's minimal interface lets the user choose the network interface
  the gateway binds to, and passes it on with `--host` (step 4). Runs from adb's shell give it on the command line.
- **No check of the peer.** The engine serves whatever process connects. An abstract socket has no permissions of its
  own [AD45], so what keeps other apps away from the engine's regions is then Android's separation of apps; that was
  not examined here.
- **No recovery from a process that dies.** The engine and the gateway are not meant to stop while the other runs, so
  nothing is built to clean up after a client that crashed: only the gateway registers regions, and Stop ends every
  process.

**How the hub works.**

- The socket is of the type SOCK_SEQPACKET, which keeps each request and each reply whole and in order, and carries a
  descriptor with its message (SCM_RIGHTS), which the receiving process gets as a duplicate of the open file [AD45]. Its
  abstract name exists only while the engine holds the socket open, so an engine that crashed leaves no name behind
  [AD45]. The engine opens it when it starts and closes it when it stops, and serves it on a thread of its own, which
  takes no lock the audio threads take; the list has a lock of its own.
- Three requests: OPEN a name, answered with the region's descriptor and size, or with a sentence saying why not;
  REGISTER a name with a descriptor, recorded under the connection that sent it; WITHDRAW a name.
- The engine's own regions enter the list when `shm_create` or `shm_create_or_open` makes them, and leave it when
  `shm_close` closes them; a view another process already holds stays valid, as on Linux.
- The gateway's regions: `shm_create` in the gateway registers the new region with the engine and waits for the reply
  before it returns, so that a command naming the region never reaches the engine before the region itself does;
  `shm_close` withdraws it. In the engine, `shm_open_existing` finds such a region in its own list, without the socket.
  The withdrawal matters in normal running: each generator table loaded is a region the gateway creates, hands over
  with the load command and closes once the engine has copied it (`generator.cpp`), and each playback a ring closed
  at its end (`stream_play.cpp`); without it the engine's list would keep every one, and with its descriptor its
  memory, for as long as the engine runs.
- In the gateway and the recorder, `shm_open_existing` asks the engine over one connection per process, opened at the
  first request. Without an engine the request fails as a missing directory fails today, and the next request tries to
  connect again. That matters at the start: the gateway looks for an engine every so often until it finds one
  (`connect_engine` in `gw_core.cpp`), and on the phone its service may come up before the engine has opened its
  socket. The same attempt would find an engine started anew; nothing more is built for that.
- The recorder connects at each recording's start and leaves at its end; it registers nothing, so the hub only has to
  take clients as they come and go.

**What stays as it is.** The interface of `shm.h`, the code of the gateway and the recorder, and the engine's code above
`shm.h`; on Android `shm_android.cpp` grows the client and the server, and the engine starts and stops its server with
one call each.

**The checks.** `engine_link_check` and `recorder_check`, left out of the Android build so far (Section 159.11), come
back. The platform checks gain a case with two processes, in which a child opens a region of its parent's through the
hub and registers one that the parent then opens.

**The joint test.** On the test phone from adb's shell, the engine and the gateway, with the pages opened from the
computer's own browser at the phone's address, and a recording, so that the recorder attaches too.
