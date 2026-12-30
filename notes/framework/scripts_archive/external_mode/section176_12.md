### 176.12 An external result's H2, found missing from the plots

The page draws an external result's H1 alone on the Magnitude, Phase and Group delay plots, without the H2 that 176.8
chose to show and that the manual's Chapter 9 describes for such a result ("H1 and H2, the coherence and the SNR"). It
was found by reading the page's code, not by a run, while the manual's openings of Chapters 9 and 23 were extended to
name $H_\mathrm{r}$ and the excitation from elsewhere and the text had to say which curves such a result has.

**The cause.** To draw an external result as lines without markers, since it has a value at every FFT bin, 176.11's
page change (commit fee17cb9) added `|| !!r.external` to `rSwept` in `seriesOf`, which makes the plots' series in
`frontend/web/fra.js`. The same flag decides which estimates are drawn: `rDual = r.reference >= 0 && !rSwept`, and the
series are `item.rows.slice(0, rDual ? (hasHr(r) ? 3 : 2) : 1)`. For an external result `rDual` is therefore false,
and only the first row, H1, is drawn, without the "H1 " and "H2 " tags that name the curves in the cursor's readout.
The rest of the page decides from the method alone and takes the result as a two-input stepped one: `displayResult`
shows the legend and the Coherence plot, and `saveResultCsv` writes H2's columns. The page check's 19 checks of the
external mode (176.11) cover the setup, the status line and the result bar, not the plots' series.

**The fix, not made.** The two-input drawing would again be decided from the method alone, as before 176.11, with
`rDual = r.reference >= 0 && !fitted && r.method !== "impulse"`, and `rSwept` kept for the lines without markers. An
external result would then draw H1 solid and H2 dashed and no $H_\mathrm{r}$, whose rows it leaves NaN, so that
`hasHr` is false for it. A check in `fra_page_check.js` would draw an external two-input result and count its series
and their tags.

**Status.** Open, for the user to decide. The manual's openings (commit 23ed8a31) give the line styles of a stepped
sine with two inputs and say that a device excited from elsewhere has no $H_\mathrm{r}$, which holds either way.
