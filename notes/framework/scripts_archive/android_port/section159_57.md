### 159.57 The app's permissions checked: each is asked for as Android requires, and a refused microphone stops Start with a message that is wrong once Android stops asking

The user asked whether starting a web server on Android needs a privilege, whether the app asks for its permissions
correctly, and whether a refused microphone is handled gracefully, with an error message. The manifest
(`android/AndroidManifest.xml`), the Start path of `MainActivity.java` (`startPressed`, `onRequestPermissionsResult`,
`startPrograms`) and `EngineService.goForeground` were read against Android's pages.

**What each permission needs and what the app does.**

- *The gateway's server.* Opening any socket, a listening one included, needs `INTERNET`, an install-time permission
  that the user is never asked for; ports below 1024 are for system processes, and the gateway's 8765 is above them.
  The manifest declares `INTERNET`. Accepting connections from other devices needs nothing more while the APK targets
  API 36: the local network permission of Android 17 (`ACCESS_LOCAL_NETWORK`, section "Android 17 Enforcement" of
  [AD27]) is implied by `INTERNET` below API 37, and the page says not to declare it there; the manifest does not.
  Section 159.35 records what moving to API 37 requires.
- *The microphone.* `RECORD_AUDIO` is a runtime permission. Start checks it with `checkSelfPermission` and, when it is
  not granted, asks with `requestPermissions` before anything starts; only a grant leads to `startPrograms`.
- *The engine's foreground service.* The manifest declares `FOREGROUND_SERVICE`, the types `microphone|mediaPlayback`
  on `EngineService` and the types' own permissions `FOREGROUND_SERVICE_MICROPHONE` and
  `FOREGROUND_SERVICE_MEDIA_PLAYBACK`, which Android's page on the service types requires from API 34, with
  `RECORD_AUDIO` granted as the microphone type's runtime prerequisite and none for playback (sections "Microphone"
  and "Media", <https://developer.android.com/develop/background-work/services/fgs/service-types>). A service that
  needs a while-in-use permission such as the microphone must be started "while your app has a visible activity"
  (section "Restrictions on starting foreground services that need while-in-use permissions",
  <https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start>); the app starts it only
  from the Start button, with the activity on screen, and `goForeground` catches the `SecurityException` Android
  throws otherwise, says so in the console and stops the service.
- *The notification.* `POST_NOTIFICATIONS` is asked for once from API 33 (Section 159.55); a refusal leaves the
  engine running without its notification in the drawer.
- *The mDNS announcement* goes through `NsdManager` (Section 159.35), for which the app holds no further permission
  below API 37.

So every permission is declared, the two runtime ones are asked for before they are needed, and the foreground service
is started where Android allows it.

**A refused microphone.** The refusal is handled gracefully: nothing is started, no service runs half-way, the states
stay "not started", and the console below the controls shows "app: The engine needs the microphone; Start asks for it
again." The second half is wrong after a second refusal. Android then treats the refusal as permanent and "the user
will no longer see the system permissions dialog" when the app asks again (section "Handle permission denial",
<https://developer.android.com/training/permissions/requesting>): Start calls `requestPermissions`, the answer comes
back refused at once with no question shown, and the same line promises a question that never comes. The user is left
with no hint that the microphone can only be allowed in Android's settings for the app (Apps, the app, Permissions,
Microphone). A dialog closed without an answer (Back) gives the same refused result. The page offers no reliable way
to tell a permanent refusal from such a dismissal: it does not say what `shouldShowRequestPermissionRationale` returns
after repeated refusals, and it advises against linking to the system settings "in an effort to convince the user to
change their decision" (code comment in section "Request permissions"). For a test, a permanent refusal shows as the
flag `USER_FIXED` in the permission's state (section "Inspect denial status when testing and debugging").

**The cases for the user.**

- *P1, the message alone.* After a refusal the console says what is true in every case: "The engine needs the
  microphone. Press Start to be asked again; if Android shows no question (it stops asking after two refusals), allow
  the microphone in Android's settings for this app: Apps, Soundcard Lab Engine, Permissions, Microphone." One line in
  `onRequestPermissionsResult`, no new API, no guess about why Android showed nothing.
- *P2, the message and a way to the settings.* As P1, and when Android showed no question (the answer came back
  refused with no dialog, which the app can only infer from the time it took), a button or link that opens the app's
  page in Android's settings (`Settings.ACTION_APPLICATION_DETAILS_SETTINGS`). It saves the user the path through
  the settings, at the price of the inference and of going against the page's advice.

Suggested: P1, since it is right whatever Android did and needs no inference; a user who pressed Start wants the
microphone, and the line names the one place where it can still be allowed. Nothing is changed yet.
