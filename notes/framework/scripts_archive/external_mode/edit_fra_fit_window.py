"""The curve fit's column that takes the response window's damping out (framework_plan.md, Sections 176.3 and 176.11).

One-off edit of frontend/web/fra_fit.js, run from the repository's root: in the Fit view of a measurement averaged over
hits with the exponential window on the response (its result's external.mode 2 and external.tau_w_s > 0), a short
line names the window, with an information icon, and the root table gains "Q, window out", each root's Q with
1 / (2 pi tau_w) added to its real part (plan Eq. 577). The roots, f0, Q and the curve stay the fit's. Each replacement
must match exactly once; the file keeps its own line endings.
"""
from pathlib import Path

p = Path("frontend/web/fra_fit.js")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
t = raw.replace("\r\n", "\n")

edits = [
    ('            const tbl = node("table", {className: "fit-roots"});\n',
     '            // A measurement averaged over hits with the exponential window e^(-t / tau_w) on the response\n'
     '            // (framework_plan.md, Section 176.3, Eq. 577; its result\'s external.tau_w_s): the window added 1 / tau_w\n'
     '            // to every root\'s decay rate, 1 / (2 pi tau_w) in these roots\' hertz. In the Fit view the last column\n'
     '            // gives each root\'s Q with that taken out, its real part raised by `back`; the roots, f0, Q and the\n'
     '            // curve stay the fit\'s, of the response as measured.\n'
     '            const xr = view.which === "fit" ? measurement()?.entry?.result?.external : null;\n'
     '            const tauW = xr && xr.mode === 2 && xr.tau_w_s > 0 ? xr.tau_w_s : 0;\n'
     '            const back = tauW > 0 ? 1 / (2 * Math.PI * tauW) : 0;\n'
     '            if (back > 0 && view.form === "pz") {\n'
     '                const line = node("p", {className: "small", textContent: `Response window ${num6(tauW)} s`});\n'
     '                infoIcon("fra-fit-window", "The hits were averaged with the response weighted by e^(-t / tau) " +\n'
     '                    "from the trigger on, tau being the Window time constant, which adds 1 / tau to the decay " +\n'
     '                    "rate of every pole and zero (Herlufsen, pp. 52 and 53). Q, window out is each root\'s Q with " +\n'
     '                    `that taken out: its real part raised by 1 / (2 pi tau) = ${num6(back)} Hz. The roots, f0, Q ` +\n'
     '                    "and the curve are the fit\'s, of the response as measured.", line);\n'
     '                out.push(line);\n'
     '            }\n'
     '            const tbl = node("table", {className: "fit-roots"});\n'),
    ('                tr(["", "Root", "f₀", "Q"], "fit-head");\n',
     '                tr(["", "Root", "f₀", "Q", ...(back > 0 ? ["Q, window out"] : [])], "fit-head");\n'),
    ('                        const qText = q === null ? "real" : num6(q);\n'
     '                        const cells = [kind, rootCell, hz(f0), qText];\n',
     '                        const qText = q === null ? "real" : num6(q);\n'
     '                        const qOut = back > 0 ? natural([r[0] + back, r[1]]).q : null;\n'
     '                        const cells = [kind, rootCell, hz(f0), qText,\n'
     '                                       ...(back > 0 ? [qOut === null ? "real" : num6(qOut)] : [])];\n'),
]
for old, new in edits:
    n = t.count(old)
    assert n == 1, (n, old[:100])
    t = t.replace(old, new)
if crlf:
    t = t.replace("\n", "\r\n")
p.write_bytes(t.encode("utf-8"))
print("fra_fit.js edited:", len(edits), "replacements")
