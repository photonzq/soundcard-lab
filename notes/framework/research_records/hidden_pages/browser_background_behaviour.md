# What browsers do with a page nobody looks at, and the supported ways to keep one active

Research record for `framework_plan.md`, Section 186, read on 1 January 2027 from the sources listed at the end. The
text paraphrases its sources. Evidence tags: [doc] vendor documentation or a specification; [policy] an enterprise
policy's definition; [src] a browser's source code, which gives the code's defaults (field trials can change them);
[bug] an engineer's statement in a bug tracker or on a mailing list; [anecdotal] users' reports.

## Checked again at the sources

Seven claims were read again at their sources on the same day:

1. Chrome's freezing on Energy Saver (Chrome 133): conditions and exclusions as below. Confirmed; the page adds that
   the whole browsing context group is frozen together.
2. Edge's `SleepingTabsTimeout`: default 900 s, choices from 30 s to 12 h, the shorter of it and the energy saver's
   timeout. Confirmed (policy page updated 2026-10-07).
3. Edge 152 cut the default sleeping time from 2 h to 15 min. Confirmed (Edge blog, 2026-12-16).
4. Chrome on Android freezes background pages after 1 min instead of 5 from Chrome 139. Confirmed by the blink-dev
   PSA "Faster background freezing on Android" (2025-08-11); later replies say the change ramps up gradually on
   Android phones, not WebView.
5. Chromium's `AllowAggressiveThrottlingWithWebSocket` made an open WebSocket no exemption from aggressive throttling,
   on by default; Electron's patch restores the removed feature. Confirmed; the patch's comment says that aggressive
   throttling does not affect WebSocket event handlers.
6. WebKit stopped taking "near-suspended" assertions on iOS and macOS, so pages are suspended as soon as they go to
   the background (bug 270813, 2024-03-11, fixed 2024-03-20 for pages that change their title while in front).
   Confirmed.
7. Firefox's budget throttling: budget between +50 ms and -150 ms, regenerating at 10 ms a second, from 30 s on;
   pages with audio, WebSockets, WebRTC or IndexedDB exempt. Confirmed by MDN (2025-12-30), which does not say from
   what the 30 s count (the source counts from the document's load).

## Chrome on the desktop

- **Timers.** A timer in a background tab runs at most once a second (Chrome 11 on; since Chrome 88 the "throttling"
  level, timers checked and batched once a second) [doc]. Budget throttling (Chrome 57) starts after 10 s in the
  background; the budget refills at 0.01 s per second and a timer runs only while it is not negative [doc]; the
  source's initial budget is 1 s, its maximum 3 s [src]. Intensive wake-up throttling (Chrome 88) checks timers once
  a minute when the page has been hidden for more than 5 min, the timer's chain count is 5 or more, the page has been
  silent for at least 30 s (a silent track is no sound) and no WebRTC is in use [doc]; the policy
  `IntensiveWakeUpThrottlingEnabled` (Chrome 85 on) forces it on or off [policy].
- **WebSockets and timers.** Chrome's 2017 article and MDN still say that pages with WebSockets are spared budget
  throttling. Chromium enabled `AllowAggressiveThrottlingWithWebSocket` by default around June 2021 and later removed
  the feature; an open WebSocket now only keeps a page out of the back/forward cache [src/bug]. WebSocket messages run
  on a task queue that the timer rules do not slow, but that freezing holds [src].
- **Hidden.** A background tab, a minimized window, and on Windows a window fully covered by others, on another
  virtual desktop, or any window while the screen is locked (native window occlusion, policy
  `WindowOcclusionEnabled`, on by default from Chrome 90) [doc, policy].
- **Animation frames.** None for a hidden page [doc].
- **Freezing.** A frozen page runs no timers, fetch callbacks, or input, network and sensor handlers; tasks wait and
  run after it thaws [doc, Page Lifecycle API, updated 2026-10-16]. Chrome 133 freezes, while Energy Saver is on, a
  browsing context group whose pages have all been hidden and silent for more than 5 min and of which a same-origin
  part is CPU-intensive (about 10 % of background tabs by the intent; the source's threshold 5 % of a core). Excluded:
  audio or video conferencing (microphone, camera, screen capture, an RTCPeerConnection with an open data channel or a
  live track), external devices (WebUSB, Web Bluetooth, WebHID, Web Serial), a Web Lock or an IndexedDB connection
  that blocks work outside the group; an origin trial lets a site opt out [doc]. The source's reasons not to freeze
  also include a page visible or audible in the last 5 min, loading, notification permission, and a site on the
  keep-active list; none concerns WebSockets [src]. Energy Saver acts on battery when the battery is low, or when
  unplugged, by the help page [doc, policy]. The policy `BackgroundTabFreezingEnabled` (Chrome 155) describes freezing
  inactive background tabs by default, sparing audio and video, capture, WebRTC, Web Locks and keep-active sites
  [policy]; the source's feature behind it is off by default in code and keeps the 5 most recent tabs unfrozen [src].
- **Discarding (Memory Saver).** Moderate, Balanced or Maximum, with no times documented; a discarded tab reloads
  when chosen [doc]. The source discards a hidden tab after 6, 4 or 2 h in these modes, not counting sleep [src]; under
  memory pressure sooner. Spared: audio or video, screen sharing, notifications, downloads, filled forms, pinned tabs,
  USB or Bluetooth devices, the "Always keep these sites active" list [doc]; in the source also a window's active tab,
  sound in the last minute, picture-in-picture and installed app windows; no WebSocket rule [src].
- **A WebSocket.** Open and served while the page is throttled; nothing runs while it is frozen, and Chrome does not
  document closing it; a discarded page's document is gone, and the WebSocket standard closes its sockets with code
  1001 [doc].

## Edge on the desktop

- **Timers and animation frames** as Chrome; the same intensive-throttling policy [policy].
- **Sleeping tabs** (Edge's freezing): timers paused, memory reclaimed, the tab resumes without a reload [doc]. Default
  15 min since Edge 152 (900 s in the policy); choices 30 s, 5 min, 15 min, 30 min, 1 h, 2 h, 3 h, 6 h, 12 h; with
  energy saver on the shorter of this and its own timeout (5 min at maximum savings, else 30 min, or 15 min under
  6 GB of memory) [policy, doc]. Spared: a visible page, one sharing a browsing instance with another, intranet
  sites, DevTools, audio, screen, window, camera or microphone capture, casting, the keep-active list, WebUSB [doc];
  the 2020 FAQ also named Web Locks and IndexedDB transactions, which the current page omits.
- **Discarding.** A tab asleep in the background through three browsing sessions (`AutoDiscardSleepingTabsEnabled`,
  Edge 120, on by default) [policy].
- **Lists and policies.** "Always keep these sites active" (formerly "Never put these sites to sleep");
  `SleepingTabsEnabled`, `SleepingTabsTimeout`, `SleepingTabsBlockedForUrls` (also spares energy saver and
  discarding), `AutoDiscardSleepingTabsEnabled`, `WindowOcclusionEnabled` (Edge 89) [policy]. WebSockets: not
  mentioned.

## Firefox on the desktop

- **Timers.** At least 1 s in an inactive tab; no throttling for a tab with an audio context [doc, MDN setTimeout].
  Budget throttling from 30 s on: budget +50 ms to -150 ms, regenerating at 10 ms a second; not for pages with audio,
  WebSockets, WebRTC or IndexedDB [doc, MDN Page Visibility]. Source defaults: `dom.min_background_timeout_value`
  1000 ms, `dom.timeout.throttling_delay` 30000 ms from the document's load, `dom.timeout.enable_budget_timer_throttling`
  true; a running audio context, even silent, stops all throttling [src]. No once-a-minute mode.
- **Animation frames.** Throttled, not stopped: a hidden document's frames run once a second at first, then at
  intervals that double, until they stop once an interval would pass 600 s [src nsRefreshDriver.cpp].
- **Freezing.** None on the desktop; no freeze or resume events [doc, src].
- **Unloading.** Only when memory is low: Windows from Firefox 93, macOS from 95, off on Linux
  (`browser.tabs.unloadOnLowMemory`); a tab used in the last 10 min is kept; the shown tab, picture-in-picture, tabs
  with sound or WebRTC and private tabs are never unloaded [doc, bug, src]. Occlusion tracking on Windows since 98.
- **A WebSocket** stays open in a background tab and is exempt from the budget. Firefox for Android: a 15 min minimum
  timeout for inactive tabs, and tabs may be unloaded [doc].

## Safari

- **macOS.** Timers in hidden pages aligned to 1 s [src]. Apple documents nothing of hidden pages. WebKit suspends a
  page as soon as it goes to the background, unless it is audible (and for 10 s after), captures media, or changed its
  title while in front [bug 270813, src]. A silent page not visible for 8 min may be ended under memory pressure
  (Safari Technology Preview 28, 2017) [doc, src]. A covered window counts as hidden. No setting or policy.
- **iOS and iPadOS.** A page is hidden when the user switches tabs or apps or the screen goes off [doc]; suspended in
  the background as on macOS; closed WebSockets after sleep or backgrounding are reported [anecdotal].

## Chrome on Android

Timers as on the desktop. Background pages were frozen after 5 min (2018), after 1 min from Chrome 139 (2025), phones
only, not WebView, with Android 15's one-minute limit on background network access as the reason [bug]; the source
freezes 1 min after the page was hidden or last made sound, with no Web Lock or WebSocket rule [src]. The system may end
background renderer processes. `TabDiscardingExceptions` (Android 161) keeps the browser from discarding listed pages
[policy].

## The supported ways to keep a page active

1. **Screen Wake Lock** (`navigator.wakeLock.request("screen")`): keeps the screen from dimming, locking or going off
   while the page is visible; released when the document is hidden, and refused to a hidden document [doc, W3C
   Working Draft 2026-12-24]; the browser may refuse it in a power-saving mode. Chrome, Edge and Chrome on Android 84,
   Firefox 126, Safari 16.4 on macOS and iOS; in iOS home-screen web apps from 18.4 [doc]. Secure contexts only:
   http://localhost, 127.0.0.0/8, [::1] and *.localhost are secure; a plain-http LAN address is not [doc]. Overrides:
   Chrome's `chrome://flags/#unsafely-treat-insecure-origin-as-secure` or the command-line switch of that name; the
   policy `OverrideSecurityRestrictionsOnInsecureOrigin` in Chrome and Edge; Firefox's `dom.securecontext.allowlist`,
   a host list created in about:config, undocumented [src]; none in Safari.
2. **Web Locks** (`navigator.locks.request`): secure contexts only. Spare a page from Chrome's Energy Saver freezing
   and the newer background freezing, not from discarding, timer throttling or Android's freezing; Edge uncertain;
   no effect in Firefox or Safari [doc, policy, src].
3. **Audible sound:** spares a page from throttling, freezing and unloading in Chrome, Edge, Firefox and Safari; silent
   streams do not count in Chrome, silent WebAudio is paused in background tabs in Safari, and Firefox counts any
   running audio context [doc, src].
4. **WebRTC or media capture:** blocks Chrome's intensive throttling and freezing, Edge's sleeping, Firefox's budget
   throttling and unloading, and keeps a Safari page's process running [doc, src].
5. **Users' lists and policies:** Chrome's "Always keep these sites active" (discarding; freezing in the source),
   Energy Saver and Memory Saver switches, and the policies above; Edge's list of the same name and its sleeping-tab
   settings; Firefox's about:config preferences above; none in Safari.
6. **Document Picture-in-Picture** (Chrome and Edge 116 on the desktop, Firefox 151; secure contexts; needs a user's
   gesture): its window is a visible document of its own; how the opener is treated is not documented.
7. **Installed web apps:** Chrome's source never discards an installed app's window; nothing else is documented.

## Sources

Chrome and Chromium:
- Heavy throttling of chained JS timers beginning in Chrome 88:
  https://developer.chrome.com/blog/timer-throttling-in-chrome-88
- Background tabs in Chrome 57: https://developer.chrome.com/blog/background_tabs
- Page Lifecycle API: https://developer.chrome.com/docs/web-platform/page-lifecycle-api
- Freezing on Energy Saver (2025-01-20): https://developer.chrome.com/blog/freezing-on-energy-saver
- Document Picture-in-Picture: https://developer.chrome.com/docs/web-platform/document-picture-in-picture
- Customize Chrome performance: https://support.google.com/chrome/answer/12929150
- Chrome performance controls (2024-10-29):
  https://blog.google/products/chrome/google-chrome-performance-controls-october-2024/
- blink-dev: "Faster background freezing on Android" (2025-08-11),
  https://groups.google.com/a/chromium.org/g/blink-dev/c/NXZ_aTNzR2w; "Freezing task queues in background on mobile"
  (2018-08-22), https://groups.google.com/a/chromium.org/g/blink-dev/c/NKtuFxLsKgo; "Intent to Ship: Freezing on
  Energy Saver" (2024-11-26), https://groups.google.com/a/chromium.org/g/blink-dev/c/OVoSqEhtpNI; "Ready for Developer
  Testing" (2024-10-07), https://groups.google.com/a/chromium.org/g/blink-dev/c/Xu1C7WhoGm4; "Background work API"
  (2026-07-22), https://groups.google.com/a/chromium.org/g/Blink-dev/c/GoTXujrV3YI
- Chromium policy definitions:
  https://github.com/chromium/chromium/tree/main/components/policy/resources/templates/policy_definitions/Miscellaneous
- Chromium source (performance_manager, the Blink scheduler, websockets): https://github.com/chromium/chromium
- Windows Native Window Occlusion Detection:
  https://chromium.googlesource.com/chromium/src/+/main/docs/windows_native_window_occlusion_tracking.md
- Mac occlusion: https://www.chromium.org/developers/design-documents/mac-occlusion/
- Deprecating Powerful Features on Insecure Origins:
  https://www.chromium.org/Home/chromium-security/deprecating-powerful-features-on-insecure-origins/
- Electron: https://github.com/electron/electron/pull/39738 and
  https://github.com/electron/electron/blob/main/patches/chromium/revert_remove_the_allowaggressivethrottlingwithwebsocket_feature.patch

Microsoft Edge:
- Policies: https://learn.microsoft.com/en-us/deployedge/microsoft-edge-policies/ (sleepingtabstimeout,
  autodiscardsleepingtabsenabled, sleepingtabsblockedforurls, intensivewakeupthrottlingenabled, efficiencymode,
  windowocclusionenabled, overridesecurityrestrictionsoninsecureorigin)
- Learn about performance features in Microsoft Edge:
  https://support.microsoft.com/en-US/edge/learn-about-performance-features-in-microsoft-edge
- Edge blog (2026-12-16):
  https://blogs.windows.com/msedgedev/2026/12/16/edge-makes-the-most-of-your-memory-with-improved-sleeping-tabs/
- Sleeping Tabs FAQ (2020-09-23): https://techcommunity.microsoft.com/t5/articles/sleeping-tabs-faq/td-p/1705434

Firefox and MDN:
- MDN setTimeout: https://developer.mozilla.org/en-US/docs/Web/API/Window/setTimeout
- MDN Page Visibility API: https://developer.mozilla.org/en-US/docs/Web/API/Page_Visibility_API
- MDN requestAnimationFrame: https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame
- MDN Screen Wake Lock API: https://developer.mozilla.org/en-US/docs/Web/API/Screen_Wake_Lock_API
- MDN Secure contexts: https://developer.mozilla.org/en-US/docs/Web/Security/Secure_Contexts
- MDN browser-compat-data: https://github.com/mdn/browser-compat-data
- Tab Unloading in Firefox 93: https://hacks.mozilla.org/2021/10/tab-unloading-in-firefox-93/
- Bugzilla 1729911, 1730066, 1780058, 1750491, 1688997, 1779557: https://bugzilla.mozilla.org/
- Firefox source (StaticPrefList.yaml, TimeoutManager.cpp, nsGlobalWindowInner.cpp, nsRefreshDriver.cpp,
  TabUnloader.sys.mjs, nsMixedContentBlocker.cpp): https://github.com/mozilla-firefox/firefox

Safari and WebKit:
- WebKit source (DOMTimer.h, WebProcessPool.cpp, WebPageProxy.cpp, PerformanceMonitor.cpp):
  https://github.com/WebKit/WebKit
- Release Notes for Safari Technology Preview 28 (2017-04-19): https://webkit.org/?p=7516
- WebKit bugs 270813, 254545 and 228296: https://bugs.webkit.org/

Specifications and Android:
- W3C Screen Wake Lock API (Working Draft 2026-12-24): https://www.w3.org/TR/screen-wake-lock/
- WHATWG WebSockets Standard: https://websockets.spec.whatwg.org/
- Android 15 behaviour changes for all apps: https://developer.android.com/about/versions/15/behavior-changes-all
