"""An external result drawn as 176.11 meant and the manual's Chapter 9 says (plan Section 176.12, the user's word "Fix it
here" and "Yes, same commit" for the Nyquist pop-up): H1 and H2 on the magnitude, phase and group delay plots, and
every curve of it, there, on the coherence and SNR plots and in the Nyquist pop-up, a line without markers.

- frontend/web/fra.js, seriesOf: rDual decided from the method alone again (!fitted, not an impulse method), with
  rSwept kept for the lines without markers, so that an external result draws H2 beside H1;
- frontend/web/fra.js, prepare's plots of the measurement picked last (the coherence, the SNR): an external result's
  curve a line without markers;
- frontend/web/fra.js, nyquistCurves: no dot at each of an external result's bins;
- frontend/checks/fra_page_check.js: the header's list, and checks of the curves of the free run's result it draws;
- framework_plan.md, 176.12: the fix as made and its status.

Each edit replaces a text found exactly once in HEAD's version of its file (git show HEAD:<path>), so that the result
is HEAD's text plus these hunks alone; written to the working file with the line endings it has there (the Drive
checkout holds the code with CRLF and the notes with LF; git stores LF). Every new line outside a table is at most 120
characters.

Usage, from anywhere:
    python edit_external_curves.py <repository root> [--check]
--check writes nothing and says, for each file, whether the working file already holds HEAD's text with the edits.
commit_external_curves.py imports expected() to rebuild the same texts.
"""
import subprocess
import sys
from pathlib import Path

FRA = "frontend/web/fra.js"
CHECK = "frontend/checks/fra_page_check.js"
PLAN = "notes/framework/framework_plan.md"

EDITS = {
    FRA: [
        (r"""                const rDual = r.reference >= 0 && !rSwept, sc = gainScale(r);
""",
         r"""                // H2 (and H_r) beside H1 decided from the method alone: an external result, drawn as lines (rSwept),
                // has both (framework_plan.md, Section 176.12); a fit and an impulse method draw one curve
                const rDual = r.reference >= 0 && !fitted && r.method !== "impulse", sc = gainScale(r);
"""),
        (r"""            series = rowIndices.map((row, i) => ({
                f: frequencies, v: (item.id === "snr" ? snrValues(result) : rows[row]) ?? [],  // a row it lacks: none
                colour: own ?? cssVar(TRACES[i]), dash: !distortion && i === 1, hollow: i === 1, swept,
""",
         r"""            // an external result's FFT bins, often thousands, as a line without markers, as the magnitude draws
            // them (framework_plan.md, Section 176.12)
            const lines = swept || !!result.external;
            series = rowIndices.map((row, i) => ({
                f: frequencies, v: (item.id === "snr" ? snrValues(result) : rows[row]) ?? [],  // a row it lacks: none
                colour: own ?? cssVar(TRACES[i]), dash: !distortion && i === 1, hollow: i === 1, swept: lines,
"""),
        (r"""        const f = r.rows[0], stepped = !fitted && r.method !== "impulse";
        if (relative) {
            const rel = relativeTo(r, curve);
            return [{f, ...parts(rel.db, rel.deg), colour, dash: fitted, dots: stepped, main: picked, labelled: picked}];
        }
        const dual = stepped && r.reference >= 0, sc = gainScale(r);
        return (dual ? [[1, 2], [3, 4]] : [[1, 2]]).map(([g, ph], i) => ({
            f, ...parts(r.rows[g].map(v => (Number.isFinite(v) ? v + sc.db : null)), r.rows[ph]), colour,
            dash: fitted || i === 1, dots: stepped && i === 0, main: picked && i === 0, labelled: picked && i === 0,
""",
         r"""        const f = r.rows[0], stepped = !fitted && r.method !== "impulse";
        // a dot at each point of a stepped sine, none at an external result's FFT bins, often thousands, which the
        // plots draw as lines (framework_plan.md, Section 176.12)
        const dotted = stepped && !r.external;
        if (relative) {
            const rel = relativeTo(r, curve);
            return [{f, ...parts(rel.db, rel.deg), colour, dash: fitted, dots: dotted, main: picked, labelled: picked}];
        }
        const dual = stepped && r.reference >= 0, sc = gainScale(r);
        return (dual ? [[1, 2], [3, 4]] : [[1, 2]]).map(([g, ph], i) => ({
            f, ...parts(r.rows[g].map(v => (Number.isFinite(v) ? v + sc.db : null)), r.rows[ph]), colour,
            dash: fitted || i === 1, dots: dotted && i === 0, main: picked && i === 0, labelled: picked && i === 0,
"""),
    ],
    CHECK: [
        (r"""//   switch; none for a run without its rows.
""",
         r"""//   switch; none for a run without its rows,
// - the external mode (framework_plan.md, Sections 176.8 to 176.12): no output ticked, its fields and the reasons Run
//   is disabled, a free run's start, status line and result bar, its result's curves (H1 solid and H2 dashed and no
//   H_r on the magnitude and the phase, one curve on the coherence and the SNR, all without markers, and no dots in
//   the Nyquist pop-up), and the External trigger's hits and window.
"""),
        (r"""        check("  kept with its counts under external, which draws it as lines without markers (1 = yes)",
              run("(() => { const r = FraHistory.last().result; return !!r.external; })()") ? 1 : 0, 1, 0);
""",
         r"""        check("  kept with its counts under external, which draws it as lines without markers (1 = yes)",
              run("(() => { const r = FraHistory.last().result; return !!r.external; })()") ? 1 : 0, 1, 0);
        // its curves (framework_plan.md, Section 176.12): H1 solid and H2 dashed, tagged for the readout, and no H_r,
        // whose rows it leaves empty; one curve on the coherence and on the SNR; every one a line without markers
        if (run("!!FraHistory.ref()")) run("FraHistory.toggleRef(FraHistory.ref().id)");
        $("phase-kind").value = "measured";
        run("drawResponse(new Set(plots.map(item => item.id)))");
        const curves = id => JSON.stringify(run(`(() => { const s = plots.find(item => item.id === "${id}").prepared;
            return ((s && s.series) || []).map(c => [c.label, !!c.dash, !!c.swept]); })()`));
        for (const id of ["magnitude", "phase"])
            checkText(`  its ${id} curves: H1 solid and H2 dashed, both without markers, no Hr`, curves(id),
                      JSON.stringify([["H1 ", false, true], ["H2 ", true, true]]));
        for (const id of ["coherence", "snr"])
            checkText(`  its ${id} curve: one, without markers`, curves(id), JSON.stringify([["", false, true]]));
        const ny = run("nyquistCurves()").map(c => [!!c.dash, !!c.dots]);
        checkText("  the Nyquist pop-up: H1 solid and H2 dashed, no dot at each bin", JSON.stringify(ny),
                  JSON.stringify([[false, false], [true, false]]));
"""),
    ],
    PLAN: [
        (r"""**The fix, not made.** The two-input drawing would again be decided from the method alone, as before 176.11, with
`rDual = r.reference >= 0 && !fitted && r.method !== "impulse"`, and `rSwept` kept for the lines without markers. An
external result would then draw H1 solid and H2 dashed and no $H_\mathrm{r}$, whose rows it leaves NaN, so that
`hasHr` is false for it. A check in `fra_page_check.js` would draw an external two-input result and count its series
and their tags.

**Status.** Open, for the user to decide. The manual's openings (commit 23ed8a31) give the line styles of a stepped
sine with two inputs and say that a device excited from elsewhere has no $H_\mathrm{r}$, which holds either way.
""",
         r"""**Two more of the same kind.** The plots of the measurement picked last, among them the coherence and the SNR, set
their markers from the method alone (`swept` in `prepare`), so that they drew a marker at each of an external
result's FFT bins, where the manual's Chapter 9 says the coherence and the SNR are drawn as lines without markers. The
Nyquist pop-up (`nyquistCurves`) put a dot at each point of H1 for every stepped result, an external one too, while
the plots draw it as a line.

**The fix.** At the user's word, for H2 and, in the same commit, for the pop-up's dots, the two-input drawing is
again decided from the method alone, as before 176.11:
`rDual = r.reference >= 0 && !fitted && r.method !== "impulse"`, with `rSwept` kept for the lines without markers.
An external result draws H1 solid and H2 dashed, both tagged for the readout, and no $H_\mathrm{r}$, whose rows it
leaves NaN, so that `hasHr` is false for it. The coherence and the SNR draw it as a line without markers
(`swept || !!result.external`), and the pop-up draws its H1 without a dot at each bin (`stepped && !r.external`); a
stepped sine's curves keep their markers and dots. `fra_page_check.js` now draws the external result of its free run
and compares the curves of the magnitude, phase, coherence and SNR plots and of the pop-up with these; it failed
before the fix and passes after it.

**Status.** Fixed in the program; not looked at in a browser. The manual needed no change: Chapter 9 already said
that such a result is drawn with H1 and H2, the coherence and the SNR as lines without markers, and its opening
(commit 23ed8a31) says that it has no $H_\mathrm{r}$.
"""),
    ],
}


def head_text(root, path):
    out = subprocess.run(["git", "--no-optional-locks", "-C", str(root), "show", "HEAD:" + path],
                         capture_output=True, check=True).stdout
    return out.decode("utf-8")


def apply(text, path):
    for old, new in EDITS[path]:
        count = text.count(old)
        if count != 1:
            raise SystemExit(f"{path}: the text to replace occurs {count} times: {old[:70]!r}")
        long = [line for line in new.split("\n") if not line.startswith("|") and len(line) > 120]
        if long:
            raise SystemExit(f"{path}: new lines over 120 characters: {long}")
        text = text.replace(old, new)
    return text


def expected(root):
    """HEAD's text of each changed file with these edits (LF), by path."""
    return {path: apply(head_text(root, path), path) for path in EDITS}


def on_disk(text, target):
    """The text with the line endings the working file has (CRLF where it holds any)."""
    crlf = target.exists() and b"\r\n" in target.read_bytes()
    return (text.replace("\n", "\r\n") if crlf else text).encode("utf-8")


def main():
    root = Path(sys.argv[1])
    check = "--check" in sys.argv[2:]
    for path, text in expected(root).items():
        target = root / path
        data = on_disk(text, target)
        if check:
            same = target.read_bytes() == data
            print(f"{path}: {'holds the edits' if same else 'DIFFERS from HEAD with the edits'}")
        else:
            target.write_bytes(data)
            lines = data.count(b"\n")
            print(f"{path}: written, {lines} lines")


if __name__ == "__main__":
    main()
