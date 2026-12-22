**The Impedance page's fixture note** (`imp-fixture-help`). It was one paragraph of 1814 characters with 23 equations.
It now opens with the reference resistor and the stimulus and has three heads: wiring, the measured impedance (the
ratio, the compensation, the uncorrected impedance), and Input U2's type. The facts and all 23 equations are the same.
Its text is 581 px tall and scrolls; nothing runs past its width. `bubble_tool.py` now also keeps ohms, farads, henries
and the other units the notes use with their numbers. `impedance_page_check.js` and `info_icons_check.js` pass.
