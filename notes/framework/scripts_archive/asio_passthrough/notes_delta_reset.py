"""The user's choice for the stale Delta of plan Section 160.6, as built: the pass-through's Delta goes back to 0 when
either stream is opened again or starts a new session. Writes plan Section 160.7, appended after Section 160.6, which
must be the plan's end, and three edits of interfaces.md: the sentence on the stale Delta in Section 23's paragraph on
offsets beyond the rings, and the rows of codes 35 and 45. With --stage it stages interfaces.md as HEAD's blob plus
these edits alone (git hash-object -w --stdin, git update-index --cacheinfo), keeping HEAD's line endings. Each old
text must occur exactly once.

Run:  python notes_delta_reset.py <repository root> [--stage]
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
STAGE = "--stage" in sys.argv
IFACE = ROOT / "notes" / "framework" / "interfaces.md"
PLAN = ROOT / "notes" / "framework" / "framework_plan.md"

IFACE_EDITS = [
    (r"""a new `EV_PASS_OFFSET` (plan, Section 160.6). A $\Delta$ of code 35 stays in force after either stream is opened again,
although it belongs to the sessions it was measured on; until code 35 brings a new one, a latency set against it is off
by the change, or refused when that change carries the offset beyond the rings. While the engine runs on an ASIO driver""",
     r"""a new `EV_PASS_OFFSET` (plan, Section 160.6). The pass-through's $\Delta$, that of code 35, goes back to 0 when either
stream is opened again or starts a new session, since it belongs to the sessions it was measured on; until code 35
brings a new one, a latency set leaves out the delay of the converters and the drivers, as without a measured $\Delta$
(plan, Section 160.7). The lock-in, the fast demodulators and the generator trigger keep the offset in force. While the
engine runs on an ASIO driver"""),
    (r"""| none | Sets the offset used by the generator trigger and lock-in. Rejects a measurement if either stream changed |""",
     r"""| none | Sets the offset used by the generator trigger, the lock-in and the pass-through; for the pass-through it goes back to 0 when either stream is opened again or starts a new session (plan, Section 160.7). Rejects a measurement if either stream changed |"""),
    (r"""`results[2]` $D = L + \Delta$ (frames, with the $\Delta$ of code 35)""",
     r"""`results[2]` $D = L + \Delta$ (frames, with the pass-through's $\Delta$: that of code 35, 0 after either stream was opened again)"""),
]

PLAN_END = r"""$\Delta$ comes. All 173 checks of `pass_checks` pass, 8 of them new, and `pass_checks` and the engine build with 0
warnings (MSVC release with ASIO).
"""
PLAN_NEW = PLAN_END + r"""
### 160.7 The user's choice for a stale Delta: the pass-through's Delta goes back to 0 when a stream is opened again, as built

Of the three cases of Section 160.6 the user chose the second: when either stream is opened again, the pass-through's
$\Delta$ goes back to 0. A latency set by the user then leaves out the delay of the converters and the drivers until
$\Delta$ is measured again, as it does when no $\Delta$ was ever measured (up to 32 ms on the laptop, Section 30.7),
instead of being off by the change of the streams' offset or refused. The engine keeps, beside the pass-through's
settings, the keys of the streams its $\Delta$ was set for, the generation and the session of the input and of the
output (`pass_delta_keys`, `engine/apps/engine_main.cpp`), which code 35 records when it sets $\Delta$. At every pass
of its main loop the engine compares them with the streams' present keys; when they differ, because either stream was
opened again, closed or started a new session (as after an ASIO driver's reset), it sets the pass-through's $\Delta$
to 0, hands the settings to the pass-through again when a latency is set, so that its offset is chosen anew after the
measuring second, and writes a line to the console. Code 44 no longer copies the engine's $\Delta$ into the
pass-through's settings, so that a later setting does not bring back a $\Delta$ that has gone stale, and code 45 reports
$D = L + \Delta$ with the pass-through's own $\Delta$. The choice concerns the pass-through alone: the lock-in, the fast
demodulators and the generator trigger keep the offset in force, as Section 24.3 describes. The engine builds with 0
warnings and the 173 checks of `pass_checks` pass; the reset itself lives in the engine's main loop, which no offline
check runs, and it has not been run live.
"""


def edit(text, old, new, label):
    if text.count(old) != 1:
        raise SystemExit(f"{text.count(old)} matches for the {label} anchor")
    return text.replace(old, new)


def iface_text(text):
    for i, (old, new) in enumerate(IFACE_EDITS):
        text = edit(text, old, new, f"interface {i + 1}")
    return text


def main():
    if STAGE:
        rel = "notes/framework/interfaces.md"
        head = subprocess.run(["git", "-C", str(ROOT), "--no-optional-locks", "show", f"HEAD:{rel}"],
                              capture_output=True, check=True).stdout
        crlf = b"\r\n" in head
        t = iface_text(head.decode("utf-8").replace("\r\n", "\n"))
        blob = (t.replace("\n", "\r\n") if crlf else t).encode("utf-8")
        sha = subprocess.run(["git", "-C", str(ROOT), "hash-object", "-w", "--stdin"], input=blob, capture_output=True,
                             check=True).stdout.decode().strip()
        subprocess.run(["git", "-C", str(ROOT), "update-index", "--cacheinfo", f"100644,{sha},{rel}"], check=True)
        print("staged", rel, "as HEAD plus these edits:", sha)
        return
    raw = IFACE.read_bytes()
    crlf = b"\r\n" in raw
    t = iface_text(raw.decode("utf-8").replace("\r\n", "\n"))
    IFACE.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    raw = PLAN.read_bytes()
    crlf = b"\r\n" in raw
    t = raw.decode("utf-8").replace("\r\n", "\n")
    if not t.endswith(PLAN_END):
        raise SystemExit("Section 160.6 is no longer the plan's end: place Section 160.7 by hand")
    t = edit(t, PLAN_END, PLAN_NEW, "plan")
    PLAN.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print("edited the interface note and the plan")


if __name__ == "__main__":
    main()
