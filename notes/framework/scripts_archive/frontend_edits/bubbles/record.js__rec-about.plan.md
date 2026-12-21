**The Record panel's note** (`rec-about`, written by `record.js` for every page that shows the panel). It was one
paragraph of plain text without equations. It now opens with what the panel always writes and has three heads: what
Record writes (the export, the start in the past, the folder and name), size, free space and the file system, and
recording on a trigger. The facts are the same; the file name's pattern is written with no-break hyphens. The bubble is
340 px wide, so its text, 822 px tall, scrolls. `record_page_check.js` looked for two phrases with a pattern that
allowed no tag between the bubble's start and the phrase; it now looks in the bubble's text with its tags left out, the
phrases unchanged. `record_page_check.js`, `files_page_check.js` and `info_icons_check.js` pass.
