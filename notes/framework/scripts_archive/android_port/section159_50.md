### 159.50 The Settings dialog's line "Low latency in shared mode" was squeezed beside the device lists, and stands under them now

The user reported that on Android the checkbox "Low latency in shared mode" (Section 159.40) and its text were too
squeezed in the Settings dialog. The line, `<p id="lowlat-line">`, stood inside `.settings-audio`, which `style.css`
lays out as a flex row (`display: flex; align-items: center`) to set the ASIO Compatible logo beside the grid of device
lists; the line became a second flex item beside the grid, as narrow as the room left at the grid's right. A render of
the dialog's markup with the pages' own `style.css`, by headless Edge, showed it beside the grid at a width of 900 px
and pushed out of view to the right at 412 px, a phone's width.

**The fix (5d2c4003).** `frontend/web/settings.js` builds the line just after `.settings-audio` closes and before the
dialog's buttons, so that it stands on a line of its own under the device lists; its markup, its information icon and
its behaviour are unchanged, and the ASIO logo stays in the flex row beside the grid. `style.css` is unchanged. The
user looked at the result and found it right.

**The checks.** `page_logic_check.js` passes, its checks of the low-latency line among them. The same render after the
change shows the line under the device lists, above the buttons, at 900 px and at 412 px. The render at 412 px also
shows the dialog wider than the screen, from the grid's fixed column of 340 px (`.settings-audio .settings-form`),
before the change as after it; that is not part of this fix.
