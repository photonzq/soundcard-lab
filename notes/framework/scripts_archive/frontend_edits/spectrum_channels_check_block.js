
// ---- the spectrum's channels shown and its mini legend (README, Display) --------------------------------------------
{
    const pts = 4097, df = 48000 / 8192;
    const level = rows => new Float32Array(rows * pts).fill(-60);
    deliver(frame(2, 3, pts, 2, 0, df, level(3)));  // two channels and the cross row (flag 2)
    run("specTicks.build(2)");
    const boxes = (elements["spec-chs"].options || []).filter(o => typeof o === "object");
    check("a tickbox per input channel beside Spectrum (2 channels)", boxes.length, 2, 0);
    // the newest box of that id (the boxes are made again when the count of channels changes)
    const box = n => Object.entries(elements).filter(([, e]) => e.id === `spec-ch-${n}`).at(-1);
    const tick = (n, on) => { const [key, e] = box(n); e.checked = on; (listeners[key] || []).forEach(fn => fn()); };
    const sctx = elements.spectrum.getContext("2d");
    const drawn = () => {
        sctx.texts = [];
        sctx.strokes = [];
        run("drawSpectrum()");
        return {texts: sctx.texts, strokes: sctx.strokes};
    };
    const names = d => d.texts.filter(t => /^(Ch \d+|Cross)$/.test(t)).join(", ");
    let d = drawn();
    check("both ticked: both channels and the cross row drawn (1 = --ch1, --ch2 and --cross stroked)",
          d.strokes.includes("--ch1") && d.strokes.includes("--ch2") && d.strokes.includes("--cross") ? 1 : 0, 1, 0);
    check(`both ticked: the legend names every trace, as the scope's does (${names(d)}; 1 = "Ch 1, Ch 2, Cross")`, names(d) === "Ch 1, Ch 2, Cross" ? 1 : 0, 1, 0);
    tick(1, false);
    d = drawn();
    check("channel 2 unticked: its trace is not drawn, the cross row stays (1 = yes)",
          d.strokes.includes("--ch1") && !d.strokes.includes("--ch2") && d.strokes.includes("--cross") ? 1 : 0, 1, 0);
    check(`channel 2 unticked: the legend leaves it out (${names(d)}; 1 = "Ch 1, Cross")`, names(d) === "Ch 1, Cross" ? 1 : 0, 1, 0);
    elements["rta-on"].checked = true;
    d = drawn();
    check(`octave bands, channel 2 unticked: the legend names channel 1 alone (no cross row in the bands) (${names(d)}; 1 = "Ch 1")`, names(d) === "Ch 1" ? 1 : 0, 1, 0);
    elements["rta-on"].checked = false;
    tick(0, false);
    d = drawn();
    check("both unticked, with the cross row: the cross row alone, and no message (1 = yes)",
          !d.strokes.includes("--ch1") && !d.strokes.includes("--ch2") && d.strokes.includes("--cross") &&
          !d.texts.some(t => /No channel ticked/.test(t)) ? 1 : 0, 1, 0);
    deliver(frame(2, 2, pts, 0, 0, df, level(2)));  // no cross row
    d = drawn();
    check("both unticked, no cross row: nothing drawn, and the plot says why (1 = yes)",
          !d.strokes.includes("--ch1") && !d.strokes.includes("--ch2") &&
          d.texts.some(t => /No channel ticked beside Spectrum/.test(t)) ? 1 : 0, 1, 0);
    run("specTicks.build(1)");
    check("one input channel: no tickbox, and channel 1 shown although it was unticked with two (1 = yes)",
          run("specShows(0)") ? 1 : 0, 1, 0);
    run("specTicks.build(2)");
    check("two channels again: the channels unticked before stay unticked (1 = yes)",
          !run("specShows(0)") && !run("specShows(1)") && box(0)[1].checked === false ? 1 : 0, 1, 0);
    tick(0, true);
    tick(1, true);
    d = drawn();
    check("both ticked again: both drawn (1 = yes)", d.strokes.includes("--ch1") && d.strokes.includes("--ch2") ? 1 : 0, 1, 0);
}
