"""The bar of a plot's picture gains its settings and what it shows (plan Section 170.7, the user's request; the user
chose the plot's traces for "sources"): frontend/web/app.js's captureInfo for the main page's scope, spectrum and
spectrogram, inserted after the channel boxes; capture.js's two lines (Settings, Shown) and the capture check's
three checks of them, from their working files; interfaces.md Section 9.15, the frontend README, plan Section 170.7 and
the archive index from HEAD's blobs plus these edits. app.js's edit is the block of the working file that HEAD lacks,
taken only when the working file is HEAD with that block alone. Through ../remote_fra_example/commit_example.py's
procedure. Run from the repository's root:

    python commit_info_bar.py <commit message file> <own path> ...
"""
import importlib.util
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))


def head_text(path):
    return subprocess.run(["git", "-C", ROOT, "show", f"HEAD:{path}"], capture_output=True, check=True).stdout.decode()


def app_edit():
    """The working app.js's one inserted block as an anchored edit of HEAD's: HEAD's 300 characters before it, and
    those with the block."""
    head = head_text("frontend/web/app.js")
    with open(os.path.join(ROOT, "frontend", "web", "app.js"), "rb") as f:
        work = f.read().decode().replace("\r\n", "\n")
    p = 0
    while p < min(len(head), len(work)) and head[p] == work[p]:
        p += 1
    s = 0
    while s < len(head) - p and s < len(work) - p and head[-1 - s] == work[-1 - s]:
        s += 1
    if len(head) - p - s != 0:
        sys.exit("frontend/web/app.js: the working file differs from HEAD by more than one inserted block; stop")
    block = work[p:len(work) - s]
    if "captureInfo" not in block:
        sys.exit("frontend/web/app.js: the inserted block is not the picture's settings; stop")
    old = head[p - 300:p]
    if head.count(old) != 1:
        sys.exit("frontend/web/app.js: the anchor before the block is not unique; stop")
    return old, old + block


INTERFACES = [
    ("""- the heading's values as shown: its visible elements of class `value` or `accent-text` and any marked
  `data-capture`, not those in buttons, links, labels, lists or information bubbles, nor one marked
  `data-capture="off"`, nor the cursor's readout;
""", """- the heading's values as shown: its visible elements of class `value` or `accent-text` and any marked
  `data-capture`, not those in buttons, links, labels, lists or information bubbles, nor one marked
  `data-capture="off"`, nor the cursor's readout;
- for a plot whose page describes it (`captureInfo`, below), "Settings:" and "Shown:": on the main page the scope's
  span, trigger mode and trigger, the spectrum's FFT length, window, ENBW, overlap, averaging, octave bands and
  triggering, and the spectrogram's FFT length, window and ENBW; and the input channels each draws, of how many, with
  the scope's triggered average and persistence and the spectrum's cross-spectrum when they are on
  (framework_plan.md, Section 170.7);
"""),
    ("""**For other code.** Each plot of both `Plot` classes (`plot.js`, and the lock-in page's own in `lockin.js`) puts itself
in `globalThis.ScmPlots`.""", """**For other code.** Each plot of both `Plot` classes (`plot.js`, and the lock-in page's own in `lockin.js`) puts itself
in `globalThis.ScmPlots`. A page may give a plot `captureInfo()`, which returns `{settings, shown}`, the texts of the
bar's two lines; a plot without it, or one that throws, gives no such lines."""),
]

PLAN_170_7 = r"""
### 170.7 The settings and what each plot shows, in the bar

The user asked for basic information in the bar of the scope, the spectrum and the spectrogram: the FFT's points and
ENBW, which inputs are on, and what the plot shows. Asked whether "sources" meant the signal sources playing or the
plot's own traces, the user chose the plot's traces. The bar gains two lines for a plot whose page describes it,
"Settings:" and "Shown:", which the main page gives for its three plots (`captureInfo` in `frontend/web/app.js`). They
come from the page's own fields and channel boxes rather than from the Display panel's summaries, which wait for the
gateway's state:

- *the scope*: its span, trigger mode and trigger (the kind, the slope and level in full scale and the channel; the
  window's limits; none when free running), and its run state when it is not running; shown: the channels ticked, of
  how many inputs, and the triggered average (its kind and count) and the persistence (its length) when they are on;
- *the spectrum*: the FFT's length, window and ENBW (the window's in bins times the input's rate over the length, as
  the summaries give it, left out while the rate is not known), the overlap, the averaging (its kind and frames or
  seconds), and the octave bands and the triggering when they are on; shown: the channels ticked and the
  cross-spectrum with its pair when it is on;
- *the spectrogram*: the FFT's length, window and ENBW, its time shown being in the heading's values already; shown:
  its channel, of how many inputs.

On an engine and a gateway with the computer's microphones (`scripts_archive/panel_screenshot/info_bar_live_probe.py`,
the spectrum's linear averaging of 16 frames and its cross-spectrum set over the REST routes, the scope's persistence
of 32 traces and its triggered average set on the page) the bars read:

- scope: "Settings: span 10 ms · Auto mode · Edge trigger, rising at 0.000 FS on Ch 1" and "Shown: Ch 1, Ch 2 (of 2
  inputs); triggered average, linear, triggers (64); persistence of 32 traces", under the heading's own "triggered
  persistence of 32 traces averaged 64 of 64 traces, complete";
- spectrum: "Settings: 8192 points · Flat top, HFT144D · ENBW 26.59 Hz · overlap 50 % · averaging linear, 16 FFT
  frames" and "Shown: Ch 1, Ch 2 (of 2 inputs); cross-spectrum, magnitude, channels 2 and 1; uncorrelated noise
  about 6.0 dB down";
- spectrogram: "Settings: 2048 points · Hann · ENBW 35.16 Hz" and "Shown: Ch 1 (of 2 inputs)".

`frontend/checks/capture_check.py` checks the three plots' lines too, 32 checks, all passed; the 34 Node checks pass.
The other pages give no such lines yet; a page adds them by giving its plots `captureInfo` (interfaces.md, Section
9.15).
"""

PLAN_END_170_6 = """user's files with it, 526 checks, all passed. The 34 Node checks of `frontend/checks` pass. All were run on main with
these edits, in a folder of its own, and the gateway was built there without the optional libraries, with no compiler
warning.
"""

README = [
    ("""readout; a right-click in a margin gives a picture without the cursor. Shift with the right-click opens the browser's
own menu (`notes/framework/interfaces.md`, Section 9.15).
""", """readout; a right-click in a margin gives a picture without the cursor. On the main page the bar also gives each plot's
settings (the FFT's points, window and ENBW, the averaging, the trigger) and what it shows (the channels, the
cross-spectrum, the scope's average and persistence). Shift with the right-click opens the browser's own menu
(`notes/framework/interfaces.md`, Section 9.15).
"""),
]

INDEX = [
    ("""| `panel_screenshot/capture_notes.py` | The notes that `commit_capture.py` takes in: interfaces.md Sections 9.15 and 8.2, plan Section 170.6, the frontend README, these rows. | Historical |
""", """| `panel_screenshot/capture_notes.py` | The notes that `commit_capture.py` takes in: interfaces.md Sections 9.15 and 8.2, plan Section 170.6, the frontend README, these rows. | Historical |
| `panel_screenshot/info_bar_live_probe.py` | Pictures of the main page's scope, spectrum and spectrogram on an engine and a gateway, their bars printed (plan Section 170.7); `--extras` sets the averaging, the cross-spectrum, the persistence and the scope's average first. | PNGs to `--out` |
| `panel_screenshot/commit_info_bar.py` | Section 170.7 with the main page's `captureInfo`, `capture.js`'s two lines and their checks, committed from HEAD's blobs (app.js's one inserted block taken from the working file). | Historical |
"""),
]

EDITS = {
    "frontend/web/app.js": [app_edit()],
    "notes/framework/interfaces.md": INTERFACES,
    "notes/framework/framework_plan.md": [(PLAN_END_170_6, PLAN_END_170_6 + PLAN_170_7)],
    "frontend/README.md": README,
    "notes/framework/scripts_archive/README.md": INDEX,
}

if __name__ == "__main__":
    # the working app.js is HEAD with the block alone (app_edit checked it): put back HEAD's text, so that the commit's
    # procedure writes the committed file in its place rather than adding the block a second time
    with open(os.path.join(ROOT, "frontend", "web", "app.js"), "wb") as f:
        f.write(head_text("frontend/web/app.js").encode())
    spec = importlib.util.spec_from_file_location(
        "commit_example", os.path.join(HERE, "..", "remote_fra_example", "commit_example.py"))
    commit_example = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(commit_example)
    commit_example.EDITS = EDITS
    commit_example.main()
