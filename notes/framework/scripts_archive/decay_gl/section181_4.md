### 181.4 The user's choice: way (b), with the 2D drawing in the module too

The user chose way (b), the glue moved into a module of its own, and suggested that the drawing without WebGL go into
the same module and be shared as well. This subsection reads what the 2D drawing is in each page today, sets the two
places it can live side by side (Figures 533 and 534), lays out the module as designed (Table 414) and gives the three
questions left for the user.

**The 2D drawing is one picture, written twice.** `wf3d.js`'s `stack()` keeps a stack's picture in two canvases. Its
repaint draws every slice back to front (design A of Section 80.3), and its add moves the picture as many steps toward
the front as slices came and draws the new ones behind what is there (design B). The decay views and the zoom spectrum
window's 3D view take it. The 3D waterfall window does not: it keeps a picture of its own (`pic`, `spare`, `picKey`)
with its own repaint, the same lines as the stack's from before the stack was shared, and it calls `Wf3d.shift` and
`Wf3d.drawBehind` for its new slices as the stack's add does. Around the picture, each of the three pages then does the
same four things in the same order: it draws the picture again when the picture's key changes, lays the floor in the
plot area, copies the plot area's part of the picture in with smoothing off, and draws the labels into the plot area
and the margins.

**The 2D drawing can stay in the pages or go into the module.**

- *In the pages* (Figure 533): the module draws by WebGL alone. Each page keeps its 2D drawing, decides at each frame
  which of the two draws, and draws in 2D again after WebGL fails. The 3D waterfall window keeps its copy of the
  picture.
- *In the module* (Figure 534), as the user suggested: the page describes the stack once a frame (its geometry, columns,
  scale, look, slices and labels) and the module draws it by WebGL or in 2D. The 2D drawing is `Wf3d.stack` for every
  page, so the waterfall window's copy goes, and the choice, the fallback after a failure of WebGL, the floor and the
  labels' routing are in one place.

![Figure 533](figures/framework_decay_gl_split_gl.png)

*Figure 533. The 2D drawing left in the pages: the shared module draws by WebGL alone, and each 3D view keeps its own
2D picture, floor and labels and chooses between the two at each frame; the 3D waterfall window's copy of the picture
stays. Drawing: `scripts_archive/decay_gl/fig_decay_gl_split.py`.*

![Figure 534](figures/framework_decay_gl_split_both.png)

*Figure 534. The 2D drawing in the module, as the user suggested: the page describes its stack once a frame, and the
module draws it by WebGL or as `wf3d.js`'s picture, with the floor and the labels; the 3D waterfall window's 2D drawing
moves into the module too, and its checks run again. Drawing: `scripts_archive/decay_gl/fig_decay_gl_split.py`.*

The module takes the 2D drawing too, as in Figure 534. A page then makes one call a frame whichever drawing serves it.
The waterfall window's copy of the picture goes, and the waterfall window's checks, which compare its WebGL drawing
with its 2D drawing (`wf_gl_render_check.py`), then check the same 2D picture that the decay views and later the zoom
spectrum's 3D view take. The cost is that the waterfall window's 2D drawing moves as well, so its 2D checks
(`waterfall_page_check.js`, `waterfall_render_check.py`) must pass again besides those of the WebGL drawing. The zoom
spectrum window's 3D view is not moved in this change; it can follow later with little more than its own call. The
one frame drawn empty when the ring is larger than WebGL's textures, which the WebGL drawing's review left open for
the user's decision (`webgl_drawing_review.md`, case 3), stays as it is; in the module it could later be settled for
every view at once.

**The module as designed.** It is a file of its own, `wf3dview.js`, loaded after `wf3d.js`, `sgramgl.js` and
`wf3dgl.js`. `Wf3dView.create(plot, options)` makes the view of one plot. The options are the display setting that
chooses between WebGL and 2D, the view's name for the console, the page's request for a frame, and for the perspective
view the browser's key for the camera and the view's controls (its list of views, the gimbal button and Reset view).
At each frame the page calls the view's draw with the frame's description: the geometry (`Wf3d.geometry`), the columns
and, for the perspective view, the columns at the plot area's width, the scale, the look, the slices in the order of
their places from the back, the ring's capacity, a number that changes when the slices are replaced as a whole, the
labels the page draws into a context the view gives it, and for the perspective view its box height, the ticks of its
depth (the slices' ages, or the decay views' delays) and the level scale's unit. Between frames a page that streams
(the waterfall window) hands the view its new slices, and any page can have everything drawn again at the next frame.
Table 414 gives where each part lives before and after the change.

*Table 414. Where each part of the 3D drawing lives today and with the shared module (`wf3dview.js`), for the 3D
waterfall window (`waterfall.js`), the decay views (`fra_decay.js`) and the zoom spectrum window's 3D view
(`zoomspectrum.js`, not moved in this change).*

| Part | Today | With the module |
|---|---|---|
| The choice between WebGL and 2D, from a display setting, and the fallback after a failure of WebGL | `waterfall.js` alone (`glApply`, `glFail`) | `wf3dview.js`, for every view |
| The WebGL renderer's life and its ring of slices | `waterfall.js` (`glRenderer`, `glFill`, `glAdd`) | `wf3dview.js` |
| The 2D picture | `wf3d.js`'s `stack()` for the decay views and the zoom spectrum, and a copy of its lines in `waterfall.js` | `wf3d.js`'s `stack()` for every view, through `wf3dview.js`; the copy goes |
| The floor, the picture copied into the plot area, and where the labels go | each page | `wf3dview.js` |
| Labels as page text over a plot area that WebGL draws | `waterfall.js` (`labelAdd`, `labelContext`), its style in `waterfall.html` | `wf3dview.js`, the style in `style.css` |
| The perspective view: the camera and its controls, the floor's grid and ticks, the labels at their projected places | `waterfall.js` | `wf3dview.js`, the page giving its depth's ticks |
| The slices themselves: kept, thinned, their columns and the text of their labels | each page | each page |

**What the decay views take from it.** The pop-up's plot gets its WebGL area when the pop-up opens and gives it back
when the pop-up closes, so that a closed pop-up holds no WebGL context. Its thinning of the slices (Section 122.8)
stays, and the WebGL ring is filled again only when the reply or the thinning changes. Its labels, the level scale and
the delays at the slices' right ends, go through the view as the waterfall window's do, so that WebGL draws no 2D
canvas over the picture. Its cursor maps the pointer to a slice through the oblique view's geometry, which the 2D
drawing and WebGL share.

**Three questions for the user.**

1. *The setting that chooses the decay views' drawing.* Today Settings has "3D waterfall drawing" (Automatic, 2D
   canvas, WebGL), kept by the browser as `wf` for every page of the gateway; the FRA page's Settings shows it already.
   - S1: one setting for every 3D view. The list is renamed "3D drawing", keeps its key `wf` so that the choice made
     stays, and its text names the 3D waterfall window and the decay views. One choice holds for both, which suits a
     computer whose graphics processor serves one as well as the other.
   - S2: a setting of the decay views' own, "Decay views drawing", kept as a new key. The two can then differ, at the
     price of one more line in Settings and a second choice to make where WebGL misbehaves.
2. *The perspective view in the decay pop-up.* The pop-up's own list named View already chooses the kind of decay
   view, so the projection needs another name.
   - P1: a list "Projection" (Oblique, Perspective) in the pop-up's form, and the gimbal button and Reset view beside
     the plot, as the waterfall window has them; the camera kept by the browser under a key of the pop-up's own. Where
     the 2D canvas draws, Perspective is drawn oblique and the message line says so. In the perspective view the
     cursor reads nothing, since it finds the slice through the oblique view's geometry.
   - P2: the oblique view alone, by WebGL or in 2D, and the pop-up's controls as they are; the perspective view can be
     added later without changing the module.
3. *Where the change is built.*
   - W1: in a worktree on this computer's local disk, on a branch of its own, merged into main when its checks pass,
     as the Hr estimator was built. The Drive checkout keeps working pages meanwhile, for the other sessions' checks
     and for a gateway that serves the checkout's own pages.
   - W2: on main in the Drive checkout, a commit at each step through a temporary index, as the Time response was
     built. Until the last step, the checkout's `waterfall.js` and `fra_decay.js` would be part way through the change.
