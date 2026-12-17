"""The tips of the delay shared by the Sweeps page (framework_plan.md, Section 89.7): sw-align-help new in
info_tips_texts_sweeps.py, sw-help and sw-p-phase-help on where the block and the phase come from, and in
info_tips_texts_fra.py fra-align-help saying the Sweeps page shares the delay. Then
    python info_tips_apply.py . info_tips_texts_sweeps.py --only sw-align-help,sw-help,sw-p-phase-help
    python info_tips_apply.py . info_tips_texts_fra.py --only fra-align-help
Run from the repository's root."""
import pathlib

EDITS = "notes/framework/scripts_archive/frontend_edits/"


def edit(path, pairs):
    p = pathlib.Path(path)
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{path}: expected one {old[:70]!r}, found {n}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(path, len(pairs), "edits")


ALIGN = r'''TIPS["sweeps.html", "sw-align-help"] = r"""The Sweeps page shares the delay kept with the FRA page: the lag $\ell$, in samples, between the input's and the output's sample counts for the same sample of the stimulus, the streams' own offset, new each time a stream opens, plus the path's delay. Align delay here plays a burst of uniform noise of peak $A_g=10^{L/20}$, $L$ the sweep's highest level (dBFS), for the Align time (s) $T$ on the Outputs ticked, and finds it on the Response input by cross-correlation with the burst as played; it counts as found when the correlation at the peak reaches $6/\sqrt{N}$, $N=Tf_s$ the burst's samples and $f_s$ the sample rate. The Align time is the FRA page's, shared. With a delay kept, each step's block starts Settle (ms) after the stimulus's change reaches the Response input, at its output sample count plus $\ell$, and the tone's phase is read against the Tone generator's phase $\ell$ samples earlier. A sweep without a Reference input and without a delay kept aligns first, in the same way, before its first step. With a Reference input a sweep uses a delay kept and never aligns; without one it runs as before, its block starting Settle (ms) after the step's command, counted in input frames, and its phase read through the Output-to-input offset $\Delta$ set on the Lock-in page. The line gives the delay kept in ms and in samples, its quality and when it was taken, and × forgets it for both pages. It is kept until either stream reopens: align again after changing the path."""

'''

edit(EDITS + "info_tips_texts_sweeps.py", [
    ('TIPS["sweeps.html", "sw-units-help"] = ', ALIGN + 'TIPS["sweeps.html", "sw-units-help"] = '),
    ('''to its frequency $f$, on the Outputs ticked. Its block starts Settle (ms) after the step's command, counted in input
frames, and lasts Dwell (ms):''', '''to its frequency $f$, on the Outputs ticked. Its block starts Settle (ms) after the stimulus reaches the Response input
by the delay kept (Align time), or without one Settle (ms) after the step's command, counted in input frames, and lasts
Dwell (ms):'''),
    ('''$a_1\\sin\\left(\\varphi(n-\\Delta)+\\theta\\right)$ over the block's frames $n$, where $\\varphi(n)$ is the Tone generator's
(tone 1's) phase at output frame $n$ and $\\Delta$ is the Output-to-input offset in frames, measured or set on the
Lock-in page, so that the offset between the output's and the input's frame numbers is taken out.''',
     '''$a_1\\sin\\left(\\varphi(n-\\ell)+\\theta\\right)$ over the block's frames $n$, where $\\varphi(n)$ is the Tone generator's
(tone 1's) phase at output frame $n$ and $\\ell$ is the delay kept (Align time), in frames, or without one the
Output-to-input offset $\\Delta$ measured or set on the Lock-in page, so that the offset between the output's and the
input's frame numbers, with the path's delay that each holds, is taken out.'''),
])
edit(EDITS + "info_tips_texts_fra.py", [(
    "Two channels and the impulse methods do not use it.\"\"\"",
    "Two channels and the impulse methods do not use it; the Sweeps page shares it, its Align time too.\"\"\"")])
