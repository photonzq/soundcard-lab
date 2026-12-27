### 159.26 The user's choice of Section 159.25: Android a platform of its own with its own mode words, and AAudio's default devices listed as accepting exclusive mode, as built

The user approved the two changes suggested in Section 159.25. This subsection records how they were built and
checked; they have not yet run on the phone, which the app's own test was using.

**Android named as a platform of its own.** The gateway names the platform `android` in the state when it is built for
Android (`gw_core.cpp`; "windows" and "linux" as before elsewhere), and `main_check` expects the name of the build it
runs in. The interface notes give the third value and a new Section 27.6, the pages on Android.

- The Settings dialog (`settings.js`) words its Mode lists for Android from a table of its own beside Linux's. The
  input's list offers "Shared, raw", "Shared" and "Exclusive", the one set of names of ui_audit.md (MAIN-19), with
  Android's meaning in their titles: Shared, raw takes Android's unprocessed input, Shared its processed one (for voice
  recognition), and Exclusive AAudio's low-latency path, which Android may open shared instead. The output's list
  offers "Shared", through Android's mixer, and "Exclusive". Section 159.25 called the second input mode "shared
  processed"; on the page it keeps the name "Shared", as on Windows, and the title says that Android processes it.
- On Android the raw choice stays shown and offered, as on Windows, exclusive mode is offered at all times in both
  directions, since AAudio grants it or falls back to shared mode only when a stream opens, and a mode is sent without
  a device, as on Windows, so that the device in use stays.
- The main page's Input panel (`app.js`) speaks of Android's processing where it speaks of Windows' on Windows: "Mode:
  Shared, raw. Android's processing is bypassed.", "Mode: Shared. Android processes this input; the device also offers
  Shared, raw." and "Mode: Exclusive. Android does not process the input.", the exclusive line of the same length as
  Windows', which fills the panel's line. The lines about Windows' effects are left out, since Android lists none.

**AAudio's default devices listed as accepting exclusive mode.** `audio_exclusive_formats` in the AAudio backend, a
stand-in of step 1 that returned −1, now returns one entry whose rate, channels and format are unknown (0). The
engine's list then gives AAudio's default devices `exclusive` true with no exclusive rates, so that the rate list
shows only the stream's own rate; AAudio gives the format only when a stream opens.

**The checks.** `page_logic_check.js` gained eleven checks of the Android words, choices, requests and lines, beside
those of Linux and Windows, which stay as they were; run with Node on the computer, all passed. Built for Android on
the Linux test computer without a warning, the gateway's check programs included, `main_check` with its Android branch
among them. On Linux the same tree passes all its checks, the 11 engine diagnostics, the 43 gateway check programs and
the 32 page checks, `page_logic_check` with its Android checks among them, and the files it recompiled gave no
warning.

**Built from HEAD and the change alone.** The app's session had uncommitted work of its own in the same worktree, so
the trees for the builds were sent with `sync_files_linux.sh`: HEAD, with only the change's files taken from the
worktree, through a temporary index, as `sync_tree_linux.sh` does for the whole worktree.

**Not yet run on the phone.** At the user's word, the app's session built its test APK with these files as they stood
in the worktree, so that the user's test of the app shows them too: the dialog's lists and the Input panel, a reopen in
each of the three input modes, and a reopen from shared back to exclusive mode. Their results are still to come.
