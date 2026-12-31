### 181.5 The user's choices: one 3D drawing setting, a Projection list, a worktree

The user answered the three questions of 181.4 with the recommended case of each.

- **S1, one setting for every 3D view.** Settings' "3D waterfall drawing" becomes "3D drawing" (Automatic, 2D canvas,
  WebGL). It keeps its key `wf`, so that the choice already made stays, and it chooses the drawing of the 3D waterfall
  window and of the FRA page's decay views alike. The texts that name the setting follow: Settings' own, the
  waterfall window's information bubbles and its message line, and the manual.
- **P1, the perspective view in the decay pop-up.** The pop-up's form gains a list "Projection" (Oblique,
  Perspective), and the gimbal button and Reset view stand beside the plot, as in the waterfall window. The camera is
  kept by the browser under a key of the pop-up's own. Where the 2D canvas draws, Perspective is drawn oblique and the
  message line says so. In the perspective view the cursor reads nothing, since it finds the slice through the oblique
  view's geometry; the pop-up's information bubble says so.
- **W1, a worktree on the local disk.** The module and the two pages are built on a branch of their own in a worktree
  on this computer's local disk and merged into main when their checks pass. The as-built notes follow as 181.6.
