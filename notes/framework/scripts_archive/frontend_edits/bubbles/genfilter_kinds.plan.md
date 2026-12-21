**The Generator filter dialog's Kinds note** (`gf-kinds`). `genfilter.js` builds its notes from plain strings through
`textContent`, so that they could hold no heads; its `infoIcon` now also takes a list of parts, `[kind, text]`, each built
as a span of class `info-head`, `info-text` or `info-item` through `textContent`, an item with its bullet
(`scripts_archive/frontend_edits/genfilter_kinds_note.py`). The Kinds note, one paragraph of plain text before, is such
a list with one head for each kind of filter (High-pass and Low-pass, the cookbook sections, Graphic equaliser, FIR from
a response, Coefficients (imported)) and one for the limits; the facts are the same, and a number and its unit are
joined by a no-break space in the strings. The bubble is 340 px wide, so its text, 678 px tall, scrolls.
`genfilter_page_check.js`, `generator_page_check.js` and `info_icons_check.js` pass.
