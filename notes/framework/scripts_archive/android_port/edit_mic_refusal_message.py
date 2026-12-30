"""Plan Section 159.57, case P1 (the user's choice): the console line after a refused microphone says what is true
whether or not Android showed a question, and names Android's settings for the app, where the microphone can still be
allowed once Android stops asking after two refusals.

    python edit_mic_refusal_message.py [ROOT]     (default: the repository this script lies in)
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[4]
p = ROOT / "android/src/scm/app/MainActivity.java"
OLD = '''        // Start goes on with the microphone, whatever the answer about the notifications
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) startPrograms();
        else say("The engine needs the microphone; Start asks for it again.");
'''
NEW = '''        // Start goes on with the microphone, whatever the answer about the notifications. A refusal: Android stops
        // showing the question after two refusals and answers at once (Section 159.57), so the line says what is true
        // either way and names the one place where the microphone can then be allowed.
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) startPrograms();
        else say("The engine needs the microphone. Press Start to be asked again; if Android shows no question (it "
                 + "stops asking after two refusals), allow the microphone in Android's settings for this app: Apps, "
                 + "Soundcard Lab Engine, Permissions, Microphone.");
'''
s = p.read_bytes().decode("utf-8")
crlf = "\r\n" in s
s = s.replace("\r\n", "\n")
if s.count(OLD) != 1:
    sys.exit(f"{p}: the old lines are there {s.count(OLD)} times")
s = s.replace(OLD, NEW)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print(f"{p}: the refused microphone's line replaced")
