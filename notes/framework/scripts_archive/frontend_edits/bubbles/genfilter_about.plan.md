**The Generator filter dialog's About note** (`gf-about`). It was one string of 1467 characters of plain text in
`genfilter.js`. It is now a list of parts, as the Kinds note: an opening line, then five heads: how the filter is built,
the sources filtered exactly from the steady state (a tone, DC, the waves with harmonics, the periodic sources), the
sources filtered as a stream from rest, measurements and levels, and the buttons. The facts are the same. The tone's
formula keeps no-break spaces, and word joiners after its bars, because a line may break after a bar; it now stays on
one line. The bubble is 340 px wide, so its text, 598 px tall, scrolls. `bubble_commit.py` takes `--title` for the
commit's first line when a bubble built in a script goes in through `--fix`. `genfilter_page_check.js`,
`generator_page_check.js` and `info_icons_check.js` pass.
