**A check that read a bubble's text.** The rewrite of `mt-help` was committed with `meters_page_check.js` failing two
checks, a mistake of the command that ran the checks and the commit in one go: the check looks for phrases in the
Meters page's bubbles ("The readings marked (fit)", "A Note panel names", "Gate (dBFS)", "Four-stroke engine"), and its
stand-in for the browser gives an element's own text only, where a browser's `textContent` holds the text of all the
element holds. The phrases now sit in the bubble's items, so the check takes the text of the element and of all
inside it (`allText`), as a browser does; the phrases are unchanged and all its checks pass. From here the checks run
first and the commit only after they pass.
