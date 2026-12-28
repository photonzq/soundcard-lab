"""Plan Section 159.55, claim 5a: the app declares POST_NOTIFICATIONS and, on Android 13 and later, asks for it with the
microphone at the first Start, so that the engine's foreground notification is shown in the notification drawer; Start
depends on the microphone only. Edits android/AndroidManifest.xml and MainActivity.java; every anchor must occur once,
else nothing is written; line endings kept. Run from the repository's root."""
import sys
from pathlib import Path

EDITS = {
    "android/AndroidManifest.xml": [
        ("""    <uses-permission android:name="android.permission.FOREGROUND_SERVICE_MEDIA_PLAYBACK" />
""",
         """    <uses-permission android:name="android.permission.FOREGROUND_SERVICE_MEDIA_PLAYBACK" />
    <!-- The engine's notification in the notification drawer: from Android 13 an app's notifications are off until the
         user allows them (Section 159.55); the service runs in the foreground either way. -->
    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />
"""),
    ],
    "android/src/scm/app/MainActivity.java": [
        ("""        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[] {Manifest.permission.RECORD_AUDIO}, PERMISSION_REQUEST);
            return;
        }
        startPrograms();
    }

    @Override
    public void onRequestPermissionsResult(int request, String[] permissions, int[] results) {
        if (request != PERMISSION_REQUEST) return;
        if (results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED) startPrograms();
        else say("The engine needs the microphone; Start asks for it again.");
    }""",
         """        // The microphone, which the engine needs, and from Android 13 the notifications, without which the engine's
        // notification is not shown in the drawer (Section 159.55): asked for once only, so that a user who said no is
        // not asked at every Start; Android's settings for the app can allow them later.
        final List<String> ask = new ArrayList<>();
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED)
            ask.add(Manifest.permission.RECORD_AUDIO);
        if (Build.VERSION.SDK_INT >= 33 && !settings.getBoolean("notificationsAsked", false)
            && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            ask.add(Manifest.permission.POST_NOTIFICATIONS);
            settings.edit().putBoolean("notificationsAsked", true).apply();
        }
        if (!ask.isEmpty()) {
            requestPermissions(ask.toArray(new String[0]), PERMISSION_REQUEST);
            return;
        }
        startPrograms();
    }

    @Override
    public void onRequestPermissionsResult(int request, String[] permissions, int[] results) {
        if (request != PERMISSION_REQUEST) return;
        // Start goes on with the microphone, whatever the answer about the notifications
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) startPrograms();
        else say("The engine needs the microphone; Start asks for it again.");
    }"""),
    ],
}

out = {}
for path, edits in EDITS.items():
    data = Path(path).read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in data else "\n"
    for old, new in edits:
        o, n = old.replace("\n", nl), new.replace("\n", nl)
        if data.count(o) != 1:
            sys.exit(f"{path}: anchor found {data.count(o)} times, nothing written: {old[:60]!r}")
        data = data.replace(o, n)
    out[path] = data
for path, data in out.items():
    Path(path).write_bytes(data.encode("utf-8"))
    print("written", path)
