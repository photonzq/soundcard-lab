### 181.6 The shared 3D view as built

The shared module holds both drawings of a stack of slices, as 181.4 designed it and with the user's answers of 181.5,
and the 3D waterfall window and the FRA page's decay views draw through it. It was built on a branch of its own in a
worktree on the local disk (W1), in two steps: the module with the waterfall window moved onto it, then the decay
views.

**The module, `wf3dview.js` (522 lines).** `Wf3dView.create(plot, options)` gives the view of one plot. The options
are the display setting that chooses (`wf`, Settings' 3D drawing), the view's name for the console, the page's request
for a frame, the control that asks for the perspective view, the browser's key for the camera, the gimbal button,
Reset view and Angle, and whether a WebGL area is wanted at first. At each frame the page calls `begin()`, `draw()`
with the frame's description and `end()`; between frames a stream hands its new slices to `add()`, `repaint()` has the
2D picture drawn again at the next frame, `invalidate()` the WebGL ring and the picture both, and `setActive()` takes
or gives back the WebGL area. The frame's description is the one 181.4 lists: the geometry, the columns and the columns
at the plot area's width, the scale, the look, the slices with the back slice first, the ring's capacity, a number
that changes when the slices are replaced as a whole, the page's labels drawn into a context the view gives, and for
the perspective view the box's height, the level scale's unit and the depth's ticks. The view holds the choice between
WebGL and 2D with its fallback (one pair of probe answers for the page), the renderer and its ring, the 2D picture
(`Wf3d.stack`, its repaint and its add), the floor, where the labels go, the labels as page text, and the perspective
view with its ticks, edges, segments and labels, its camera and the gimbal's handling. Its code is the 3D waterfall
window's: what that code read from the window's controls comes in the frame's description and the view's options, and
nothing in the drawing changed.

**The 3D waterfall window.** `waterfall.js` goes from 1189 lines to 785. It keeps its rows and the slices it keeps,
the drops it reports, its ranges and side panel, and the slices' times, which it gives the view as the labels of the
oblique view and as the perspective view's depth; it describes the stack once a frame (`frameOf`) and hands the view
its new slices. Its own copy of the 2D picture's lines goes, so that the window's 2D drawing is `Wf3d.stack`'s, as the
decay views' and the zoom spectrum's already were. The label style moves from `waterfall.html` to `style.css`, and
Settings' list is named 3D drawing, its key `wf` kept, the waterfall window's message line and information bubbles
naming it so.

**The decay views.** `fra_decay.js` takes the view with no WebGL area at first: the pop-up's opening takes one, as
Settings' 3D drawing chooses, and its closing gives it back, whichever way it closes. A list Projection (Oblique,
Perspective) joins the form, kept by the browser, and Reset view and the gimbal button stand above the plot's right
end; the camera is kept under `scm-decay-camera`. The perspective view's depth is the drawn slices' delays, from the
peak at the back, stepped as the oblique view's delay labels are. Where the 2D canvas draws, Perspective is drawn
oblique and the message line says so; the cursor reads in the oblique view only. The slices drawn are made again only
when the reply or the thinning changes, so that the WebGL ring is filled again only then, and the column map keeps two
counts, the oblique view's and the plot area's width. `fra.html` loads `sgramgl.js`, `wf3dgl.js` and `wf3dview.js`.
Interfaces.md, Sections 9.14, 13.10 and 35.4, and the manual's Chapter 9 say the same.

**The checks.** The waterfall window's checks reach what moved through the window's view (`wfView`;
`scripts_archive/decay_gl/adapt_waterfall_checks.py`), and they check what they checked before:

- `waterfall_page_check.js` passes its 192 checks, as main did before the change.
- `waterfall_render_check.py` passes: the picture moved for new slices matches a full repaint, the largest difference
  5, 6 and 7 of 255 in its three comparisons and no pixel above 8. In this run a slice added by the shift took 0.80 ms
  and a full repaint of 151 slices 23.53 ms.
- `wf_gl_render_check.py` passes with the graphics processor and with the software renderer, the perspective view, the
  camera, a lost context and correctness cases 2 and 4 of the WebGL drawing's review among its checks.
- `wf_capture_check.py`, `sgram_gl_render_check.py` and `settings_check.js` pass, and so does `fra_page_check.js`.
- `fra_decay_render_check.py` passes, its form's counts taking Projection and with new checks of the drawing. Drawn on
  the processor, Automatic draws in 2D, Perspective is drawn oblique and said so, and the cursor still reads. With
  WebGL chosen, the software renderer draws 111 289 pixels of slices, the delays inside the plot area are page text,
  and the cursor reads in the oblique view. The perspective view enables the gimbal and Reset view, draws 32 098
  pixels and puts its three units among its labels, and the cursor reads nothing there. A drag of 100 px with the
  gimbal on turns the camera from 30° to 70°, kept under the pop-up's own key while the waterfall's stays unset, and
  Reset view brings back the start. Closing the pop-up gives back the WebGL area and opening it takes the area again.

The screenshots of the decay views drawn by WebGL, oblique and in perspective, were looked at: the oblique view drawn
by WebGL looks as the 2D drawing does, and the perspective view stands as the 3D waterfall window's.

**What stays as it was.** The zoom spectrum window's 3D view still draws on the processor with `wf3d.js`; it can take
the view later with its own frame's description. The one frame drawn without slices when the ring is larger than
WebGL's textures (`webgl_drawing_review.md`, case 3, open for the user's decision) is now the module's, for both views
alike.
