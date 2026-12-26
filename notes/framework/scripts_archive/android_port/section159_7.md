### 159.7 The app around the engine: Start, Stop and a console, kept running by a foreground service, not a toast

The user set the baseline as the phone's own microphone and speaker, with the E2x2, which the user remembers as plug
and play on Android, left for later, and asked for an app as simple as a Start button, a Stop button and a console,
and whether a long toast, or another supported way, could keep it from sleeping. With the phone's own audio the engine
opens AAudio's default input and output, which a stream uses when it names no device [AD1]; the input preset
UNPROCESSED then asks the phone's microphone for the flat, unprocessed path that the CDD describes for phones that
support that source [AD5, AD8].

The app is one activity and one service. The activity holds Start, Stop, the console and the address of the pages, the
phone's Wi-Fi address with the gateway's port, which a browser on a computer of the same network opens with the pages
as they are. The console is a scrolling text view with the lines that the engine and the gateway print today in their
terminal; in the one-process layout of Section 159.3 the app points the process's standard output and error into a
pipe, and a thread of its own reads the pipe and appends each line to the view. Start asks for the microphone
permission the first time and starts the service, which loads the engine and the gateway and runs each on a thread of
its own; Stop sets their stop flag, which ends both as their Ctrl+C does today, and then stops the service. Built this
way, the app needs a JDK's Java compiler, the platform's `android.jar` and Android's build tools besides the NDK, and
no Gradle.

A toast cannot keep the app running. It is a short message shown for a period that Android does not state, the long
one described only as long, limited to two lines from Android 12 and rate-limited when sent from the background
[AD35]; it has no bearing on whether a process stays alive. What keeps the engine and the gateway running with the
screen off or another app in front is a foreground service with its notification:

- **The service.** Start runs the service as type `microphone`, with `mediaPlayback` beside it for the output, while
  the activity is in front, since Android 14 starts a microphone service only from the foreground and only with
  RECORD_AUDIO granted [AD25]. Neither type has the limit that Android 15 sets for `dataSync` and `mediaProcessing`
  services, six hours in a day [AD36]. The notification belongs to every foreground service; the app needs no
  notification permission to start one, and without that permission the notice shows in the Task Manager instead of
  the notification drawer [AD37].
- **The processor.** While a stream runs, Android's audio system holds a wake lock of its own, and Google advises a
  wake lock only where nothing else keeps the device awake [AD38]. The app therefore takes none while its streams run,
  and would take a partial wake lock, with the WAKE_LOCK permission, only for work done with no stream open [AD38].
- **The screen.** `keepScreenOn` on the activity's view keeps the screen on while the activity is in front, with no
  permission; it can be set only on an activity, never on a service, and it drains the battery [AD38]. A box beside
  Start could switch it, for runs watched on the phone itself.
- **Doze.** When the phone lies unplugged, still and with its screen off for a while, Android enters Doze, which
  suspends network access and ignores wake locks [AD39]. Google's pages do not say whether a foreground service keeps
  its network in Doze, so the pages served to a computer may stop during a long unattended run. Doze needs an unplugged
  phone, so a phone on its charger never enters it [AD39]; otherwise the app can be put on the battery-optimization
  exemption list, in the phone's battery settings or on the settings screen that the app can open, and an exempted app
  keeps the network and its partial wake locks in Doze [AD39]. Google Play limits apps that ask for the exemption
  directly [AD39], which does not concern an app installed by hand.

For the bench, then, the service with its notification keeps the programs running, the charger keeps Doze away, and
the screen stays on only when the box beside Start asks for it.
