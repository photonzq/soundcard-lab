"""framework_plan.md Section 37.5: the first run of the Python checks on the Linux machine, what failed and why, and
the two fixes it led to (the render checks' browser, the files check on a fresh machine). Argument: the repository
root."""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
s = p.read_text(encoding="utf-8")
anchor = "Making these three compare as the system writes (the separator, the line end and the error text taken from the\n"
i = s.index(anchor)
j = s.index("\n\n", i) + 2
add = (
    "The Python checks find their programs and folders through one module, `scm_client/programs.py`: the engine, its\n"
    "tools and the gateway in the preset build folders of each system, the recorder's status folder, and the headless\n"
    "browser, Edge on Windows and Chrome or Chromium on Linux (`scripts_archive/linux_port/edit_checks_posix.py`).\n"
    "`input_processing_check.py`, which checks Windows' processing of the input, says on Linux that there is nothing to\n"
    "check. `layout_dump` builds on both systems, and `layout_check.py` finds the Python layouts equal to the ones gcc\n"
    "compiles on the Linux machine, 237 comparisons and no difference, as to MSVC's.\n\n"
    "The first run of all 35 Python checks on the Linux machine (`run_checks_linux.sh`, both streams shared through\n"
    "PipeWire, the headset on the jack) ended with 15 passing and 20 failing:\n\n"
    "- Passing: the processing, calibration, delta, impedance and input-filter design checks, which need no engine; the\n"
    "  counters' reset, the FRA run in parallel, the generator and its filters, the input filter end to end, the\n"
    "  pass-through, the phase coherence and the volume, live; the layout; and the input processing, with nothing to\n"
    "  check.\n"
    "- Ten fail where they look for the tone at the input, which needs the loopback this machine lacks: calibration, delta\n"
    "  and feedback end to end, the engine's results, the FRA, the lock-in end to end, the meters, the sweeper, the tone's\n"
    "  bin lock, and the end-to-end check. The headset's microphone picks the tone up from its earpiece, at a gain of\n"
    "  +16.8 dB at 1 kHz in the sweep, which then stopped because the input clipped; the end-to-end check stopped where a\n"
    "  trigger at 0.99 of full scale, meant never to be reached, did not report itself armed within 3 s, most likely\n"
    "  because the clipping input reached it. Both are to be run again with a quiet input or a loopback cable.\n"
    "- Nine render checks timed out on their first navigation. Chrome on Linux asks the desktop's keyring over D-Bus for\n"
    "  the key of its cookie store before its first request; in an SSH session the keyring is locked, so every request\n"
    "  waited, while a `data:` page, which needs no cookies, loaded at once. With `--password-store=basic` the page loads\n"
    "  at once; the checks now start Chrome with it on Linux (`programs.BROWSER_FLAGS`), and the render checks are to be\n"
    "  run again.\n"
    "- `files_live_check.py` counted the data folder and its `snapshots` folder as left by the run: they did not exist\n"
    "  before on this machine, the gateway made them, and Delete rightly leaves them. They are still removed when empty,\n"
    "  but only the run's own files count now.\n\n")
s = s[:j] + add + s[j:]
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
