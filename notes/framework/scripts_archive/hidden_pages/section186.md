## 186. A browser may slow, freeze or unload a page nobody looks at; the host's saving goes on, and the page only loses frames

The user noted that Firefox, and probably other browsers, put a page into a kind of hibernation when it has not been
looked at for a while, and asked for the thresholds and for an assurance that this cannot harm a long CSV recording,
which the host makes. On the client, the user added, broken frames are acceptable: the browser does this to save the
battery, and the program should respect that. The user then asked whether the transmission could pause while a page
is hidden, how a gap in the spectrogram's data shows, and whether a page can be held active on purpose when that is
wanted. This section gives what the browsers do with a page nobody looks at (186.1, Table 426), what the pages do while
hidden (186.2), why the gateway never waits for a page (186.3), and why the host's saving goes on whatever a page does
(186.4, Table 427, Figure 553). It then weighs how a hidden page can pause what it is sent (186.5, Figure 554), how a
gap in the spectrogram's rows is marked now and
how it could be marked (186.6, Table 428, Eq. 589, Figures 555 to 559), and the supported ways to keep a page active
(186.7, Table 429, Figures 560 to 562), and puts the choices to the user (186.8). Nothing is built.

### 186.1 Every browser slows a hidden page's timers; Chrome, Edge and Safari may freeze it, and all may unload it

A page is hidden when its tab is not the one shown or its window is minimized; on Windows also when other windows cover
its window whole, when the window is on another virtual desktop, or while the screen is locked, in Chrome and Edge
(native window occlusion, on by default) and in Firefox (since version 98). A browser then acts on a hidden page in
four steps of growing force. It runs the page's timers less often; it gives the page fewer animation frames, or none;
it freezes the page, so that none of its scripts runs and its events wait until it thaws; and it unloads the page,
which is then gone and opens anew when its tab is chosen. Table 426 gives each browser's steps as documented, or as
the browser's source code sets them where nothing is documented. Every source is in
`research_records/hidden_pages/browser_background_behaviour.md`, where seven of the claims were also read again at
their sources.

Two points matter most for this program. First, the timer rules do not slow a WebSocket's messages: Chromium handles
them on a task queue that the timer rules leave alone, and Firefox spares a page with an open WebSocket its budget of
timer time. An open WebSocket is, however, no longer a reason for Chrome to spare a page the timer rules (Chromium's
`AllowAggressiveThrottlingWithWebSocket`, on by default since 2021 and later removed), although Chrome's article of
2017 and MDN still say that it is. Second, no rule of freezing, sleeping or unloading counts an open WebSocket as a
reason to keep a page running: a frozen page handles no message, and the messages wait in the browser until the
connection is full and the gateway gives the page up (186.3); an unloaded page's connection ends.

*Table 426. What each browser does with a page nobody looks at, with the thresholds; the sources are in the research
record.*

| Browser | Timers of a hidden page | Animation frames | Frozen or asleep | Unloaded | An open WebSocket |
|---|---|---|---|---|---|
| Chrome, desktop | At most once a second; once a minute for chained timers after 5 min hidden and 30 s silent (Chrome 88) | None | With Energy Saver on (low battery, or unplugged): a CPU-heavy page hidden and silent for 5 min (Chrome 133); a policy of Chrome 155 describes freezing inactive background tabs by default | Memory Saver: after 6, 4 or 2 h hidden by the source's times for its three modes; sooner under memory pressure | No exemption from the timer rules; its messages handled while the page is throttled, not while it is frozen |
| Edge, desktop | As Chrome | None | Asleep after 15 min by default (Edge 152; 30 s to 12 h; 5 min at maximum energy saving) | A tab asleep through three browsing sessions (Edge 120) | Not mentioned |
| Firefox, desktop | At least 1 s; a budget from 30 s on, not for pages with audio, WebSockets, WebRTC or IndexedDB | Once a second, then at doubling intervals, none past 600 s | Never | Only when memory is low (Windows and macOS, not Linux), a tab unused for 10 min | Spared the budget; stays open |
| Safari, macOS | Aligned to 1 s | Not documented | Suspended as soon as it is in the background, unless audible or capturing media | A silent page hidden for 8 min, under memory pressure | Not documented |
| Chrome, Android | As on the desktop | None | After 1 min in the background (Chrome 139; 5 min before) | By the system, when memory is low | Nothing handled while frozen |
| Safari, iOS and iPadOS | As on macOS | Not documented | As on macOS | Not documented | Closed sockets reported by users |

The thresholds that matter in use are these: Chrome runs a long-hidden page's chained timers once a minute after
5 min; Edge puts a tab to sleep after 15 min by default; Chrome with Energy Saver on freezes a busy page after 5 min
hidden and silent; Chrome on Android freezes a page after 1 min in the background; Safari suspends a page as soon as it
goes to the background; and Firefox on the desktop never freezes a page and unloads one only when memory runs low. All
of them act on the browser's pages, and none on the gateway or the engine, which are programs of their own on the host.

### 186.2 The pages draw nothing while hidden, take fewer views, and keep nothing awake

A page draws only in animation frames (`ScmDisplay.scheduler`, `display.js`). Chrome, Edge and Safari give a hidden
page none, so it draws nothing there (Section 156.18); Firefox gives it one a second at first and then ever more
seldom, until none (186.1), so a hidden page there still draws now and then for a while, each spectrogram draw
reducing the rows kept meanwhile, at a small cost. (`display.js` says that a hidden tab gets no animation frames, which
holds for the other three.) A hidden main page asks the gateway for no scope, persistence or
spectrum, the views of which it shows only the newest frame; it keeps asking for the spectrogram's rows, which build the
picture shown when the tab returns, and for the readout (`sendViews` in `frontend/web/app.js`, sent again at each
`visibilitychange`). The Generator, Lock-in, Meters and FRA pages each skip what is not seen while `document.hidden`
holds, and a hidden Lock-in page keeps only the newest snapshot (`interfaces.md`, Sections 8.11 and 9.7). No page
holds a wake lock, opens an audio context or takes a Web Lock, so nothing of the pages keeps a browser from throttling,
freezing or unloading them, as the user wants: the client may save its battery, and frames lost there are accepted.

### 186.3 The gateway never waits for a page

The gateway hands every message for a page to that page's own send queue, and a writer thread for each page takes
them off and writes them (`gateway/src/server.cpp`; `interfaces.md`, Section 8.11). The main loop, which reads the
engine's results and writes the files of the host, only puts messages into the queues and never waits for a write. A
page that reads slowly, as a throttled page may, loses the time-series messages (the spectrogram's rows, the lock-in
stream, the meters' values) that have waited longer than the age limit of 2 s (the gateway's option `--series-age`)
or that lie beyond its budget of 2 MiB, the oldest first, and is told how many were dropped; of the views of which a
page shows only the newest frame, only the newest waits. A page's socket holds at most 131072 bytes unsent in the
kernel (`--tcp-unsent`), so that its backlog stays in its queue, where these limits act. A page that stops reading, as
a frozen page does once the browser's buffers are full, leaves its writer waiting in a write. While the write waits,
only the budget drops rows, since the age limit is applied by the writer itself; after 5 s with nothing written, or
5 s over its budget, or with a backlog over 8 budgets (16 MiB), the gateway gives the page up. Its queue is then
emptied and takes no more messages, and once the writer's write returns, at once if the page reads again and at the
latest after CivetWeb's request timeout of 30 s (`request_timeout_ms`; `page_write` in `gateway/src/server.cpp`), the
writer sends a close frame with the reason ("the connection fell behind") and closes the connection (`page_give_up`),
which runs the same path as a page that closes (`gw_page_closed`). A page that the browser unloads closes its
connection itself.

The gateway sends WebSocket pings after 10 s without a message from the page (CivetWeb's `enable_websocket_ping_pong`
and `websocket_timeout_ms`), and a browser answers pings itself, since the WebSocket API gives a page's script no part
in them (RFC 6455, Section 5.5.2), so a hidden page that sends nothing is not closed for its silence; whether a frozen
page's browser still answers was not tested, and if it did not, CivetWeb would close the connection after the ping's
own timeout, with the same result. The page watches the link as well: a page that has received nothing for 6 s closes
its connection itself and connects again (`STALL_MS` in `frontend/web/header.js`, written for a link that a VPN or a
NAT dropped). It checks from a timer of one second, which a browser may run far less often in a page hidden for long
(186.1), and a page that runs again after a freeze longer than 6 s may close its connection this way before the
gateway's close reaches it. Either way the page connects again 1 s after the close (`ws.onclose` in `app.js`), and
the gateway sends it the newest state and frames.

### 186.4 The host's saving goes on whatever the pages do

Start saving (Section 56) writes two recordings on the host: the lock-in history and the Meters trend's log.

- *The lock-in history* is read from the engine's results in the gateway's main loop, whether or not a page is open,
  shown or frozen (Section 56.4). A page matters to it only through the settings it sends.
- *The Meters log* takes its values from the meters' slot and from the readout that the gateway builds while a logged
  trace needs it, with or without a page (Section 56.4; Section 131 has the log read the engine's newest results). The
  traces to log are those that the open pages name (`log_traces`). When the last page with trend traces closes while
  saving, whether the user closed it, the browser unloaded it or the gateway gave it up, its traces stay, held, and are
  logged on (`mlog_page_closed` in `gateway/src/meters_log.cpp`). A page that closes while another still names trend
  traces takes its own out, and a page's list takes over from held traces; neither loses a trace, because every Meters
  page shows the layout the gateway keeps (`state.meters_layout`, Section 86.14) and names the same traces, and a page
  that connects applies that layout before it names its traces (`firstState` in `frontend/web/meters.js`).
- *The recorder* is a program of its own, which the gateway arms and which reads the engine's rings; a page plays no
  part while it records.

What a page may lose is its own: the gaps of 186.3 in its plots, the lock-in strip chart's and the Meters trend's
buffers in the page, which are what Save CSV gives while nothing is recorded (Section 56.1), and, when the browser
unloads the page, those buffers whole. Table 427 sums up each state of a page, and Figure 553 the path.

*Table 427. What happens in each state of a page, on the page and on the host.*

| The page | What it receives | What the gateway does | The host's saving |
|---|---|---|---|
| Shown | Every view it asks for | Sends through the page's queue | Goes on |
| Hidden, timers throttled | No scope, persistence or spectrum; the spectrogram's rows and the readout | As shown, with fewer views; drops rows older than 2 s or beyond the budget if the page reads slowly | Goes on |
| Frozen, connection open | Nothing while frozen | Its writer waits in a write; after 5 s its queue is emptied and takes nothing more, and the connection is closed once the write returns, within CivetWeb's 30 s; its Meters traces then held if it was the last page naming any | Goes on |
| Unloaded (discarded, asleep) | Nothing; connection closed | The page closed; its Meters traces held if it was the last page naming any | Goes on |
| Back again | The newest state and frames after connecting again; the spectrogram's rows from then on (186.6) | A new page; its Meters traces take over from the held ones | Goes on, with no gap |

![Figure 553](figures/framework_hidden_pages.png)

*Figure 553. A page that a browser throttles, freezes or unloads: the gateway's main loop hands the engine's results to
the files on the host and, through one send queue with its own writer for each page, to the pages; a page that falls
behind loses series or its connection, and a closed page's trend traces are held and logged on while saving. It is
also the way H1 of 186.5, as now. Drawing: `scripts_archive/hidden_pages/fig_hidden_pages.py`.*

### 186.5 A hidden page can pause what it is sent; the main page still takes the spectrogram's rows

The user asked whether the transmission could pause while a page is hidden, so that the client does less, rather than
whether the whole gap could be recovered. It can. A page knows at once when it is hidden: `document.hidden` says so,
and the event `visibilitychange` fires when that changes, an event that the timer rules of 186.1 do not hold back
(Section 156.18). A page also tells the gateway which views it wants (`views`, `interfaces.md`, Section 8), and the
gateway sends a page nothing of a view it does not want, and makes no spectrogram rows while no page wants them
(`main_read` in `gateway/src/main_page.cpp`). The pages already pause in part. A hidden main page asks for no scope,
persistence or spectrum, and a hidden Generator page for no preview (`sendViews` in `frontend/web/app.js` and in
`frontend/web/generator.js`). The main page still asks for the spectrogram's rows, which build the picture shown when
it returns. The Lock-in and Meters pages keep taking their streams on purpose, since their plots are histories (the
comment above `sendViews` in `frontend/web/lockin.js`; `onUpdate` in `frontend/web/meters.js`).

For the main page's rows, two ways are open:

- *H1, as now* (Figure 553). A hidden main page still takes the spectrogram's rows and the readout, so that its
  picture is whole when it shows again. It costs the client the rows' traffic, 194 kB/s at the main page's defaults
  (Section 162, Eq. 560), and keeping each row with its largest level; the rows are reduced for the picture at the
  first draw after the page shows again, about 14.5 ms for 938 rows with WebGL and 21.2 ms in 2D (Section 156.18).
- *H2, the rows paused while hidden* (Figure 554). A hidden main page asks for no spectrogram rows either, a change of
  one condition in `sendViews`, and asks again when it shows. The client is spared the rows' traffic and their
  keeping, and, while no other page wants rows, the gateway is spared making them. The picture keeps the rows it had
  and has a gap for the time the page was hidden. With no other page asking for rows, the spectrogram's own break flag
  marks that gap when the page asks again; with another page asking, the gap goes unmarked unless the way G2 or G3 of
  186.6 is built, and G3 gives the gap's length, the time the page was hidden. While the 3D window is open, the rows
  keep coming for it, as Section 156.18 chose for a hidden 3D window too; whether a hidden 3D window should pause
  them as well is part of the choice. The same pause could be given to the Lock-in and Meters pages, at the price of
  gaps in their strip chart, trend and history lines, and in what their Save CSV gives while nothing is recorded; the
  host's recordings would not change (186.4).

![Figure 554](figures/framework_hidden_no_rows.png)

*Figure 554. The way H2: a hidden main page asks for no spectrogram rows unless the 3D window is open, and asks again
when it shows; the rows it missed are not sent, and without the way G2 or G3 the gap is marked only when no other page
asked for rows meanwhile. Drawing: `scripts_archive/hidden_pages/fig_hidden_pages.py`.*

### 186.6 A gap in the spectrogram's rows is marked where it falls, except after a new connection, and shows no length

The rows do not come on request: a page asks once for the view (its `views` message), and the gateway sends each row
as the spectrogram makes it, so a gap arises only where rows are not made or not delivered. A gap matters because the
picture's time axis counts rows from the newest: rows on both sides of a gap that nothing marks are drawn next to each
other, and every row before the gap is drawn as younger than it is, by the gap's length.

Each spectrogram message carries the time of its first row, `time0`, in seconds of the input stream (the engine's
index at the end of the row's data over the sample rate), and a flag byte for each row whose bit 0 says that the data
before the row do not follow on (`interfaces.md`, Section 8, the spectrogram's layout). The bit is set in two places:

- The spectrogram sets it on the first row after a break in its input: an overrun, a new session, or a stretch it was
  not fed, since the gateway makes rows only while a page asks for them and the plots run (`spectrogram_feed` in
  `gateway/src/processing.cpp`, `main_read` in `gateway/src/main_page.cpp`).
- A page's queue sets it on the first row it sends after rows it dropped for the age limit or the budget (`rows_gap`
  in `gateway/src/server.cpp`; `interfaces.md`, Section 8.11), in a copy for that page only.

The main page draws a short tick on the time axis before each flagged row (`drawSpectrogram` in
`frontend/web/app.js`), the 3D window draws a flagged slice in the marker's colour (`wf3d.js`, `wf3dgl.js`), and the
header says for 3 s that the connection is slower than the data and how many messages were dropped (`onQueue` in
`frontend/web/header.js`). The Zoom window marks its own rows from their numbers instead (`zoomspectrum.js`).

One case goes unmarked. A page that connects again keeps the rows it had, since only new settings or a new history
length empty its picture (`sgReset`), and its new connection's queue starts with no gap flag (`sq_init`). If the
spectrogram went on making rows meanwhile, because another page showed it, the first rows of the new connection carry
no flag, and the page draws them straight after its last row before the gap, with no tick. Only when no page asked for
rows in between does the spectrogram's own break mark the join, since a new connection asks for the rows from its
start (`kDefaultViews` in `gateway/src/server.h`) and the spectrogram is then fed again after a pause. A page that
shows again under the way H2 (186.5) meets the same case, since it takes rows again with nothing dropped. And no gap
shows its length: `time0` is in every message, but the page does not read it. Table 428 lists where a gap can come
from.

*Table 428. Where a page's spectrogram rows can have a gap, and how the page learns of it now.*

| Where the gap comes from | What marks it now | On the time axis |
|---|---|---|
| A break in the input: an overrun, a new session | The spectrogram's break flag | A tick |
| No page asked for rows for a while (all closed or unticked, or the plots held) | The spectrogram's break flag when it is fed again | A tick |
| Rows dropped for this page: older than 2 s, or beyond its 2 MiB | The queue's flag on its next rows; the header's note for 3 s | A tick |
| This page given up, or its link lost, then connected again, while another page kept rows coming | Nothing | No tick |
| This page shown again after it asked for no rows while hidden (the way H2 of 186.5) | Nothing | No tick |
| This page hidden, or frozen briefly, with nothing dropped | No gap: the rows come late but whole | Nothing to mark |
| This page unloaded by the browser and opened again | No gap inside the picture: it starts empty | Nothing to mark |

Five ways are open; the first is the program as it stands.

- *G1, as now* (Figure 555): the flags of the spectrogram and of the queue, the tick and the header's note; the join
  after a new connection, while rows went on, unmarked, and no gap's length anywhere.
- *G2, a flag after every pause of a page's rows* (Figure 556): the gateway starts each page's queue with its gap flag
  set, and sets it again when a page asks for the rows after it did not, so that the first rows a page gets after any
  pause carry the break flag; a page that starts empty draws no tick for its first row. It takes a few lines in
  `gateway/src/server.cpp` and changes neither the pages nor the messages; gaps still show no length. The page could
  instead flag its next row itself when it connects again, but the 3D window would then need the flag passed on.
- *G3, the page reads the rows' times* (Figure 557): the page keeps the first row's time $t_0'$ and the row count $n'$
  of the last message it took, and for each new message computes how far its first row's time $t_0$ lies from the
  time that follows on,

  $$
  g = t_0 - \left(t_0' + n' \Delta t\right), \qquad \text{a gap where } |g| > \Delta t / 2,
  \tag{589}
  $$

  with $\Delta t$ the row interval that every message carries. A positive $g$ is the gap's length; a negative one comes
  from a new stream, whose engine index starts again. At the main page's defaults (2048 points and an overlap of 0.75,
  `gateway/src/state_defaults.inc`) and an input at 48 kHz, the hop is $2048 \times (1 - 0.75) = 512$ frames, and
  $48000 / 512 = 93.75$ segments a second stay under the 100 rows a second allowed, so one segment makes a row and
  $\Delta t = 512 / 48000\ \mathrm{s} = 10.67\ \mathrm{ms}$, and any step of more than $5.33\ \mathrm{ms}$ between the
  time expected and the time that comes is a gap. The page flags the row, keeps $g$ with it, gives it in the cursor's
  readout beside the tick, and sets the flag in the message it hands on to the 3D window. This finds every gap between
  messages, whatever its cause, with no change to the gateway or to the messages, as the Zoom window already finds
  its own from its rows' numbers. A break inside one message keeps its flag with no length, since a message carries
  only its first row's time; after such a row the page takes the next message's time as it comes and marks no gap
  there, or it would mark one break twice. Each row's own time in the message would give every break its length, for
  8 bytes a row, 750 B/s at the defaults' 93.75 rows a second beside the rows' 194 kB/s, at the price of a change to
  the layout in `interfaces.md`, Section 8.
- *G4, the time axis in real time* (Figure 558): as G3, and the page also leaves the missing time empty, as many empty
  rows as the gap is long, drawn in the plot's background, at most the picture's whole span. The time axis then holds
  for every row, but a gap longer than the span, such as a night with the client asleep, empties the picture, and the
  rows from before the gap are gone from the page.
- *G5, the missing rows sent again* (Figure 559): the gateway keeps the rows of a span of its own, as it keeps the Zoom
  window's newest rows (at most 4 MiB, 256 rows) for a window opened later (`gateway/src/zoom.cpp`), and a page that
  connects again, or asks for rows again, names the time of its newest row and takes the rows since then before the
  new ones. The picture is then whole after a freeze or a short break of the link. The gateway holds 194 kB/s of rows
  at the defaults, 11.6 MB for a minute and 116 MB for ten; the returning page takes them as one burst, which is
  traffic the client spends at its return instead of while hidden; and the messages need a new request and reply.
  Gaps longer than the span stay gaps.

![Figure 555](figures/framework_gap_as_now.png)

*Figure 555. The way G1, as now: the spectrogram flags the first row after a break in its input and a page's queue the
first rows after rows it dropped, and the main page ticks each flagged row; the first rows of a new connection carry
no flag while rows went on, and no gap shows its length. Drawing: `scripts_archive/hidden_pages/fig_hidden_pages.py`.*

![Figure 556](figures/framework_gap_flag_new.png)

*Figure 556. The way G2: a page's queue starts with its gap flag set, and sets it again when the page asks for rows
again, so that the first rows after any pause carry the break flag; gaps still show no length. Drawing:
`scripts_archive/hidden_pages/fig_hidden_pages.py`.*

![Figure 557](figures/framework_gap_times.png)

*Figure 557. The way G3: the page compares each message's first row's time with the time that follows on from the
message before, marks every gap between messages and gives its length in the cursor's readout; a break inside one
message keeps its flag without a length. Drawing: `scripts_archive/hidden_pages/fig_hidden_pages.py`.*

![Figure 558](figures/framework_gap_real_time.png)

*Figure 558. The way G4: as G3, with the missing time left empty, so that the time axis holds for every row; a gap
longer than the picture empties it. Drawing: `scripts_archive/hidden_pages/fig_hidden_pages.py`.*

![Figure 559](figures/framework_gap_sent_again.png)

*Figure 559. The way G5: the gateway keeps the last span's rows, and a page that connects or shows again names its
newest row's time and takes the missing rows before the new ones; the cost is the gateway's memory for the span and a
burst on the return. Drawing: `scripts_archive/hidden_pages/fig_hidden_pages.py`.*

### 186.7 A page can be kept in front with its screen on, but no page can exempt itself from a browser's rules

Some uses want a page to keep running: a tablet on the bench that shows the Meters page for hours, or a spectrogram
that should show no gap. No web API lets a page exempt itself from the rules of 186.1; the supported ways belong to the
user and to the browser (Table 429).

- *Keep the page shown.* A page is not hidden while its tab is the one shown, in a window that is neither minimized nor
  wholly covered, on a screen that is not locked (186.1). On a computer, a window of its own for the page, placed
  beside the others, does this.
- *The Screen Wake Lock* (`navigator.wakeLock.request("screen")`) keeps the screen from dimming, locking or going off
  while the page is shown, which on a phone or tablet is what would otherwise hide the page. A browser releases the
  lock as soon as the page is hidden and refuses it to a hidden page (W3C, Screen Wake Lock API, Working Draft of
  24 December 2026), so it does nothing for a background tab, and it may refuse the lock in a power-saving mode.
  Chrome, Edge and Chrome on Android have it from version 84, Firefox from 126, Safari on macOS and iOS from 16.4, and
  web apps on the iOS home screen from iOS 18.4 (MDN's browser-compat-data). It exists in secure contexts only. The
  pages come over plain http (`ws://` in `connect`, `frontend/web/app.js`), which is a secure context only at
  `localhost`, `127.0.0.1` or `[::1]` (MDN, Secure contexts): on the computer that runs the program, and on a phone
  whose Android app shows its pages at 127.0.0.1 (`android/src/scm/app/MainActivity.java`). A tablet that opens the
  pages at the computer's address on the LAN gets no wake lock, unless its browser is told to treat that address as
  secure: `chrome://flags/#unsafely-treat-insecure-origin-as-secure` in Chrome, the policy
  `OverrideSecurityRestrictionsOnInsecureOrigin` in Chrome and Edge, or a host list in Firefox's
  `dom.securecontext.allowlist`, made in about:config; Safari has no such setting. Serving the pages over https would
  need a certificate that the tablet trusts, a design of its own that is not weighed here.
- *The browsers' lists of sites kept active.* Chrome's "Always keep these sites active" (Settings, Performance) spares
  a site from Memory Saver's discarding and, by Chrome's source, from freezing; Edge's list of the same name
  (Settings, System and performance; formerly "Never put these sites to sleep") spares it from sleeping tabs and from
  discarding. Neither stops the timer rules, which the pages can bear (186.2). Administrators have the same as
  policies (`TabDiscardingExceptions`, `SleepingTabsBlockedForUrls`) and can turn the once-a-minute rule off
  (`IntensiveWakeUpThrottlingEnabled`). Firefox on the desktop needs no list, since it never freezes a page and
  unloads one only when memory is low; Safari offers none.

Side effects are no supported way. A page that plays audible sound is not throttled, frozen or unloaded in any of the
four browsers, but it spends the battery that the user wants the browser to save, and silent sound does not count in
Chrome or Safari; only Firefox counts any running audio context. A page that holds a Web Lock is spared Chrome's
freezing on Energy Saver and its newer background freezing, but not discarding, nor Android's freezing after a minute,
nor Safari's suspension, and Web Locks too need a secure context. Both are rules of a browser's heuristics rather than
an interface for the purpose, and they may change without notice, as Chrome's exemption for WebSockets did (186.1).

*Table 429. The ways to keep a page active, what each prevents, and what each would do on these pages.*

| The way | What it prevents | What it does not | Browsers | On these pages |
|---|---|---|---|---|
| The page kept shown: a window of its own, not covered, the screen unlocked | Every rule of 186.1, since a shown page is not hidden | Nothing while the page is shown | All | Yes, by the user |
| Screen Wake Lock | The screen dimming, locking or going off while the page is shown | Anything once the page is hidden | Chrome and Edge 84, Firefox 126, Safari 16.4 (iOS home-screen apps 18.4) | At localhost and in the Android app; at a LAN address only with the browser's override |
| The browser's list of sites kept active | Chrome: discarding, and by its source freezing; Edge: sleeping and discarding | The timer rules | Chrome and Edge, and their policies | Yes, by the user |
| Audible sound | Throttling, freezing and unloading | Spending the battery; silent sound counts only in Firefox | All | Not proposed |
| A Web Lock | Chrome's freezing on Energy Saver and its background freezing | Discarding, Android's freezing, Safari's suspension | Chrome; Edge uncertain | Only at localhost or in the Android app; not proposed |
| A window of Document Picture-in-Picture | Its own window stays shown; how the page that opened it is treated is not documented | Not documented | Chrome and Edge 116, Firefox 151 | Not weighed |

Three ways are open for the program:

- *W1, as now, with the browsers' own means written down* (Figure 560): the pages keep nothing awake, as the user
  wants by default, and the packages' README files and Chapter 1 of the manual say how to keep a page active by the
  browser's own means (a window of its own in front, the browser's list of sites kept active, Edge's sleeping-tab
  time), and that the host's saving needs none of it (186.4). No code.
- *W2, a switch that keeps the screen on* (Figure 561): a checkbox in the pages' display settings (`display.js`, kept
  by each browser as the redraw limit is) asks for a screen wake lock while the page is shown, and again each time it
  shows (`visibilitychange`). Where the browser gives no wake lock, as at a LAN address over http, the checkbox is
  disabled, and its information icon says why and names the browser's setting. It suits a tablet or phone on the bench,
  costs the battery only while the user asks for it, and does nothing for a page in a background tab.
- *W3, a switch that keeps a page running in the background* (Figure 562): the page would hold a Web Lock, or play a
  faint sound, so that the browsers' heuristics spare it. It works only in some browsers and some conditions, spends
  the battery that the user wants saved, and rests on behaviour that the browsers do not promise.

![Figure 560](figures/framework_keep_documented.png)

*Figure 560. The way W1: the pages keep nothing awake, and the manual and the README files say how the user keeps a page
active by the browser's own means, a window of its own in front or the browser's list of sites kept active; the timers
of a background tab stay slowed, which the pages bear. Drawing: `scripts_archive/hidden_pages/fig_hidden_pages.py`.*

![Figure 561](figures/framework_keep_screen_on.png)

*Figure 561. The way W2: a switch in the display settings asks for a screen wake lock while the page is shown and again
at each return, so that the screen stays on and the page shown; the lock goes when the page is hidden, and at a LAN
address over http there is none. Drawing: `scripts_archive/hidden_pages/fig_hidden_pages.py`.*

![Figure 562](figures/framework_keep_background.png)

*Figure 562. The way W3: a switch has the page hold a Web Lock or play a faint sound, so that a browser's heuristics
spare it; this works in some browsers only, spends the battery and is not promised. Drawing:
`scripts_archive/hidden_pages/fig_hidden_pages.py`.*

### 186.8 The user's direction, the choices left, and what was not checked

The host's saving needs no change (186.4). The user's direction on the pages: a pause of the transmission while a page
is hidden would be useful (186.5), whereas recovering the whole gap is not what was asked, though it would be good; and
the user would support building G2 and G3 of 186.6 once this section is done. The choices left are these, and none is
made here:

- *The pause while hidden* (186.5): H1, as now, or H2, the main page's rows paused while it is hidden; with H2, whether
  a hidden 3D window pauses them too, and whether the Lock-in and Meters pages pause their streams as well.
- *A gap's marks* (186.6): G2 and G3, as the user supports, or another of G1 to G5. H2 leaves its gaps unmarked where
  another page keeps the rows coming unless G2 or G3 is built, and G3 gives each gap's length.
- *Keeping a page active* (186.7): W1, as now with the browsers' own means written down; W2, a switch that keeps the
  screen on; or W3, a switch that keeps a page running in the background.

Not checked: a page frozen for real by Chrome's Energy Saver or by Android's one-minute rule, put to sleep by Edge or
suspended by Safari, with the gateway's give-up, CivetWeb's timeout and the page's reconnection seen in use; whether a
frozen page's browser still answers the gateway's pings; which runs first when a frozen page thaws, its stall check or
its waiting messages; and the gateway with a live engine while saving and every page closed (Section 56.4 says the
same). The browsers' rules were read from their documents and source code and were not tried here. Everything in this
section was read from the code and from those sources; nothing was run.
