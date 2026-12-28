## 171. The pages in Safari: Safari 17 or later runs every function, though the copy of a plot's picture may be refused

The user asked whether the pages work in the major browsers: Firefox and the browsers built on Chromium are known to,
and the question was Safari. This section is a static reading of `frontend/web`, its 51 scripts and 22 pages and
stylesheets, against MDN's browser compatibility data; nothing was run in Safari, which needs a Mac. The answer is that
Safari 17 or later runs every function of the pages, and every Mac on macOS 12 Monterey or newer can install such a
Safari. Two things there may still differ from Chrome and Firefox: Safari may refuse the copy of a plot's picture to
the clipboard, and it may delete the FRA page's history after a week without a visit. A few things look slightly
different, and below Safari 17 the pages lose functions step by step. What follows: the features that set the floor
(171.1), what Safari before 17 loses (171.2), what still differs in Safari 17 and later (171.3), what differs on a Mac
in any browser (171.4), and how to try WebKit without a Mac, with the choices this leaves (171.5). Nothing is built.

### 171.1 The newest features the pages use set the floor at Safari 17

The scripts, pages and stylesheets were searched for each web feature that browsers added after about 2019: in
JavaScript the newer built-in methods and syntax, the newer DOM and canvas methods, the popover and dialog elements,
WebGL2, the streams and the clipboard; in CSS the newer selectors, functions, at-rules and properties. For each feature
found, `scripts_archive/safari_compat/bcd_versions.py` reads the first version of Safari, Chrome and Firefox that has it
from MDN's browser-compat-data, the data behind MDN's compatibility tables, as it stood on 27 December 2026
(github.com/mdn/browser-compat-data, its `main` branch). Safari on iOS and iPadOS has the same version for every feature
here. Table 396 lists the features, newest first, with what the pages lose where one is missing; Figure 495 places each
on the release date of its first Safari.

Every function of the pages works from Safari 17, released on 18 September 2023. The newest feature without a fallback
is the popover API (Safari 17), which shows the information bubbles and the picture's menu. The newest of all,
`Element.checkVisibility()` with its options (Safari 17.4), has one: `shown()` in `capture.js` reads the computed style
where the method is missing. Everything newer than Safari 17 in Table 396 is CSS that changes only the look. On the
same features the floor is Chrome 114 (or an Edge of the same version) and Firefox 125, Firefox 127 for the copy of a
picture.

Apple's release notes name the macOS versions each Safari runs on. Safari 17 and 17.6 are "available for" macOS
Sonoma, Ventura and Monterey; Safari 18.6 for macOS 15, Sonoma and Ventura; Safari 26 for macOS 26, Sequoia and Sonoma;
Safari 27 for macOS 27, 26 and Sequoia; and Safari 16.6 for macOS 11 Big Sur, Monterey and Ventura
(developer.apple.com, "Safari 16.6 Release Notes", "Safari 17 Release Notes", "Safari 17.6 Release Notes", "Safari 18.6
Release Notes", "Safari 26 Release Notes", "Safari 27 Release Notes"). So macOS 12 Monterey or newer reaches Safari 17
or later, while Big Sur stops at Safari 16.6, below the floor. macOS 14 Sonoma stops at Safari 26, before the 27.3 of
the first two rows of Table 396.

*Table 396. The web features the pages use that came to Safari after 2019, newest first: where the pages use them, the
first version of Safari (macOS, iOS and iPadOS alike), Chrome and Firefox that has each, and what the pages lose where
one is missing. From MDN's browser-compat-data as of 27 December 2026.*

| Feature | Where the pages use it | Safari | Chrome | Firefox | Where it is missing |
|---|---|---|---|---|---|
| `user-select` without the `-webkit-` prefix | `style.css` (a dialog's title bar, the splitters while dragged), `impedance.css` (a summary) | 27.3 | 54 | 69 | A double-click can select the bar's or the summary's text; the splitters stop selection in their own `pointerdown` |
| `@font-face` metric overrides (`ascent-override`, `descent-override`, `line-gap-override`) | `style.css`, the shipped text font Selawik ("SCM Text") | 27.3 | 87 | 89 | Selawik's own ascent and descent: the text sits about 0.3 px higher in its line (171.3, Eq. (567)) |
| `accent-color`, fully | `style.css` (the body's controls) | 26.2 (partly from 15.4) | 93 | 92 | Some controls keep the system's accent colour |
| `scrollbar-gutter` | `style.css` (a side panel of 320 px that scrolls) | 18.2 | 94 | 97 | No gutter is kept; macOS overlays its scroll bars by default, so nothing moves |
| `Element.checkVisibility()` with `visibilityProperty` | `capture.js` (`shown()`, the picture's bar) | 17.4 | 121 | 122 | The script's own fallback, `getComputedStyle` |
| Popover API (`popover`, `showPopover()`, `:popover-open`) | `header.js` (the information bubbles), `capture.js` (the picture's menu), `fra.js`, and the bubbles that six scripts make | 17 | 114 | 125 | The bubbles become hover text (`header.js`, `inputcontrols.js`); `matches(":popover-open")` throws, so the picture's menu does not open and `fra.js`'s `showUnitsNote` fails when it clears its note |
| `@font-face` `size-adjust` | `style.css` (Selawik's semibold) | 17 | 92 | 92 | The semibold is 1.7 % wider than Segoe UI's |
| `DecompressionStream("deflate")` | `app.js` (`inflatePicture`) | 16.4 | 80 | 113 | The scope's persistence picture and the X–Y window's picture, which the gateway deflates, are not shown |
| `color-mix()` | `style.css`, `fra.css`, `generator.css` (the primary buttons' tint, every button's shade under the pointer and while pressed, selected rows) | 16.2 | 111 | 113 | The primary buttons lose their tint, and every button turns transparent under the pointer |
| Container queries (`container-type`, `@container`) | `index.css` (a narrow plot's heading) | 16 | 105 | 110 | A narrow plot's scales stay on the title's row |
| `overscroll-behavior` | `style.css` (a long bubble) | 16, partly | 144 (partly from 63) | 150 (partly from 59) | A bubble's scrolling can pass on to the page |
| `Array.prototype.at()`, `Object.hasOwn()` | `calibration.js`, `fra.js`, `impedance.js`, `units.js`, `meters.js` (about a dozen calls) | 15.4 | 92, 93 | 90, 92 | A `TypeError` where a call is reached |
| `<dialog>`'s `show()` | Ten scripts (the knob, the FFT settings, the filters, the modulation, the fit, the decay, the input controls and others) | 15.4 | 37 | 98 | The settings dialogs do not open |
| `BroadcastChannel` | `app.js`, `zoomspectrum.js` | 15.4 | 54 | 38 | Both test for it: the zoom window gets no cursor from the spectrum |
| `:has()`, `:focus-visible`, `contain` | `style.css`, `lockin.css` | 15.4 | 105, 86, 52 | 121, 85, 69 | The Start buttons are not kept in view, a hidden field's knob button stays, the Lock-in recorder's heading does not wrap |
| WebGL2 | `sgramgl.js`, `wf3dgl.js` | 15 | 56 | 51 | The 2D drawing, as the display settings' Automatic chooses |
| `Blob.prototype.stream()` | `app.js` (`inflatePicture`) | 14.1 | 76 | 69 | As `DecompressionStream` |
| `gap` in flex layout, `inset` | Throughout the stylesheets | 14.1 | 84, 87 | 63, 66 | Crowded rows; the bubbles and the picture's menu misplaced |
| `??=` and `\|\|=` | 15 scripts, `plot.js` and `header.js` among them | 14 | 85 | 79 | Those scripts do not parse, so no page runs |
| `navigator.clipboard.write()` with `ClipboardItem` | `capture.js` (Copy picture) | 13.1 | 76 (a promise as the value from 98) | 127 | The menu hides Copy picture (`canCopy()`) |

![Figure 495](figures/framework_safari_features.png)

*Figure 495. Each web feature of Table 396 at the release date of the first Safari that has it, marked by what the pages
lose where it is missing. From Safari 17 every function works; the five features newer than Safari 17 change only how
the pages look, or have a fallback in the script. Safari 27.3 is the current release. From MDN's browser-compat-data as
of 27 December 2026.*

### 171.2 Before Safari 17 the pages lose functions step by step

In Safari 16.4 to 16.6, the Safari that macOS 11 Big Sur keeps, the pages run, and the popover API is the one thing
missing. The information bubbles fall back to hover text, which `header.js` sets where `showPopover` is missing, and
the right-click on a plot takes no picture, since `capture.js` asks `matches(":popover-open")` first, a selector that
Safari 16 rejects with a `SyntaxError`. From Safari 16.3 down, the scope's persistence and the X–Y window show no
picture, since the gateway deflates them when it is built with zlib-ng (`picture_deflate`) and the page cannot inflate
them. From Safari 16.1 down, the primary buttons lose their tint and the buttons their shade under the pointer. From
Safari 15.3 down, the settings dialogs do not open and the calls of `at()` and `hasOwn()` throw where they are reached.
Before Safari 14 the scripts with `??=` do not parse, and no page runs. Safari 17 is therefore the practical floor, and
nothing in the pages needs to be rewritten for older Safari.

### 171.3 In Safari 17 and later, the picture's copy may be refused and the stored history deleted

*The copy of a plot's picture.* `act("copy")` in `capture.js` first waits for the PNG (`toPng`, the canvas's `toBlob`)
and only then calls `navigator.clipboard.write`. WebKit's description of the API says that "the request to write to the
clipboard must be triggered during a user gesture", which a click or a touch handler gives, and that a call outside one
is rejected at once (webkit.org/blog/10855, "Async Clipboard API", 2020, Security and Privacy). Whether Safari still
counts the click once `toBlob` has called back was not checked. If it does not, the menu shows "Not done:" with Safari's
`NotAllowedError`, and Save picture and Save to the data folder still work. Whether Chrome and Firefox accept the write
after the wait was not checked either: `capture_check.py` tests only that Copy picture is offered. The W3C Clipboard API
defines a `ClipboardItem`'s value as a promise, `typedef Promise<(DOMString or Blob)> ClipboardItemData`
(w3c.github.io/clipboard-apis, the `ClipboardItem` interface). So the write can be started inside the click itself, with
the PNG's promise as the value, `navigator.clipboard.write([new ClipboardItem({"image/png": toPng(pic.canvas)})])`,
while the PNG is made. Chrome takes a promise of a `Blob` there from version 98 and Firefox from 127 (MDN's data),
Safari from 13.1 (WebKit's post). Copy picture is offered only in a secure context: `http://localhost` and the addresses
`127.0.0.0/8` are secure contexts (MDN, "Secure contexts", potentially trustworthy origins), and the address of another
computer over plain HTTP is not, in any browser, so Copy picture is hidden there.

*The pages' stored data.* The FRA page's history lives in the browser's IndexedDB (`scm-fra-history`, `fra_history.js`),
and the pages' settings in its `localStorage` (keys starting `scm-ui:`). WebKit's tracking prevention deletes "all of a
website's script-writable storage after seven days of Safari use without user interaction on the site", IndexedDB and
`localStorage` included (webkit.org/blog/10218, "Full Third-Party Cookie Blocking and More", 2020, "7-Day Cap on All
Script-Writeable Storage"). The post does not say whether a page from `localhost` or from a computer's address on the
local network counts as such a site, and it was not checked. If it does, a week of Safari use without opening the
pages empties the FRA history and resets the pages' settings. Chrome and Firefox keep both until the user clears them
or the disk runs short. Measurements saved as files are not touched.

*The text font's place in its line.* Without the metric overrides, before Safari 27.3, Selawik keeps its own ascent
and descent, 2027 and 431 units of 2048, where the overrides give it Segoe UI's, 2210 and 514 (`style.css`, the
comment above `--sans`). In a line of height $L$ set by the page, the browser shares the room left over by a font of
size $s$, with ascent $a$ and descent $d$ in em, equally above and below the glyphs, so the baseline sits

$$
y_b = \frac{L - (a + d)\,s}{2} + a\,s = \frac{L}{2} + \frac{(a - d)\,s}{2} \tag{567}
$$

below the line's top. The body's text has $s = 14$ px in a line of $L = 20$ px (`style.css`, `body`). With Selawik's
own $a = 2027/2048 = 0.98975$ and $d = 431/2048 = 0.21045$, Eq. (567) gives
$y_b = 10 + (0.98975 - 0.21045) \times 14/2 = 15.455$ px; with the overrides, $a = 2210/2048 = 1.07910$ and
$d = 514/2048 = 0.25098$, $y_b = 10 + (1.07910 - 0.25098) \times 14/2 = 15.797$ px. Safari before 27.3 draws the text
$0.34$ px higher in its line. The body sets the line's height and the controls inherit it (`font: inherit`), so the
lines keep their height and only the glyphs move.

*The fixed-width font.* The numbers, the tables' number cells and the plots' text use "Cascadia Mono", Consolas, then
the browser's `monospace` (`--mono` in `style.css`, `FONT` in `plot.js` and `lockin.js`). A Mac has neither of the
first two, and WebKit's `monospace` on Apple's systems is Courier (`FixedFontFamily`, `"PLATFORM(COCOA)": "Courier"`,
in WebKit's `Source/WTF/Scripts/Preferences/UnifiedWebPreferences.yaml`). The fixed-width boxes are sized in `ch`
(`fw` in `plot.js`), so they follow the font, and the digits keep their places; Courier is only thinner than
Consolas. Chrome and Firefox on a Mac have defaults of their own, not read here.

*The look.* The text font and the icons are the shipped Selawik and "SCM Icons" where the Windows fonts are missing,
so they look on a Mac as they do on Linux. The other rows of Table 396 newer than Safari 17 change little: under the
partial `overscroll-behavior` a long bubble's scrolling can pass on to the page, and a `summary` keeps WebKit's own
marker, since Safari does not take `display: list-item` for it, which `impedance.css`'s `list-style-position` needs.

### 171.4 A Mac differs from Windows in any browser: focus on a click, the trackpad's scrolling and the Tab key

*Focus on a click.* MDN says of a clicked `<button>` that most browsers give it focus, but "Safari does not, by
design" (MDN, the `<button>` element, "Clicking and focus"). Several pages keep a control the user is working on from
being overwritten by the gateway's next state by testing `document.activeElement`, for example the channel checkboxes
in `fra.js` (line 413) and the compensation switch in `calibration.js` (line 768). For text fields, which take focus
on a click in every browser, nothing changes. For a checkbox clicked in Safari the guard may not hold, if Safari does
not focus it either; MDN's note names buttons only, and this was not checked. A state that arrives between the click
and the gateway's answer would then show the old setting for one state period.

*The trackpad's scrolling.* The 3D waterfall's zoom changes by a factor of 1.1 for each `wheel` event
(`waterfall.js`, lines 759 to 762), and a knob's digit steps once for each event (`knob.js`, lines 265 to 270); both use
only the sign of `deltaY`. A mouse wheel sends one event per notch, but a trackpad sends dozens of small ones in one
swipe, so the 3D view zooms by a large factor and a digit runs through many steps. This holds for a Mac's trackpad and
a Windows laptop's precision touchpad alike, in any browser.

*Right-click, Command and the keyboard.* On a Mac a right-click is a two-finger click, or a click with Control, and
both send `contextmenu`, so the picture's menu opens as on Windows. A click with Command on the Zoom link opens it as a
link, since `openZoom` in `app.js` lets a click with `metaKey` pass. The pages use only Escape and Enter as keys, so no
shortcut needs a Command form. Safari's Tab key moves only between fields unless "Press Tab to highlight each item" is
on in Safari's advanced settings, or Option is held with Tab, so the information icons and the buttons are not reached
by Tab by default.

*The pop-up windows.* The 3D waterfall, the X–Y view, the zoom spectrum, the filters, the FRA and the sweeps open
their windows with `window.open` inside the click's handler, before any wait, which Safari's pop-up blocker allows.

### 171.5 WebKit can be tried without a Mac, and the choices this leaves

Three ways to try the pages in WebKit, none of them run here:

- *Playwright's WebKit.* The Python package `playwright` installs a WebKit build for Windows and Linux
  (`python -m playwright install webkit`), which a script drives as the checks now drive headless Edge. It is WebKit's
  engine with Windows's or Linux's fonts, not Safari: it would show Table 396's script features and the clipboard
  copy's promise form, but not Safari's tracking prevention.
- *GNOME Web* (Epiphany) on the Linux box, on WebKitGTK; which Safari it resembles depends on its WebKitGTK version.
- *A Mac*, the only way to see Safari's clipboard rule, its storage cap and macOS's fonts as a user would.

The choices are the user's:

- *S1, the floor stated.* Write "Safari 17 or later, Chrome or Edge 114 or later, Firefox 125 or later (127 for Copy
  picture)" into `frontend/README.md`, or leave it unstated.
- *S2, the copy of a picture.* Start the clipboard's write in the click, with the PNG's promise as the item's value
  (a few lines in `capture.js`), which Safari, Chrome and Firefox all take; or leave it as it is until a Safari shows
  the refusal.
- *S3, `-webkit-user-select: none`* beside the four `user-select: none`, for Safari before 27.3, which macOS 14 Sonoma
  keeps; or leave it.
- *S4, a Mac font for the numbers.* `ui-monospace` (Safari's SF Mono) and Menlo before `monospace` in `--mono` and the
  canvases' `FONT`, which changes nothing on Windows and Linux; or Courier as now.
- *S5, the trackpad.* Step the 3D zoom and the knob's digits by the scrolled distance (`deltaY` with its `deltaMode`)
  rather than by the event; or leave it.
- *S6, a WebKit run in the checks* through Playwright; or none.
- *S7, the FRA history under Safari's storage cap.* A line in the README for Safari's users, or nothing.
