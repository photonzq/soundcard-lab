"""The FRA page's tips for Align delay (framework_plan.md, Section 89): the new tip fra-align-help in
info_tips_texts_fra.py, and the magnitude's and the phase's tips and the setup's run-time tip (fra.js, with its JS entry
in the texts module) saying where the path's delay now comes from. Then write the tips with
    python info_tips_apply.py . info_tips_texts_fra.py --only fra-align-help,fra-mag-help,fra-phase-help
Run from the repository's root."""
import pathlib

TEXTS = pathlib.Path("notes/framework/scripts_archive/frontend_edits/info_tips_texts_fra.py")


def edit(p, pairs):
    p = pathlib.Path(p)
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{p}: expected one {old[:70]!r}, found {n}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(p, len(pairs), "edits")


ALIGN = r'''TIPS["fra.html", "fra-align-help"] = r"""Align delay plays a burst of uniform noise of peak $A_g=10^{L/20}$, $L$ the Stimulus peak (dBFS), for the Align time (s) $T$ on the Stimulus outputs, and finds it on the Response input by cross-correlation with the burst as played, searched over the streams' buffering plus 0.5 s. Its quality is the correlation at the peak,
$$q=\frac{\left|\sum_n x(n)\,y(n+\ell)\right|}{\sqrt{\sum_n x(n)^2\sum_n y(n+\ell)^2}},$$
with $x$ the burst as played, $y$ the Response input and $\ell$ the lag of the peak: 1 for a scaled, delayed copy. Against unrelated noise it scatters with a standard deviation of about $1/\sqrt{N}$, $N=Tf_s$ the burst's samples and $f_s$ the sample rate, so the burst counts as found when $q\geq6/\sqrt{N}$. With a signal-to-noise ratio $b$ per sample at the Response input, $q\approx\sqrt{b/(1+b)}$: a longer Align time finds a weaker path, about $b=-31$ dB for 1 s at 48 kHz and $-41$ dB for 10 s. The delay kept is $\ell$ in samples between the input's and the output's sample counts: the streams' own offset, new each time a stream opens, plus the path's delay. A stepped run with one input then plays no burst (it starts about 0.35 s sooner) and removes this delay from the phase; without a delay kept it plays a 0.35 s burst first, found by the same rule, and keeps what it finds. The line gives the delay in ms and in samples, its quality and when it was taken, and its tooltip the output and input; × forgets it. The delay is kept until either stream reopens: a run on another output, another Response input or the filtered input uses it as it is, so align again after changing the path. Two channels and the impulse methods do not use it."""

'''

edit(TEXTS, [
    ('TIPS["fra.html", "fra-units-about"] = ', ALIGN + 'TIPS["fra.html", "fra-units-about"] = '),
    ('input full scale over output full scale (0 dB: the input reads the level played), with the path\'s delay $\\tau_a$, '
     'found from a 0.35 s noise burst before the steps, removed.',
     'input full scale over output full scale (0 dB: the input reads the level played), with the path\'s delay $\\tau_a$ '
     'removed: the delay kept (Align delay, or an earlier run), or else one found from a 0.35 s noise burst before the '
     'steps.'),
    ('With one input the delay $\\tau_a$ of the whole path, found from a 0.35 s noise burst before the steps, is '
     'removed, so a pure delay shows as a flat phase;',
     'With one input the delay $\\tau_a$ of the whole path is removed (the delay kept by Align delay or an earlier run, '
     'or else one found from a 0.35 s noise burst before the steps), so a pure delay shows as a flat phase;'),
    ('''                "0 dB when the input reads the level played). Phase is relative to the stimulus, with the path's " +
                "delay, found from a 0.35 s noise burst before the steps, removed.";"""),''',
     '''                "0 dB when the input reads the level played). Phase is relative to the stimulus, with the path's " +
                "delay removed: the delay kept (Align delay), or else one found from a 0.35 s noise burst before " +
                "the steps.";"""),'''),
])
edit("frontend/web/fra.js", [
    ('''                "0 dB when the input reads the level played). Phase is relative to the stimulus, with the path's " +
                "delay, found from a 0.35 s noise burst before the steps, removed.";''',
     '''                "0 dB when the input reads the level played). Phase is relative to the stimulus, with the path's " +
                "delay removed: the delay kept (Align delay), or else one found from a 0.35 s noise burst before " +
                "the steps.";'''),
])
