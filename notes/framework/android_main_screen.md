# Android main screen and address sharing

Design note, 2026-12-29. The launcher icon and web favicon are in `564549a0`. The screen below is a
proposal for [MainActivity](../../android/src/scm/app/MainActivity.java). The layout, new controls and QR
sharing have not been implemented. The screen keeps the device's own theme, the user's choice of the review below.

## Address first

The phone can sit on the bench beside a USB interface while a computer runs the measurement pages.
At a glance the operator needs to see the address to type, whether the three programs are running and
what the last few console lines say. Keep one activity, two fixed Start and Stop buttons, and the console
in view. The [original one-screen design](scripts_archive/android_port/section159_7.md) and the
[large white address](scripts_archive/android_port/section159_address_block.md) already serve this use well.

![Proposed main screen before starting and while running](figures/android_main_screen.svg)

*Left, stopped. Right, running. The names and console lines are examples. Port 8765 was busy, so the
gateway opened 8766. The QR button shows the proposed optional sharing action. The drawing uses the device's dark
theme; colour marks only the programs' states.*

**Omit Open pages.** The measurement pages have dense controls and plots that are awkward on a small
touch-only screen. Make it easy to use the instrument from a computer or tablet. The existing ability to
open the address manually in a browser on the phone remains useful.

## Layout and behaviour

The drawing uses 384 dp of available width, excluding the system bars. Keep the native Android views
and the current build without Gradle. The following dimensions are starting points for a phone trial.

| Area, from the top | Proposed treatment |
| --- | --- |
| Title | One line of 18 sp text with a 26 dp scope icon. Use a single title bar. Avoid a second title under the system action bar. |
| Address | Large centred white host and port, with a small mDNS service name below when available. Keep this the most legible number on the screen. Reserve its place when stopped. |
| Sharing | **Copy URL** and, if implemented, **QR code**. Keep long press on each address as the direct copy shortcut. Until QR is implemented, use one compact copy action. |
| Status | Engine, Gateway and Recorder in three aligned columns. Use a short word with each indicator so the state remains clear without colour. |
| Operation | Equal-width Start and Stop buttons, 48 dp high. Keep each in its own position when disabled. Use Android's own buttons in the device's theme, with no colours of the app's own. |
| Network and port | Two editable fields while stopped. Show a compact locked summary of the active binding and port during operation, with a lock icon; a tap on the lock shows a short message that the engine must be stopped, and started again, to change them (the user's request). Retain the requested values for the next start. |
| Switches | Use the **same native switch** for Keep screen on and IPv6. Match the track, thumb, label size and spacing. Make the whole labelled area tappable. |
| Console | Give the remaining height to selectable monospaced output. Use a **30 dp visible header** with a 12 sp label and a small expand symbol. Set log output in 12–13 sp. A touch target can extend into the surrounding padding without covering selectable text. |

Use 16 dp side margins and 10–14 dp between groups. Draw no panels, backgrounds or rounded corners of
the app's own: the screen keeps the device's theme (`Theme.DeviceDefault`, dark), and thin dividers may
separate the groups. Keep the fine grid in the icon and leave the address background plain. The
numbers, buttons and console text take priority over decoration.

Keep the theme's own colours for the page, the settings, the console and the controls, and white for the address, which
the user asked for. Use colour only to mark states, from the pages' own dark theme (`frontend/web/style.css`,
`:root[data-theme="dark"]`), whose colours are made for dark backgrounds: its `--ok` green `#6CCB5F` for a program
running or listening and its `--error` red `#FF99A4` for the recording dot, and for the outline of a program stopped or
idle the labels' grey below. Every text, icon and line of the app's own takes one of three greys, the theme's own text
colours, the user's choice of no more than three once too many greys showed: the primary (`textColorPrimary`) for what
is read, the state words, the line of pages open, the values and the console; the secondary (`textColorSecondary`) for
what labels, the small labels, the line under the address, the outline mark, the lock and the console's icon; and the
tertiary (`textColorTertiary`) for what is inactive or only structure, "- Not running -", "- Stopping -", the unselected
addresses and the dividers. The large address stays white, the user's earlier choice, and the buttons, fields and
switches keep the theme's own drawing, their disabled look included. The project palette's muted green `#477A57` and red
`#9E403D`, tried first, were too dim on the dark theme (contrast about 2.6 and 2.1 to 1 on a `#303030` background), the
user's finding. The console's program tags (engine, gateway, app) stay in the theme's text colours. Preserve the actual
log text for selection and copying.

### State transitions and narrow screens

- **Before Start**, distinguish the address preview from a live endpoint. Keep “– Not running –” in
  the large block and disable sharing. If the port is invalid, explain the allowed range by the field.
- **During startup**, show Starting until the corresponding evidence arrives. An engine process can be
  alive before audio is flowing. Use Listening only after the gateway supplies the address for this run.
  Clear the previous address and announcement on restart. Report a failed gateway separately if the
  engine is still alive. Keep Stop available in that case.
- **While running**, lock the network, port and IPv6 choice. Keep screen on remains available. Preserve
  the [existing network rules](scripts_archive/android_port/section159_23.md). IPv6 is selectable for
  Every network and This phone only, and disabled and off for an individual IPv4 interface. A disabled
  switch must not overwrite the saved preference. Show the recorder's Ready, Recording and Starting
  states separately. Reserve a red dot with the word Recording for an active recording.
- **On Stop**, invalidate sharing as soon as shutdown begins. Retain the log and restore
  the saved settings. When the operator scrolls back, preserve that position until they return to the
  end. Expanding the console should preserve the same selection and history.
- **In landscape**, put the controls and address on the left and the console on the right where width
  permits. Keep the controls scrollable if the keyboard, larger text or several addresses consume the
  available height. Stack the switches on very narrow screens. Long IPv6 addresses may wrap at a
  sensible boundary once the existing 14 sp minimum is reached. Never truncate a port.

Defer a separate input/output summary until the engine can provide current route, rate, channels and
granted sharing mode reliably. The [AAudio review](android_aaudio_review.md) describes why a process
state and a selected device alone cannot establish those facts.

## Sharing a URL

Use the **same selected, current gateway URL** for display, long press, Copy URL and QR. Keep the
scheme and trailing slash in the copied and encoded strings. Display the shorter host and port.
For the right-hand example the result is `http://192.168.1.42:8766/`. Reconstructing the URL from the
saved port would send the operator to the wrong service.

Preserve one line per available endpoint and the preference for network addresses over loopback.
When several addresses are available, let the operator select the one to share. A label such as
“Every network” or a wildcard bind address is never a destination. For This phone only, copying the
local link is useful but a QR code for a second device is misleading. Hide that action. Also exclude
unscoped link-local IPv6 addresses that would require the receiving device to choose an interface.

Generate the code locally on demand, in a dismissible dialog. Show the full URL beneath it and make
the host and port easy to check. Dismiss or regenerate an open code if the selected address, port or
gateway run changes. A QR code gives the recipient the ordinary control URL and adds no authentication.
Keep the existing network exposure and warnings. No online QR service or camera permission is needed.

### Library or a small encoder?

**Prefer Nayuki's Java QR Code generator.** [The project](https://www.nayuki.io/page/qr-code-generator-library)
provides an MIT-licensed encoder with only standard-library dependencies. If adopted, pin a release,
carry the encoding sources and licence, and include the notice in the
[Android licence bundle](../../packaging/web_licenses.cmake). The
[APK script](../../android/build_apk.sh) already compiles Java sources with `javac` and D8.
The [Java API](https://github.com/nayuki/QR-Code-generator/blob/master/java/src/main/java/io/nayuki/qrcodegen/QrCode.java)
can encode the full URL with `QrCode.encodeText(url, QrCode.Ecc.MEDIUM)`. Draw the resulting
`size` × `size` modules with `getModule(x, y)` onto an Android bitmap. The sample desktop image
export code is unnecessary.

[ZXing Core](https://github.com/zxing/zxing) is a reasonable Apache-2.0 alternative.
Its [QRCodeWriter](https://github.com/zxing/zxing/blob/master/core/src/main/java/com/google/zxing/qrcode/QRCodeWriter.java)
returns a bit matrix. It is attractive if the app later needs other barcode formats or a decoder.
For a single outbound URL, Nayuki has the narrower scope.

A hand-written encoder is feasible if the input is deliberately restricted. The byte counts illustrate
the cost of that restriction. A simple byte-mode encoder using error correction level M needs the
following capacities, from [DENSO WAVE's version table](https://www.qrcode.com/en/about/versionPage/versionPage1_10.html).

| HTTP URL in ASCII, including the final slash | Bytes | Smallest fitting version at M | Matrix | Byte capacity |
| --- | ---: | --- | --- | ---: |
| `http://192.168.1.42:8766/` | 25 | 2 | 25 × 25 | 26 |
| Four three-digit IPv4 octets and a five-digit port | 7 + 15 + 1 + 5 + 1 = 29 | 3 | 29 × 29 | 42 |
| Eight four-digit IPv6 groups, brackets and a five-digit port | 7 + 2 + 39 + 1 + 5 + 1 = 55 | 4 | 33 × 33 | 62 |

A fixed version 3-M would cover all plain IPv4 root links. Version 4-M would also cover the full
IPv6 example. Count encoded bytes explicitly if hostnames, scope identifiers or paths are added.
Never shorten an overlong URL to make it fit.

Fixing the version simplifies the tables. The implementation still needs byte framing, padding,
Reed–Solomon error correction, block ordering, the functional patterns, data placement, masking,
format bits and independent decode tests. That is substantial work for an occasional action.
**Write the Android drawing and dialog code locally and use a library for encoding.** No QR library
is included in this change.

Render black modules on an opaque white square in either theme. Keep the
[four-module quiet zone](https://www.qrcode.com/en/howto/code.html) on every side. For an available
width of `W` physical pixels and `N` modules, use `floor(W / (N + 8))` pixels per module, centre the
result and avoid antialiasing or fractional rescaling. For example, a 33-module code at 410 px has
10 px modules and 40 px of white border on each side. Verify decoded text on another device for the
examples above, a fallback port, two simultaneous addresses and a restart.

## Icon files and reproduction

The [grid](../../android/res/drawable/ic_scope_grid.xml) and
[trace with trigger dot](../../android/res/drawable/ic_scope_trace.xml) are the artwork for both
icons. The grid is light enough to recede at tab sizes. The trace fits the safe area of the
[Android adaptive icon](https://developer.android.com/develop/ui/compose/system/icon_design_adaptive).
The themed Android icon uses just the trace and dot. The notification keeps its existing microphone
symbol.

To regenerate [favicon.ico](../../frontend/web/favicon.ico), open
[make_favicon.html](scripts_archive/android_port/make_favicon.html) locally in a modern browser,
select both drawable XML files and save the result over `frontend/web/favicon.ico`. The page previews
the 16, 24, 32, 48, 64 and 128 px entries. The gateway serves the file at `/favicon.ico` on all
platforms. The Android build compiles `android/res` with AAPT2 and packages the same browser icon
with the measurement pages.

## Review before building

The proposal was read against the code on `android-port` (ede9b99d) and `main`, and the encoder it names was
fetched and read, before any of it is built. What the code already does, what the proposal still needs settled, and
the encoder's facts follow.

**Already in the code.** Several behaviours that the proposal asks for exist and need only be kept.

- The gateway tries the next port when one is busy, up to 16 (`port_tries`, `gateway/src/main.cpp`), and the app's
  large block and copy take the port from the gateway's own line, never from the saved port, so the right-hand example
  of 8766 is what the app would show today.
- The previous run's addresses and announced name are cleared when the gateway's run changes (`pageAddresses`,
  `announced` in `MainActivity.java`), and 127.0.0.1 is shown only where no other address exists (plan Section 159.42).
- The gateway lists no link-local IPv6 address (`gateway/src/net_addresses.cpp`, the scope test of the netlink list),
  so the exclusion asked for under "Sharing a URL" holds already.
- IPv6 is enabled for every network and this phone only, disabled and unticked for one interface, and a disabled
  tickbox writes no saved value (`followIpv6`, plan Section 159.37). It turns on, its default, whenever the choice
  changes to one that takes IPv6, rather than returning to the value saved before; the proposal's wording allows
  either, and the user chose the default on.
- The console keeps the reader's place when scrolled back and follows new lines only while at the end (`show`), and
  the recorder's state already reads ready, recording or starting (`recorderText`).

**To settle before building.**

1. *The look.* The proposal styles the screen: a charcoal page and settings panel from the pages' dark palette, 8 dp and
   5 to 6 dp corner radii, a blue Start and a red Stop, and coloured console tags. The app now draws Android's own views
   in the device's dark theme (`Theme.DeviceDefault`), restyled only where the user asked (the white address). The
   restrained alternative keeps the theme's own buttons, switches and backgrounds, and uses colour only to label states:
   the status indicators, the recording dot and the console tags. Which of the two is the user's choice. The user
   chose the native theme, and the sections above now say so; the console's tags stay in the theme's text colours,
   since the palette's colours are too dark for text on the dark theme.
2. *Which address is shared.* With several lines in the large block, the line to share has to be chosen. A tap on a
   line could select it, marked as selected, with Copy URL and QR acting on the selected line and the first network
   address selected at the start; the long press keeps copying its own line.
3. *Stopping.* The proposal invalidates sharing as soon as shutdown begins. The activity shows the addresses until the
   gateway's state says it has ended, which takes up to 5 s at Stop; a flag set when Stop is pressed, cleared when both
   programs have ended, would grey the sharing actions at once.
4. *The console's expand symbol.* What expanding does is not stated: the console taking the whole screen, with the
   address and the buttons hidden until it is collapsed again, is one reading.
5. *Landscape.* The activity handles rotation itself (`android:configChanges` holds orientation and screen size), so it
   is not recreated on a turn; a two-pane landscape layout needs the activity to rebuild or re-parent its views in
   `onConfigurationChanged`. The portrait screen can be built first and landscape after a phone trial.

**The encoder.** Project Nayuki's QR Code generator, release v1.8.0, is the latest tag (commit 720f62bd). Its Java
sources carry the MIT licence in each file's header, and the full text stands at the end of its Readme. The app needs
four of them, `QrCode.java`, `QrSegment.java`, `BitBuffer.java` and `DataTooLongException.java` (1322 lines), which use
only `java.util` and `java.nio.charset` and compile at Java 8, the level `build_apk.sh` uses; `module-info.java` needs
Java 9 and is left out, and `QrSegmentAdvanced.java` (kanji and optimal segmentation) is not needed. The branch after
the tag changes the Java code twice: a documentation word, and a simpler computation of the alignment patterns' spacing
that gives the same result, so the release suffices. `QrCode.encodeText(url, QrCode.Ecc.MEDIUM)` picks the smallest
version that fits and raises the error correction within it where room is left. The plan for the build: the four files
unchanged under `android/third_party/qrcodegen/`, with the licence text and a note of the release, the tag's commit and
the archive's SHA-256; `build_apk.sh` compiling that folder beside `android/src`; and the licence added to the
Android licences that `packaging/web_licenses.cmake` writes, with its entry in the pages' README. That is now
done: the four files are in `android/third_party/qrcodegen/` with their licence and provenance (its `README.md`),
`build_apk.sh` compiles them, and the APK's licences carry `QR-Code-generator-LICENSE.txt` with an entry that only the
Android copy of the README gets, since the packages carry `licenses/README.txt` unchanged.

## The first pass as built

`MainActivity.java` now builds the screen of this note in the device's own theme, in portrait. It was compiled and
packaged on the Linux test computer and read through; it has not run on a phone, so the dimensions above remain starting
points for the first trial. The review's open points were settled as recommended, and each can be changed.

- The title is Android's own title bar, with the launcher icon beside the app's name (`ActionBar.setIcon`); the build
  has no R class, so the icon is found by name.
- Under a small "WEB INTERFACE" label, the large block shows each address as before, white, from 34 sp down to 14 sp; a
  long IPv6 address may now take two lines, broken after its colons and never within the port (zero-width spaces in the
  shown text only). A tap on a line selects it for sharing, the others then shown fainter; the first address another
  device can open is selected at the start; a long press still copies its own line. While stopped the line below
  previews the address once started; while running it carries the announced name.
- Copy URL and QR code act on the selected address with its scheme and closing slash, enabled only while the gateway has
  given an address for this run and no Stop is under way; QR code is hidden for an address of this phone alone. The QR
  code opens in Android's own dialog, black modules on white with a four-module quiet zone, each module a whole number
  of pixels within 70 % of the screen's shorter side, drawn without scaling, and the full link beneath it; the dialog
  closes when the selected address, the gateway's run or the sharing changes.
- The three programs' states stand in three columns, a word after a mark: a filled dot in the pages' dark-theme green
  for running or listening, in its red for recording, and a grey outline for every other state. The engine reads
  Starting from Start until its state says running, for at most 15 s, then Running; the gateway reads Starting until it
  has given the pages' address for this run, then Listening, and Ended where it has returned while the engine runs; the
  recorder reads Idle, Starting, Ready or Recording. Under the gateway's state a small line gives the pages open while
  the gateway runs, "no page open", "1 page open" or "N pages open", the user's suggestion: the gateway writes "page
  connected (N open)" and "page disconnected (N open)" as a page comes or goes, each with the count itself, so the
  newest of those lines gives it and a line missed changes nothing for long. A page is a browser's tab or window of the
  pages, the phone's own browser included; programs that use the REST interface are not counted, and a page whose
  computer went away without closing it counts until the gateway's connection to it ends.
- Start and Stop share the width, 48 dp high, Android's own buttons. Stop greys the sharing at once and shows "-
  Stopping -" in the large block until both programs have ended (the review's point 3).
- The network and the port are fields while stopped and a locked summary in the same room while running, so nothing
  below moves: the chosen network and the port the gateway actually took, with Android's lock icon in the theme's grey
  (its secondary text colour, the user's choice), whose tap shows the message "To change the network or the port, stop
  the engine and start it again." (the user's request). A port outside 1024 to 65535 gets Android's error mark by the
  field.
- Keep screen on and IPv6 are Android's own switches, side by side; the IPv6 rule stays as built in Section 159.37 of
  the plan.
- The console has a 30 dp header with an icon in the same grey, the user's choice: four corner marks pointing outward,
  and inward once expanded, drawn for the app as vectors (`android/res/drawable/ic_console_expand.xml` and
  `ic_console_collapse.xml`) rather than taken from a font or an icon set, with a 48 dp wide touch target; Expand gives
  the console the whole screen below the title bar, its lines and place kept (the review's point 4). Its text is 12 sp.
- The controls above the console scroll in a view of their own, so none is out of reach where the screen is short; the
  two-pane landscape layout is not built (the review's point 5).

The checks: `javac` with every lint warning (`-Xlint:all`) gives none for the app's code and one for the encoder's
unchanged `DataTooLongException` (no `serialVersionUID`), which the build's own lint settings do not report;
`build_apk.sh` packaged the APK. Nothing was installed on a phone.
