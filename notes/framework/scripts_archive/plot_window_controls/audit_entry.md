## Minimizing the maximized plot left that plot alone on the page (the user's report, main page)

The user reported that on the main page, minimizing a maximized plot did not bring the other plots back: only that plot
was left on the page, folded to its heading. Maximize (`setMaximized` in `frontend/web/app.js`) gives one plot the whole
plot area by marking the area `maximized` and the plot `maxed`, and a rule of `index.css` hides every other plot while
the area is so marked (`.plots.maximized > .panel:not(.maxed)`). Minimize (`setMinimized`) only marked the plot
`minimized` and left the maximized marks and the kept maximized plot as they were, so that the other two stayed hidden
and the one shown was folded; the layout so kept came back after a reload too. Close already restored the layout before
closing a maximized plot (`setOpen`), and Maximize already took a plot's minimize away; Minimize lacked the reverse.

**Fixed** in {COMMIT}: `setMinimized` restores the layout first when the plot minimized is the maximized one, so that
the other plots show again and this one sits minimized among them, and the kept layout then holds no maximized plot.
`page_logic_check.js` maximizes the spectrum and minimizes it: nothing is left maximized and the spectrum is minimized,
and restored again it is shown and not maximized. On the code before the fix both checks fail; with it they and all 36
page check programs pass. The fix was checked by these readings, not in a browser.
