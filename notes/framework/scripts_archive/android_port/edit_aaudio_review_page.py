"""Finding 6 of notes/framework/android_aaudio_review.md, as the user asked: on Android the main page's processing line
says what was asked, not what is known. Shared raw is Android's unprocessed preset asked for, which a device without
support for it may still process (Android's documentation of MediaRecorder.AudioSource.UNPROCESSED); exclusive access
bypasses Android's mixer, while what the device itself does is unknown. Each line's title says so; Windows' words stay,
since Windows' raw mode is a setting the stream reports. page_logic_check.js expects the new lines.

Exact replacements, each found once; a file that holds the new text already is left as it is. Line ends kept.

    python edit_aaudio_review_page.py <repository root>
"""
import os
import sys

ROOT = sys.argv[1]

EDITS = {
    "frontend/web/app.js": [
        ("""    let line;
    // the mode by the name of the Mode list, then what it means here (ui_audit.md, MAIN-19)
    if (linux) line = exclusive ? "Mode: Exclusive. The engine opens the card directly, without PipeWire."
                                : "Mode: Shared. The input goes through PipeWire.";
    else if (exclusive) line = `Mode: Exclusive. ${sys} does not process the input.`;  // 286 px of 289: one line
    else if (!p) line = `Mode: Shared. The gateway does not report ${sysOf} processing.`;
    else if (p.raw_active) line = `Mode: Shared, raw. ${sysOf} processing is bypassed.`;
""",
         """    let line, why = "";
    // the mode by the name of the Mode list, then what it means here (ui_audit.md, MAIN-19). On Android a raw input is
    // AAudio's unprocessed preset asked for, which a device without support for it may still process, and exclusive
    // access bypasses Android's mixer while the device's own processing is unknown: the lines say what was asked, their
    // titles what is not known (android_aaudio_review.md, finding 6)
    if (linux) line = exclusive ? "Mode: Exclusive. The engine opens the card directly, without PipeWire."
                                : "Mode: Shared. The input goes through PipeWire.";
    else if (exclusive && android) {
        line = "Mode: Exclusive. The input bypasses Android's mixer.";
        why = "Exclusive access takes the input past Android's mixer and its effects; what the device itself does to " +
              "the signal is not known.";
    } else if (exclusive) line = `Mode: Exclusive. ${sys} does not process the input.`;  // 286 px of 289: one line
    else if (!p) line = `Mode: Shared. The gateway does not report ${sysOf} processing.`;
    else if (p.raw_active && android) {
        line = "Mode: Shared, raw. Unprocessed input asked of Android.";
        why = "Android's unprocessed input preset was asked for. A device that does not support it may still process " +
              "the input, and the app cannot tell.";
    } else if (p.raw_active) line = `Mode: Shared, raw. ${sysOf} processing is bypassed.`;
"""),
        ("""    if (effectsShown && !p.effects_known) line += " Windows does not list this stream's effects.";
    putText($("proc-line"), line);
""",
         """    if (effectsShown && !p.effects_known) line += " Windows does not list this stream's effects.";
    putText($("proc-line"), line, why);
"""),
    ],
    "frontend/checks/page_logic_check.js": [
        ("""check(`Android, shared raw: the processing line speaks of Android's processing (1 = yes; "${procLine()}")`,
      procLine() === "Mode: Shared, raw. Android's processing is bypassed." ? 1 : 0, 1, 0);
""",
         """check(`Android, shared raw: the processing line says the unprocessed input was asked for (1 = yes; "${procLine()}")`,
      procLine() === "Mode: Shared, raw. Unprocessed input asked of Android." &&
      /may still process/.test(elements["proc-line"].title) ? 1 : 0, 1, 0);
"""),
        ("""check(`Android, exclusive: the line speaks of Android, not Windows (1 = yes; "${procLine()}")`,
      procLine() === "Mode: Exclusive. Android does not process the input." ? 1 : 0, 1, 0);
""",
         """check(`Android, exclusive: the line says Android's mixer is bypassed (1 = yes; "${procLine()}")`,
      procLine() === "Mode: Exclusive. The input bypasses Android's mixer." &&
      /not known/.test(elements["proc-line"].title) ? 1 : 0, 1, 0);
"""),
    ],
}


def edit(rel, pairs):
    path = os.path.join(ROOT, rel)
    raw = open(path, "rb").read()
    crlf = b"\r\n" in raw
    text = raw.decode("utf-8").replace("\r\n", "\n")
    made = 0
    for old, new in pairs:
        if text.count(new) == 1 and text.count(old) == (1 if old in new else 0):
            continue
        if text.count(old) != 1:
            sys.exit(f"{rel}: the text to replace occurs {text.count(old)} times, not once: {old[:70]!r}")
        text = text.replace(old, new)
        made += 1
    if made:
        out = text.replace("\n", "\r\n") if crlf else text
        open(path + ".tmp", "wb").write(out.encode("utf-8"))
        os.replace(path + ".tmp", path)
    print(f"{rel}: {made} of {len(pairs)} edits made ({'CRLF' if crlf else 'LF'})")


for rel, pairs in EDITS.items():
    edit(rel, pairs)
