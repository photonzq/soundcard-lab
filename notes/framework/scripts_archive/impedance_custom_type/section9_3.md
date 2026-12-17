### 9.3 The Sweep panel's messages take room only while they show

Under the Sweep panel's progress bar, the progress line ("Measuring the open: 16 of 31 steps.") was followed by two
reserved message lines. The panel's reply kept two lines even when empty, and the device's other settings kept one line
by its visibility (ui_audit.md, IMP-3 and IMP-15). The user asked that this zone not be kept, since the messages may
move the layout here. Both lines are now hidden while empty. When they show, they take as many lines as their whole
text needs, without cutting it, and the Save buttons and the Snapshot line below move down with them. The progress line
keeps its one line, so that the bar, the progress and the Save buttons stand where they did whenever nothing is said.
The other panels' reply lines (the calibration panel's, the sets', the spot's) and each step's three lines keep their
room as before.

**What was checked.**

- **The page.** `frontend/checks/impedance_page_check.js` checks the Sweep panel's reply when it is shown: it is not
  cut, it grows with its text (class `imp-msg-grow`), and a reply that is not shown leaves the line hidden. The device's
  other settings line is checked shown and hidden. The two checks that held the old reserved lines were changed with
  the behaviour, and all page checks pass.
- **By eye.** `scripts_archive/impedance_custom_type/render_sweep_messages.py` renders the panel in headless Edge, idle,
  measuring with no message, and measuring with a refusal of three lines and a warning of two. The messages wrap whole
  and push the Save buttons down, and without them the buttons stand directly under the progress line.
