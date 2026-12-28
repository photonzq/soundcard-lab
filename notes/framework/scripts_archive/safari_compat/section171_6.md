### 171.6 The user's choices S1 to S3, as built

The user chose S1 to S3 and left S4 to S7 open, since running on a Mac is not the program's main aim.

- *S1, the floor stated.* `frontend/README.md` has a section "Browsers" after its opening paragraph: the pages need
  Chrome or Edge 114 or later, Firefox 125 or later (127 for Copy picture), or Safari 17 or later, which every Mac on
  macOS 12 Monterey or newer can install. It adds that the checks run Microsoft Edge on Windows and Google Chrome or
  Chromium on Linux, and that Firefox and Safari are not checked.
- *S2, the copy started in the click.* `act` in `capture.js` now handles Copy picture before anything else: it calls
  `navigator.clipboard.write([new ClipboardItem({"image/png": toPng(pic.canvas)})])` before any wait, so that the
  write starts within the click, and the PNG is made while the write waits for it. The menu then says "Copied to the
  clipboard.", or "Not done:" with the browser's reason, as before. Save picture and Save to the data folder still
  make the PNG first. The Copy picture item of `interfaces.md`, Section 9.15, says so.
- *S3, the prefixed `user-select`.* `-webkit-user-select: none` stands before each of the four `user-select: none`:
  the floating dialog's title bar and the two splitters while dragged (`style.css`), and the Thiele–Small panel's
  summary (`impedance.css`). Chrome, Edge and Firefox take the prefixed form as the same property (MDN's
  browser-compat-data: Chrome from 1, Edge from 12, Firefox from 49), so nothing changes there.

`capture_check.py` gained a check of the copy itself, where before it checked only that Copy picture is offered. The
check clicks Copy picture with the mouse, as a user does, since a script's `click()` carries no gesture, with the
clipboard allowed (`Browser.grantPermissions`) and the page focused as a shown window is
(`Emulation.setFocusEmulationEnabled`); it then expects "Copied to the clipboard." in the menu and a PNG on the
clipboard, read back with `navigator.clipboard.read()`. In headless Edge the whole of `capture_check.py` passed, the
new check included, with a PNG of 20 335 bytes on the clipboard, the size of the file Save picture downloaded; the 34
Node checks of `frontend/checks` passed too. Nothing was run in Safari, so whether Safari now takes the copy is still
unchecked.
