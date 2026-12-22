**The first two rewrites built again with the later line-break rules.** `fra-ir-help` and `cross-help` were rewritten
before `bubble_tool.py` joined a number and its unit, and a number's digit groups, by no-break spaces, and an
equation and its ordinal's suffix by a no-break hyphen. Their sources, applied again with their base commits, change
nothing but those characters: 12 no-break spaces and 5 no-break hyphens in `fra-ir-help` (so "0.1 s", "524 288
samples", "10 ms" and the "k‑th" harmonics no longer break), 5 no-break spaces in `cross-help`. The text, the equations
and the sizes are otherwise as committed. `fra_page_check.js`, `page_logic_check.js`, `header_check.js` and
`info_icons_check.js` pass. With this, all 34 bubbles of Table 314 are rewritten.
