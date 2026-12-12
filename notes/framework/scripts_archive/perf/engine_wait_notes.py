r"""interfaces.md, Section 2, rule 5: a lapsed heartbeat while the same engine process runs keeps the link and the
settings; a client attaches only to an engine whose process runs. performance_review.md: the section on the heartbeat
lapse becomes what was decided, built and measured.

    python engine_wait_notes.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

root = Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if new in s:
            continue
        assert s.count(old) == 1, (rel, old[:70])
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


edit("notes/framework/interfaces.md", [(
"""5. Treat the engine as gone when the heartbeat in the control header has not changed for three heartbeat intervals.""",
"""5. Treat the engine as gone or not answering when the heartbeat in the control header has not changed for three
   heartbeat intervals. The gateway tells the two apart: while the engine process it attached to still runs (on
   Windows a handle on that process, opened when it attached; on Linux `kill(pid, 0)`) and the directory still names
   that engine's control mapping and pid, the engine is busy or paused, so the gateway keeps the link and every setting
   the engine holds, shows "the engine is not answering; waiting for it, settings kept" at the warning level and
   carries on when the heartbeat moves again. Once that process has ended, or the directory names another engine, it
   lets the engine go, and the next engine it finds gets every setting again (`gateway/src/engine_link.cpp`,
   `engine_same_runs`). A client attaches only to an engine whose process runs, since on Linux a killed engine leaves
   its mappings and the directory behind (Section 27.1). Check: `gateway/checks/engine_link_check.cpp`, with a stand-in
   engine in the check's own process whose heartbeat stops for 0.5 s, a directory changed to name another engine, a
   child process standing in for the engine and killed, and a pid that names no process.""")])

edit("notes/framework/performance_review.md", [(
"""During one of the counting runs on Windows the gateway logged "the engine stopped (its heartbeat stopped)", found the
engine again at once and sent its settings anew, which started the persistence picture again in the middle of a
measurement. The engine adds one to its heartbeat every 100 ms from its main loop, which also runs the processing
(`live_poll`) and the commands, and the gateway gives the engine up after three intervals without a beat, 0.3 s
(`gateway/src/engine_link.cpp`, `engine_alive`). Any stall of that loop longer than 0.3 s, a slow command or a busy
computer, therefore restarts the persistence, the averages and the scope's settings from the gateway's side. It
happened once in about four minutes of running here; on Linux the same lapse showed in the earlier runs (After the first
five fixes). Why the loop stalls is open; a longer tolerance in the gateway, or keeping the settings when the gateway
finds the same engine process again, would stop the restart.""",
"""During one of the counting runs on Windows the gateway logged "the engine stopped (its heartbeat stopped)", found the
engine again at once and sent its settings anew, which started the persistence picture again in the middle of a
measurement. The engine adds one to its heartbeat every 100 ms from its main loop, which also runs the processing
(`live_poll`) and the commands, and the gateway counted the engine as gone after three intervals without a beat, 0.3 s
(`gateway/src/engine_link.cpp`, `engine_alive`). Any stall of that loop longer than 0.3 s, a slow command or a busy
computer, therefore restarted the persistence, the averages and the scope's settings from the gateway's side. It
happened once in about four minutes of running here; on Linux the same lapse showed in the earlier runs (After the first
five fixes). Why the loop stalls is still open.

Of the two remedies, a longer tolerance and keeping the settings for the same engine, the second was chosen and built
(interfaces.md, Section 2, rule 5). When the heartbeat lapses, the gateway now asks whether the engine process it
attached to still runs and whether the directory still names that engine; if both hold it keeps the link and every
setting, says "the engine is not answering; waiting for it, settings kept", and carries on when the beats come back;
only an engine that stopped or was replaced is let go. Testing it showed an older fault on the same path: on Linux a
killed engine leaves its mappings and the directory behind, and the gateway attached to them every second, sent its
settings into nothing and let them go again, so its status changed between "engine found" and "the engine stopped"
every second. The gateway now refuses an engine whose process does not run and says "no engine running (the engine
named in the directory has stopped)".

Live on the Linux computer, with the persistence on at infinite length and the engine paused for 1.5 s (`kill -STOP`,
then `kill -CONT`): the gateway said it waited, answered again 1.2 and 1.3 s after the lapse in two runs, the engine
received no command after the pause, and the count of traces went on (432 to 436 across the pause, 770 at the end of
the first run; 375 to 386 and 689 in the second) without starting again; the pause shows as a break in the input, as it
should. The engine paused and then killed: the gateway waited, let it go when the process ended, and from then on said
that no engine runs, without attaching to the leftovers. `engine_link_check` passes 15 checks on both systems, and the
other 18 gateway checks pass.""")])
