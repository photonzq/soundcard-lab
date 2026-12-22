**The FRA page's Align delay note** (`fra-align-help`). It was one paragraph of 1728 characters with 16 equations. It
now has three heads: the burst and the search, the quality (the correlation, its scatter against noise, the weakest path
found), and the delay kept (what it is, how a run uses it, the line, when to align again). The facts and all 16
equations are the same; the engine's option `--pilot-search-s` is kept on one line by a span that does not wrap, so that
a copied option stays as typed. Its text is 583 px tall and scrolls; nothing runs past its width. `fra_page_check.js` and
`info_icons_check.js` pass.
