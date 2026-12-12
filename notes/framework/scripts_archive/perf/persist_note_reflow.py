"""performance_review.md and persistence_after_note.py: inline formulas kept on one line each (previewers do not join a formula broken over a line).

    python persist_note_reflow.py notes/framework/performance_review.md notes/framework/scripts_archive/perf/persistence_after_note.py"""
import sys
from pathlib import Path
pairs = [
(r"""Counting every trace does not mean that every trace can be seen. Trace $n$ weighs $e^{\lambda n}$ with $\lambda = \ln
255 / L$ for a length of $L$ traces (interfaces.md, Section 24.2). The brightest pixel, which every trace crosses, holds
$h_\mathrm{max} = \sum_{k \le N} e^{\lambda k} \approx e^{\lambda N}/(1 - e^{-\lambda})$ after trace $N$, and a pixel
that only the trace $a$ traces earlier crossed holds $e^{\lambda (N - a)}$. Its share is $F = e^{-\lambda a}(1 -
e^{-\lambda})$, and its byte $b = \mathrm{round}(255\sqrt{F})$ stays at 1 or more while $255\sqrt{F} \ge 1/2$, that is
while""",
r"""Counting every trace does not mean that every trace can be seen. Trace $n$ weighs $e^{\lambda n}$ with
$\lambda = \ln 255 / L$ for a length of $L$ traces (interfaces.md, Section 24.2). The brightest pixel, which every trace
crosses, holds $h_\mathrm{max} = \sum_{k \le N} e^{\lambda k} \approx e^{\lambda N}/(1 - e^{-\lambda})$ after trace
$N$, and a pixel that only the trace $a$ traces earlier crossed holds $e^{\lambda (N - a)}$. Its share is
$F = e^{-\lambda a}(1 - e^{-\lambda})$, and its byte $b = \mathrm{round}(255\sqrt{F})$ stays at 1 or more while
$255\sqrt{F} \ge 1/2$, that is while"""),
(r"""For $L = 8$: $\lambda = 0.6927$, $1 - e^{-\lambda} = 0.4998$ and $a \le \ln(129\,986)/0.6927 = 11.775/0.6927 = 17.0$
traces. For $L = 32$: $\lambda = 0.1732$, $1 - e^{-\lambda} = 0.1590$ and $a \le \ln(41\,356)/0.1732 = 10.630/0.1732 =
61.4$ traces. For $L = 128$: $\lambda = 0.04329$, $1 - e^{-\lambda} = 0.04237$ and $a \le \ln(11\,020)/0.04329 =
9.307/0.04329 = 215$ traces.""",
r"""For $L = 8$: $\lambda = 0.6927$, $1 - e^{-\lambda} = 0.4998$ and
$a \le \ln(129\,986)/0.6927 = 11.775/0.6927 = 17.0$ traces. For $L = 32$: $\lambda = 0.1732$,
$1 - e^{-\lambda} = 0.1590$ and $a \le \ln(41\,356)/0.1732 = 10.630/0.1732 = 61.4$ traces. For $L = 128$:
$\lambda = 0.04329$, $1 - e^{-\lambda} = 0.04237$ and $a \le \ln(11\,020)/0.04329 = 9.307/0.04329 = 215$ traces."""),
]
for f in sys.argv[1:]:
    p = Path(f)
    b = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in b
    s = b.replace("\r\n", "\n")
    for old, new in pairs:
        assert s.count(old) == 1, (f, old[:60])
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("ok", f)
