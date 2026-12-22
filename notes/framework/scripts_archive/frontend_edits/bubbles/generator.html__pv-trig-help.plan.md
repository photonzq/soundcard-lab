**The generator preview's trigger note** (`pv-trig-help`). It was one paragraph of 1439 characters of plain text. It
now has four heads: free running and the edge, the phase of a tone or a source (where 0 degrees falls for each wave, and
which rows the list offers), the phase of a modulator, and what happens when the phase is gone. The facts are the same;
"alias‑free" keeps its hyphen on one line. The bubble is 340 px wide, so its text, 566 px tall, scrolls.
`generator_page_check.js` read the bubble up to its first `</span>`, which is now the first head's; it now reads up to
the `</span>` that closes the bubble, counting the spans opened inside it. That check and `info_icons_check.js` pass.
