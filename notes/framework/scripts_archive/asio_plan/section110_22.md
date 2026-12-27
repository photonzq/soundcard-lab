### 110.22 Builds without ASIO ask for no logo file, and the Margin bubble speaks of ASIO only where a driver is listed

The pages carried two pieces of ASIO into every build, although only a Windows engine built with ASIO, on a computer
with an ASIO driver, can use either. The user asked whether the request for the logo's missing file could be avoided,
and that the ASIO text in the information bubbles be hidden where it does not apply.

The Settings dialog named Steinberg's ASIO Compatible logo in its image's `src` attribute. The logo stays hidden while
the device lists hold no ASIO driver (Section 110.19), but a browser obtains an image as soon as its element exists,
shown or not. The HTML Standard has the user agent update an image's data "whenever that element is created or has
experienced relevant mutations" (WHATWG, HTML Living Standard, Section 4.8.4.3.1 "When to obtain images",
https://html.spec.whatwg.org/multipage/images.html#when-to-obtain-images), and no step of Section 4.8.4.3.5 "Updating
the image data" (#updating-the-image-data) looks at whether the element is rendered; only an image marked
`loading="lazy"` waits for the viewport (its step 28). Every page that built the dialog therefore asked the gateway for
`/static/asio-compatible-logo.png`. A package whose engine offers no ASIO driver leaves that file out (the top
`CMakeLists.txt`, Section 110.19), and so does the Android app (`android/build_apk.sh` on the branch android-port). The
Linux package, the Android app and a Windows package built without ASIO therefore answered 404 Not Found
(`http_send_file` in `gateway/src/server.cpp` finds no file), which the browser lists in its console as a failed
request. The page showed nothing of it, since the image was hidden.

The generator page's Margin bubble, in the pass-through part of the source dialog, ends with two sentences on how an
ASIO stream leaves the margin out of the offset (Section 160.5). They apply only where an ASIO driver can be chosen.

The logo's file is now named in the image's `data-src`, and the dialog's update copies it into `src` the first time
the lists hold an ASIO driver, right before it shows the logo (`frontend/web/settings.js`). An image with neither
`src` nor `srcset` is set to broken without a request and without an error event (Section 4.8.4.3.5, step 11), so a
build without ASIO never asks for the file, and a Windows build with ASIO asks for it once, when the logo first shows.
The dialog's own ASIO bubble, the information icon beside the logo, needed no change: it lies in the same hidden span
as the logo.

The Margin bubble's two sentences now sit in a span of their own, `d-pmargin-asio`, hidden in the markup
(`frontend/web/generator.html`). At every state message `showAsioTexts` (`frontend/web/generator.js`) shows the span
only while the state's device lists hold an ASIO driver, a device whose `backend` is `asio`, or the output runs on one;
that is the rule by which the Settings dialog shows the logo. On Linux and on Android the lists never hold a driver,
so the bubble ends with the ramps. On Windows the sentences show wherever the engine offers a driver, whether or not
the streams run on it, since they tell what choosing the driver would change. The other ASIO words in the pages
already showed only on a stream on a driver: the ASIO entry of the Mode lists, the tooltips of the Rate and Buffer
lists (Section 110.20) and the mode named in the stream lines of the main page and the generator page. After this
change no ASIO text shows on Linux or on Android.

`frontend/checks/page_logic_check.js` now also gives an element the `src` of its markup, which a browser would fetch,
and checks that the logo has no address while the lists hold no driver and the address
`/static/asio-compatible-logo.png` once they hold one (2 new checks). `frontend/checks/generator_page_check.js` checks
that the markup keeps the two sentences in their hidden span and holds no other ASIO text, and that the span stays
hidden without a device list and with system devices only, shows with a driver in the lists and with the output on a
driver while the lists are empty, and hides again when the driver goes (7 new checks). Both files pass on main and on
the branch android-port, which took the same edits. Run against the pages as they were, the first new check of
`page_logic_check.js` and all seven of `generator_page_check.js` fail.
