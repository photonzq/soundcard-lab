### 152.4 Why the grid inside the plot area is drawn at every frame

The user asked whether it would not be more efficient to leave the axes alone while their scale stays. For what can
stay, it already is so: under `keepAxes` the tick labels, the units and the margins' backdrop are painted only when
what they hold changes (interfaces.md, Section 9.9). The grid lines and the frame lie in the plot area, whose pixels
every frame paints again, since the traces move: the old trace is gone only once the plot area is painted over, and
the grid under it with it. The grid must then come back, in one of three ways.

- **Stroked again, as now.** About twenty lines one CSS pixel wide and the frame, a small part of the 0.45 ms a frame
  of the axes alone under `keepAxes` (performance_review.md, "Plot areas that stay put, and painting only the plot
  area", a 1200 by 400 pixel plot in a headless Edge without a GPU), most of which is the fill of the plot area.
- **Copied from a picture of the grid kept aside.** One `drawImage` of the plot area's size reads and writes every
  pixel of it, as much as the fill, and would replace the fill and the strokes together: no cheaper than the strokes
  it saves, which touch a few thousand pixels.
- **On a canvas of its own under a clear canvas for the traces.** The grid would not be drawn again at all, but the
  trace canvas would be cleared at every frame and the browser would blend the two canvases at every frame. In a
  headless Edge compositing on the processor at 2 device pixels to a CSS pixel, a canvas of the plot's size laid over
  a streaming plot raised all of Edge from 86.9 % to 140.3 % of a core, its GPU process from 11.8 % to 41.8 %
  (Section 151.2, Table 358); on a graphics processor the blend would cost little.

So the grid is stroked again. What went wrong in Section 152 was not that it is drawn again but where: part of a line
fell outside the pixels the next frame paints over, and a translucent stroke drawn there again darkens.
