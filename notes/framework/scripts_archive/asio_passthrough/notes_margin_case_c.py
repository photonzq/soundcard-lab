"""The user's case C of framework_plan.md, Section 160.3, as built: on an ASIO stream the pass-through leaves the margin
out of its offset. Writes three texts:
  - the Generator page's Margin tip (frontend_edits/info_tips_texts_generator.py, d-pmargin-help), which
    info_tips_apply.py then writes into generator.html (run it with --only d-pmargin-help);
  - a paragraph in interfaces.md, Section 23, after the rule for a latency set;
  - plan Section 160.5, appended after Section 160.4, which must be the plan's end.
With --stage it also stages interfaces.md as HEAD's blob plus this paragraph alone, so that another session's
uncommitted lines in the working file stay out of the commit (git hash-object -w --stdin, git update-index --cacheinfo),
keeping HEAD's line endings. Each anchor must occur exactly once.

Run:  python notes_margin_case_c.py <repository root> [--stage]
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
STAGE = "--stage" in sys.argv
TIPS = ROOT / "notes" / "framework" / "scripts_archive" / "frontend_edits" / "info_tips_texts_generator.py"
IFACE = ROOT / "notes" / "framework" / "interfaces.md"
PLAN = ROOT / "notes" / "framework" / "framework_plan.md"

TIP_ANCHOR = r"""The ramps at missing frames last $T_m$, at most the engine's ramp (10 ms unless set when
the engine starts)."""
TIP_NEW = TIP_ANCHOR + r""" On an ASIO driver the margin is left out of the offset, $L=L_\mathrm{min}$, 0 frames
there: the driver's callback takes in each input buffer before it fills the output buffer that plays next, so no input
frame can come late, and the latency is the driver's round trip alone. A Latency set is then refused only below
$L_\mathrm{min}$, and the margin sets only the ramps."""

IFACE_ANCHOR = r"""margin. Without a measured $\Delta$ (code 35 never sent, so $\Delta = 0$), $D$ leaves out the latency of the converters
and the drivers, up to 32 ms on this computer (Section 30.7 of the plan).
"""
IFACE_NEW = IFACE_ANCHOR + r"""
**On an ASIO stream the margin is left out of the offset** (plan, Section 160.3, the user's case C). One driver
callback there ingests the input before it renders the output, so the least offset is the same in every callback,
0 frames, and $L$ is the least offset itself; the refusal of a latency set and the check after idle use no margin
either. The margin still sets the ramps at missing frames and the limit of `EV_PASS_DRIFT`. Under WASAPI and ALSA, the
duplex thread included, it keeps its meaning. The main thread marks the pass-through's input as of the same callback
whenever it hands over an input while the engine runs on an ASIO driver (`PassInput::same_callback`).
"""

PLAN_END = r"""192 kHz Eq. (556) with the measured loop predicts 8.06 ms with the default margin and 6.06 ms with none. The check has
not been run.
"""
PLAN_NEW = PLAN_END + r"""
### 160.5 The user's choice, case C: the margin left out on an ASIO stream, as built

The user chose case C of Section 160.3: on an ASIO stream the engine leaves the margin out of the pass-through's
offset, and under WASAPI and ALSA the margin keeps its meaning. The pass-through's input carries a flag,
`PassInput::same_callback` (`engine/src/passthrough.h`), which the main thread sets from `asio_mode()` each time it
hands over an input (`pass_attach`, `engine/apps/engine_main.cpp`). Choosing an ASIO driver opens it for both
directions (Section 110.19), and every switch to or from a driver hands the input over again after the streams are up
(`streams_after`), so the flag follows the streams. In `pass_block` (`engine/src/passthrough.cpp`) the margin in the
offset is $m_\mathrm{off} = 0$ for such an input and $T_m f_s$ otherwise; it sets $L = \max s + m_\mathrm{off}$, the
check of the reserve after idle and the refusal of a latency set. The full margin still sets the ramps at missing
frames, $R = \min(T_m f_s, \text{the generator's ramp})$, and the drift's limit, since a jump in the driver's position
still leaves a gap that is ramped and a drift would still be a fault. The Margin's information on the Generator page
and the interface note (Section 23) say this. With the shortfall 0 in the callback, the latency is Eq. (556) with
$T_m = 0$, the last column of Table 381: 6.06 ms at 256 frames and 192 kHz with the measured loop.

**Checks.** `engine/diagnostics/pass_checks.cpp` gains `check_same_callback`, a schedule in the order of a buffer
switch: a packet of 480 frames ingested, then a block of 480 frames rendered from the same index, for 1.6 s at 48 kHz.
With the input marked, the pass-through plays after its second with the least offset 0, $L = 0$, the headroom 0, no
missing frame and no drift, and the output equals the gain times the input of the same frame exactly over more than
0.5 s after the ramp-in. The same schedule unmarked gives $L = 96$ frames, the least plus the margin of 2 ms. A latency
of 0.5 ms (24 frames), below the least plus that margin, plays with $L = 24$ when marked and is refused when not. All
165 checks of the program pass, 13 of them new, and `pass_checks` and the engine build with 0 warnings (MSVC release
with ASIO). Not done: the cable check of Section 160.4 on the E2x2, and a build on Linux, where no ASIO stream exists
and the flag stays false.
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
    t = TIPS.read_text(encoding="utf-8")
    if "On an ASIO driver the margin is left out" in t:
        raise SystemExit("the tip is edited already")
    TIPS.write_text(edit(t, TIP_ANCHOR, TIP_NEW, "tip"), encoding="utf-8")
    rewrite(IFACE, IFACE_ANCHOR, IFACE_NEW, "interface")
    raw = PLAN.read_bytes().decode("utf-8").replace("\r\n", "\n")
    if not raw.endswith(PLAN_END):
        raise SystemExit("Section 160.4 is no longer the plan's end: place Section 160.5 by hand")
    rewrite(PLAN, PLAN_END, PLAN_NEW, "plan")
    print("edited the tip, the interface note and the plan")


if __name__ == "__main__":
    main()
