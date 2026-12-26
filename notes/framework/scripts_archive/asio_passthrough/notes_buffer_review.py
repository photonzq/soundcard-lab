"""The review of the pass-through's buffers that the user asked for after case C: plan Section 160.6, appended after
Section 160.5, which must be the plan's end; and a paragraph in interfaces.md, Section 23, after the paragraph on the
margin under ASIO. With --stage it stages interfaces.md as HEAD's blob plus this paragraph alone (git hash-object -w
--stdin, git update-index --cacheinfo), keeping HEAD's line endings, so that another session's uncommitted lines stay
out of the commit. Each anchor must occur exactly once.

Run:  python notes_buffer_review.py <repository root> [--stage]
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
STAGE = "--stage" in sys.argv
IFACE = ROOT / "notes" / "framework" / "interfaces.md"
PLAN = ROOT / "notes" / "framework" / "framework_plan.md"

IFACE_ANCHOR = r"""whenever it hands over an input while the engine runs on an ASIO driver (`PassInput::same_callback`).
"""
IFACE_NEW = IFACE_ANCHOR + r"""
**An offset beyond the input rings is refused, or measured again.** An offset $L$ whose first frame $n_0 - L$ is older
than the oldest frame the rings still hold, $w + K - \mathrm{capacity}$ with $w$ the write count and $K$ the input's
largest write, would read only overwritten frames. A latency set that gives such an $L$ is refused (state 3), and an
offset that reaches it while playing or after idle, as a drift between two clocks can carry it, is measured again with
a new `EV_PASS_OFFSET` (plan, Section 160.6). A $\Delta$ of code 35 stays in force after either stream is opened again,
although it belongs to the sessions it was measured on; until code 35 brings a new one, a latency set against it is off
by the change, or refused when that change carries the offset beyond the rings. While the engine runs on an ASIO driver
the main thread waits for the driver's callback to let go of a replaced pass-through input, as it waits for the render
thread.
"""

PLAN_END = r"""with ASIO). Not done: the cable check of Section 160.4 on the E2x2, and a build on Linux, where no ASIO stream exists
and the flag stays false.
"""
PLAN_NEW = PLAN_END + r"""
### 160.6 A review of the pass-through's buffers found two faults, now fixed

The user asked, once case C was built, for a careful look at the buffers' implementation for subtle races and early
frees. The review read the pass-through's input and its buffers (`engine/src/passthrough.h` and `.cpp`), their hand-over
between the main thread and whatever renders the output, the render thread or the ASIO driver's callback
(`engine/apps/engine_main.cpp`, `engine/src/output.cpp`), the ASIO stream's buffers with its opening, restart and closing
(`engine/src/asio_core.cpp`, `engine/src/asio_stream.cpp`), and the lossy reader of the rings that the pass-through reads
(`engine/src/ring.h`). An independent reading of the same code, given the code and not these conclusions, was set
beside it, and each of its claims was checked against the code. Four claims came out, in order of weight.

1. **A copy past the end of the pass-through's buffer: confirmed and fixed.** When the frames a block asks for are older
   than the oldest the ring still holds, the lossy reader starts at that oldest frame and copies up to the block's
   length from there (`ring_copy_lossy`, `engine/src/ring.h`). `read_ring` then moved those frames to their place in the
   window, $a = i_\mathrm{first} - (n_0 - L)$ frames in, with no bound, so for an offset $L$ beyond the ring the move
   wrote far past the buffer of one second, on the render thread or in the ASIO callback, at every block. Every other
   reader of the ring refuses such a copy or takes it as a skip; only the pass-through placed it. Nothing bounded $L$
   from above: the choice refused only a latency set too small, and the check after idle only an offset too small. Two
   ways lead there. A latency set by the user takes $L = \mathrm{round}(\mathrm{latency} \cdot f_s - \Delta)$ with the
   $\Delta$ of code 35, which stays in force when the output is opened again, while the new output's index starts at 0
   and the input's runs on; after the input has run longer than its ring, 10.9 s at 48 kHz by default (524 288 frames),
   such an $L$ lies far beyond the ring. And two devices on separate clocks carry an automatic $L$ beyond the ring after
   a drift of the ring's length, about 30 hours at 100 ppm ($10.9\ \mathrm{s} / 10^{-4}$). The fix bounds the move to
   the window (`read_ring`), and `pass_block` now compares $L$ with the largest offset whose frames every ring read still
   holds, $n_0 - w - K + \mathrm{capacity}$: a latency set beyond it is refused, and an offset that reaches it while
   playing or after idle is measured again. `check_beyond_ring` in `pass_checks` sets a latency against a $\Delta$ of
   $-2\,000\,000$ frames, which is refused and plays silence, and lets the input run 1 056 000 frames ahead of a playing
   pass-through, more than the ring's 1 048 576: the offset is measured again, the playback resumes after its second with
   the new least offset plus the margin, with two offset events, and the output equals the gain times the input $L$
   frames earlier, exactly.
2. **The input freed while the ASIO callback may still read it: confirmed and fixed.** `pass_detach` frees the replaced
   input at once unless a render thread runs, and under ASIO none does, since the driver's callback renders. Every path
   that detaches under ASIO stops the driver first, except one: when the client that switched Windows' enhancements off
   stops, the main loop puts them back and reopens the input (`reopen_input`), which detaches the pass-through's input
   before it closes the input and halts the driver. On a driver that path runs when the hold was left set on the way to
   it, because putting the endpoint's setting back failed or no input was open, since putting back an identifier such as
   `asio:NAME` that has no note in the journal succeeds. The callback could then read and write freed buffers; and the
   reopened input would also have left the driver stopped, its core still pointing at the closed slot's ingest, which a
   later reset request would have used. The fix is twofold. The main thread now counts a running driver as a renderer
   when it hands the pass-through's input over (`asio_serving`), so it waits for the callback's acknowledgement, which
   the callback gives at every switch through `output_render` and `pass_finish_block`, as the render thread does. And on
   a driver the end of that client only ends the hold, without reopening anything: the input passes no Windows
   enhancement there, and the journal's note is put back when the engine stops, as every note left there is
   (`sysfx_restore_all`). This was checked by reading and by building; an offline check would need the engine's main
   loop with a driver.
3. **A stale view of the render thread: plausible, left as it is.** `pass_detach` may find the render loop running just
   before it ends, for instance on a lost device; it then waits its 1000 ms for an acknowledgement that does not come,
   puts the input back, logs a possible stall and answers that the output is busy, and the next attempt succeeds. No
   memory is at risk, since the input put back stays alive.
4. **The order of stopping the driver: not a fault under the SDK's contract.** `asio_stream_close` stops the driver,
   disposes of its buffers and unloads it before it clears the pointers the callback uses, and the slots and the
   generator are freed after the halt. This is safe because the SDK's header rules that after `ASIOStop` returns the
   driver must in no case call the host's buffer switch. A driver that broke that rule, or whose stop failed (its result
   is not checked), would touch freed slots; a count of callbacks in progress, waited on after the stop, would guard
   against such a driver. It is not built.

The rest was found correct: the generations by which a replaced input is acknowledged, with their memory orders, the
replacement during a block and the reinstalled input after a timeout; the sequence counts of the settings and the
status; the opening, restart and closing of the ASIO stream, which all run on its control thread while the driver is
stopped; and the bounds of every other read. One point is the user's to settle, not a fault: a $\Delta$ of code 35
stays in force after either stream is opened again, though it belongs to the sessions it was measured on, so a latency
set by the user is then off by the change until $\Delta$ is measured again, and refused when the change carries it
beyond the rings. The cases are to keep it so, to set $\Delta$ to 0 at every reopening, so that the latency set leaves
out the converters' delay as it does when no $\Delta$ was ever measured, or to refuse a latency set until a new
$\Delta$ comes. All 173 checks of `pass_checks` pass, 8 of them new, and `pass_checks` and the engine build with 0
warnings (MSVC release with ASIO).
"""


def edit(text, old, new, label):
    if text.count(old) != 1:
        raise SystemExit(f"{text.count(old)} matches for the {label} anchor")
    return text.replace(old, new)


def rewrite(path, old, new, label):
    raw = path.read_bytes()
    crlf = b"\r\n" in raw
    t = edit(raw.decode("utf-8").replace("\r\n", "\n"), old, new, label)
    path.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


def stage_iface():
    rel = "notes/framework/interfaces.md"
    head = subprocess.run(["git", "-C", str(ROOT), "--no-optional-locks", "show", f"HEAD:{rel}"],
                          capture_output=True, check=True).stdout
    crlf = b"\r\n" in head
    t = edit(head.decode("utf-8").replace("\r\n", "\n"), IFACE_ANCHOR, IFACE_NEW, "interface (HEAD)")
    blob = (t.replace("\n", "\r\n") if crlf else t).encode("utf-8")
    sha = subprocess.run(["git", "-C", str(ROOT), "hash-object", "-w", "--stdin"], input=blob, capture_output=True,
                         check=True).stdout.decode().strip()
    subprocess.run(["git", "-C", str(ROOT), "update-index", "--cacheinfo", f"100644,{sha},{rel}"], check=True)
    print("staged", rel, "as HEAD plus the paragraph:", sha)


def main():
    if STAGE:
        stage_iface()
        return
    rewrite(IFACE, IFACE_ANCHOR, IFACE_NEW, "interface")
    raw = PLAN.read_bytes().decode("utf-8").replace("\r\n", "\n")
    if not raw.endswith(PLAN_END):
        raise SystemExit("Section 160.5 is no longer the plan's end: place Section 160.6 by hand")
    rewrite(PLAN, PLAN_END, PLAN_NEW, "plan")
    print("edited the interface note and the plan")


if __name__ == "__main__":
    main()
