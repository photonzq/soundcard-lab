"""One-off edit of notes/framework/webgl_drawing_review.md: the four correctness cases fixed, as the user asked. The
statuses' definitions gain "fixed"; the table's rows 1 to 4 and each case's status give the fix and its commit, its
check in the render checks and what the check showed on the code before the fix (case 3 from case3_probe.py and the
render check's runs); case 3's status notes the 3D window's own form of the case, one frame without slices, for the
user's decision; the checks' status names the render checks' new cases and the checks run with the four fixes.

    python edit_review_note_correctness.py NOTE H1 H2 H3 H4

NOTE is the note's path (the working file, or a copy of HEAD's text for the commit); H1 to H4 the commits of cases 1
to 4. Each old text must occur exactly once.
"""
import sys


def pairs(h1, h2, h3, h4):
    return [
        ("""at `93a29f59` and a headless Edge.
""", """at `93a29f59` and a headless Edge. The four correctness cases are fixed in the commits their statuses name, each
with its case in the render checks.
"""),
        ("""sections below repeat each finding's status where they describe it. Adopted means built as the review proposes, in
the commit named; open means confirmed and not yet fixed; deferred means left for a later decision, for the reason
its section gives.
""", """sections below repeat each finding's status where they describe it. Fixed means the fault removed in the commit
named, with a check in the render checks; adopted means built as the review proposes, in the commit named; deferred
means left for a later decision, for the reason its section gives.
"""),
        ("""| Correctness case 1 | Confirmed in the code; Direct3D 11 saturates the conversion, so the colour is right there | Open |
""", f"""| Correctness case 1 | Confirmed in the code; Direct3D 11 and the software renderer saturate the conversion, so the colour is right on both | Fixed, `{h1}` |
"""),
        ("""| Correctness case 2 | Confirmed in a browser | Open |
""", f"""| Correctness case 2 | Confirmed in a browser, on the main page and in the 3D window | Fixed, `{h2}` |
"""),
        ("""| Correctness case 3 | Confirmed in the code; one frame | Open |
""", f"""| Correctness case 3 | Confirmed in a browser; one frame | Fixed, `{h3}` |
"""),
        ("""| Correctness case 4 | Confirmed in the code | Open |
""", f"""| Correctness case 4 | Confirmed in a browser | Fixed, `{h4}` |
"""),
        ("""These cases were identified by inspection. Cases 1 and 2 were then run in a headless Edge; each case's status
gives the result.
""", """These cases were identified by inspection and then run in a headless Edge. Each is fixed, and the spectrogram's and
the waterfall's render checks ([sgram_gl_render_check.py](../../frontend/checks/sgram_gl_render_check.py),
[wf_gl_render_check.py](../../frontend/checks/wf_gl_render_check.py)) hold it; each case's status gives the fix,
its check and what the check showed on the code before the fix.
"""),
        # case 1
        ("""   **Status: open.** The conversion stands in `PICTURE_FS` ([sgramgl.js](../../frontend/web/sgramgl.js)) as
   `clamp(int(floor(idx + 0.5)), 0, 255)`. The GLSL ES 3.00 specification defines the conversion of a float to an
""", f"""   **Status: fixed** in `{h1}`. `PICTURE_FS` ([sgramgl.js](../../frontend/web/sgramgl.js)) clamps the floating
   index before the conversion, `int(clamp(floor(idx + 0.5), 0.0, 255.0))`, where the review found
   `clamp(int(floor(idx + 0.5)), 0, 255)`. The GLSL ES 3.00 specification defines the conversion of a float to an
"""),
        ("""   so the clamp after it cannot be relied on. The index exceeds""",
         """   so that a clamp after the conversion cannot be relied on. The index exceeds"""),
        ("""   back end saturates the conversion, and other back ends need not. Clamping the floating index before the
   conversion, `int(clamp(floor(idx + 0.5), 0.0, 255.0))`, removes the dependence.
""", """   back end saturates the conversion, and other back ends need not. The clamp before the conversion removes the
   dependence. The spectrogram's render check holds the case on the graphics processor and with the software
   renderer (`--disable-gpu`): with every kept row a tone of 0 dBFS at bin 500 over a floor of −120 dBFS and Top at
   $10^{-9}$ FS, 99.9 % of the picture's pixels take the palette's last colour and none its first. The software
   renderer saturates the conversion as well, so that the check passed on the code before the fix too; it guards a
   back end that does not.
"""),
        # case 2
        ("""   **Status: open.** Confirmed in a headless Edge
""", f"""   **Status: fixed** in `{h2}`. The fault was confirmed in a headless Edge
"""),
        ("""   `loseContext()`, the browser fires `webglcontextlost` at the retired canvas in a later task, and the listener
   that `SgramGl.area` added to that canvas calls the page's `lost` callback whether or not the area is still in
   use:""", """   `loseContext()`, the browser fires `webglcontextlost` at the retired canvas in a later task, and the listener
   that `SgramGl.area` added to that canvas called the page's `lost` callback whether or not the area was still in
   use:"""),
        ("""   switch between Automatic and WebGL therefore ends in 2D until the next change of a display setting. The fix
   ignores the event in a disposed area, with a flag that `dispose()` sets and the listener tests.
""", """   switch between Automatic and WebGL therefore ended in 2D until the next change of a display setting. The fix
   ignores the event in a disposed area: `SgramGl.area` keeps a flag that `dispose()` sets before it loses the
   context, and the listener calls the page's `lost` callback only while the flag is clear. Both render checks hold
   the case, the spectrogram's with a switch from Automatic to WebGL and back, the waterfall's with one from WebGL to
   Automatic, each renderer read 300 ms after its switch; on the code before the fix both found 2D, with
   `sgGl.failed` set on the main page, and with the fix WebGL draws after every switch (`gl-any`, then `gl-gpu`).
"""),
        # case 3
        ("""   **Status: open.** Confirmed in the code. `drawSpectrogram` takes `c = P.ctx` and the inner rectangle before it
   calls `sgPrepare`, which replaces the tiles at once (`sgGlApply`, then `Plot.useGl`) when `gl.fits(F, sg.cap)`
   fails; the 2D blit then goes to the retired recorder, whose `drawImage` does nothing. The redraw that `sgGlApply`
   requests comes at the next animation frame, since the scheduler keeps requests made during a draw for the next
   frame ([display.js](../../frontend/web/display.js), `scheduler`), so one frame shows no picture. It takes a
   picture wider, or a history longer, than the largest texture the graphics processor allows. The fix draws again
   when `sgPrepare` has changed the renderer: `if (P.ctx !== c) return drawSpectrogram();` after the call.
""", f"""   **Status: fixed** in `{h3}`. `drawSpectrogram` ([app.js](../../frontend/web/app.js)) takes `c = P.ctx` and the
   inner rectangle before it calls `sgPrepare`, which replaces the tiles at once (`sgGlApply`, then `Plot.useGl`)
   when `gl.fits(F, sg.cap)` fails, so that the 2D blit went to the retired recorder, whose `drawImage` does nothing.
   The redraw that `sgGlApply` requests comes at the next animation frame, since the scheduler keeps requests made
   during a draw for the next frame ([display.js](../../frontend/web/display.js), `scheduler`), so one frame showed
   no picture. It takes a picture wider, or a history longer, than the largest texture the graphics processor allows.
   The fix draws again when `sgPrepare` has changed the renderer, `if (P.ctx !== c) return drawSpectrogram();` after
   the call; the second draw's `sgPrepare` finds the key that the first one's left after the switch, so that no row
   is reduced twice. The spectrogram's render check holds the case: with WebGL drawing the steady rows, the area's
   `fits()` made false and the key cleared, one call of `drawSpectrogram`, and the picture read back from the plot
   area's context before any frame. On the code before the fix the picture held 3 colours, the backdrop and the
   grid's lines, the colour bar's being the only `drawImage` of a 2D context in the draw
   ([case3_probe.py](scripts_archive/webgl_review/case3_probe.py)); with the fix it holds 396, the steady rows'
   slope. One run on the code before the fix passed, with 491 colours: the code allows that only if the draw began
   with `sgGl.mode` null, as a context loss leaves it until `sgGlApply` runs in a task of its own, so that the draw
   went over to 2D before it took its context. The check therefore requires the draw to begin with WebGL's recorder
   as the plot area's context, and chooses WebGL from 2D before it, a switch that retires no WebGL area.

   The 3D waterfall window meets a ring larger than WebGL's textures in `glFill`, which calls `glFail`: the switch to
   2D comes in the next task, and the draw that found the ring too large returns without slices, so that one frame
   shows the plot area empty before the 2D drawing follows ([waterfall.js](../../frontend/web/waterfall.js),
   `drawGl`). It takes more columns or kept slices than the context's `MAX_TEXTURE_SIZE`. Starting the draw again in
   2D at once, as the main page does, would remove that frame; it is open for the user's decision.
"""),
        # case 4
        ("""   **Status: open.** Confirmed in the code: `glAdd` ([waterfall.js](../../frontend/web/waterfall.js)) returns
   without a push when the rows' key differs from `glState.key` and leaves that key as it was, so that a return to
   the old settings before the next draw finds it equal in `glFill`, which keeps the ring without the rows skipped.
   It takes two changes of the setting within one frame interval, which a low frame-rate limit lengthens. The fix
   clears `glState.key` when `glAdd` skips a push, so that the next draw fills the ring again.
""", f"""   **Status: fixed** in `{h4}`. `glAdd` ([waterfall.js](../../frontend/web/waterfall.js)) returned without a push
   when the rows' key differed from `glState.key` and left that key as it was, so that a return to the old settings
   before the next draw found it equal in `glFill`, which kept the ring without the rows skipped. It takes two changes
   of the setting within one frame interval, which a low frame-rate limit lengthens. The fix clears `glState.key`
   when `glAdd` skips a push, as `addSlices` clears it for the rows that come while the window is hidden
   ([framework plan](framework_plan.md) §156.18), so that the next draw fills the ring again. The waterfall's render
   check holds the case: with the window drawing by WebGL, the frequency axis switched without a frame, a batch of
   rows handed at once to the window's own handling of its message (`takeRows`), and the axis switched back before
   the next draw. On the code before the fix the key stood after the skipped batch, the next draw made no ring and
   pushed nothing, and the ring lacked the newest slice; with the fix the key is cleared, the next draw makes the
   ring once, and its last push holds the newest slice's 613 levels and its break flag, equal to that slice reduced
   apart.
"""),
        # the checks' status
        ("""the spectrogram, waterfall and tile render checks, run unchanged. The render checks' cases for the review's other
findings are open, as are the four correctness cases.
""", f"""the spectrogram, waterfall and tile render checks, run unchanged. The spectrogram's and the waterfall's render checks
hold the four correctness cases, each case's status giving its check; at `{h4}` the 32 page checks in Node and the
spectrogram (24 checks), waterfall WebGL (40) and waterfall (22) render checks pass. The render checks' cases for
the review's other findings are open.
"""),
    ]


def main():
    path, hashes = sys.argv[1], sys.argv[2:6]
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    for a, b in pairs(*(h[:8] for h in hashes)):
        if t.count(a) != 1:
            sys.exit(f"{path}: not once ({t.count(a)}): {a[:70]}")
        t = t.replace(a, b)
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("edited", path)


if __name__ == "__main__":
    main()
