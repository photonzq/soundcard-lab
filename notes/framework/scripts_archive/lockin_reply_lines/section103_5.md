### 103.5 The statistics bubble said that outputs taken while settling count

The strip chart's information bubble (`#li-stats-help` in `frontend/web/lockin.html`) said "The outputs taken while the
filter settles count." Only settled outputs enter the statistics, and for a ratio only those whose divisor has settled
too (`engine/src/lockin.cpp`, the statistics' push; impedance_plan.md, Section 9.4, the user's choice; interfaces.md,
Sections 8.4 and 16.3), and the table shows "-" while a demodulator settles (`showStats` in `frontend/web/lockin.js`).
The bubble now says so: "Only settled outputs count, and for a ratio only those whose divisor has settled too: the
table shows a dash while the demodulator settles, and its statistics start at the settled point." The sentence was
found while the manual's Chapter 8 was written. `scripts_archive/frontend_edits/info_tips_texts_lockin.py`, which wrote
the bubble before, keeps the old sentence as it ran.
