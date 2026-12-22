**The imported coefficients' Form note** (`f-co-about` on the Filters page, and the same note on each Coefficients
block of the Generator's filter dialog). `coeffparse.js` builds it for both from one string, 1307 characters of plain
text, to which each caller adds its limits sentence (1459 characters on the Filters page). It is now a list of parts,
built by the module's `infoIcon`, which takes such a list as `genfilter.js`'s does: an opening line on the design rate,
then heads for the three forms (second-order sections, zeros, poles and gain, FIR taps), the gain, reading the numbers
(separators, what is skipped, Load file…, what is shown when text cannot be read), and the limits, where the pole
outside the unit circle comes first and the caller's sentence follows as the last item. The facts are the same. The
section's expression keeps no-break spaces and breaks only after its "/"; "0.5 - 0.2i" keeps a word joiner after its
minus, which stays a typed hyphen-minus so that a copied example reads as typed; the Filters page's limits sentence in
`filters.js` keeps "high‑pass" and "low‑pass" on one line. On the Filters page the bubble is 340 px wide, so its text,
622 px tall, scrolls. `coeffparse_check.js`, `filters_page_check.js`, `generator_page_check.js`,
`genfilter_page_check.js` and `info_icons_check.js` pass.
