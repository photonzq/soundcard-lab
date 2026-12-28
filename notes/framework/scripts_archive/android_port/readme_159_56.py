"""The rows of plan Section 159.56 (the AAudio review's fixes) in the archive's index, after the row of edit_section159_55_choices.py,
refusing unless that row occurs once and these rows are absent. Line ends are kept as the index has them.

    python readme_159_52.py <path of scripts_archive/README.md>
"""
import os
import sys

README = sys.argv[1]
AFTER = "| `android_port/edit_section159_55_choices.py` |"
ROWS = [
    "| `android_port/section159_56.md` | Plan Section 159.56 as committed: the findings of `../android_aaudio_review.md` checked against the code and the fixes taken (xruns counted for FRA, output gaps only once confirmed, input losses a read count hides flagged, the device that plays named, stalls said, the first fill within AAudio's buffer size, the page's processing words, the volume report tagged with its device, the repeat test on device times), with the builds and checks. | Plan |",
    '| `android_port/review_verdicts.md` | The section "Verdicts and outcomes" appended to `../android_aaudio_review.md`: each finding\'s verdict, fix and what is left open. | Note |',
    "| `android_port/edit_aaudio_review.py` | Findings 8, 7 (the engine's part) and 1 (the counter): the ingest's repeat test needs device times on both packets; a change of the output device drops the volume report; `output_note_interruptions`. Exact replacements, a second run changes nothing. Argument: the repository's root. | Historical |",
    "| `android_port/edit_aaudio_review_stream.py` | Findings 2, 1, 3, 5 and 4 in `aaudio_stream.cpp` (gaps held until confirmed, xruns counted for FRA, the input backlog beyond the buffer flagged, the first fill within the buffer size read back, stalls said in the console, the device that plays) and `preset.cpp` (a rate or mode other than the preset's named). Argument: the repository's root. | Historical |",
    "| `android_port/edit_aaudio_review_page.py` | Finding 6: on Android the processing line says what was asked (shared raw, exclusive), with titles saying what is not known; `page_logic_check.js` expects the new lines. Argument: the repository's root. | Historical |",
    "| `android_port/edit_volume_tag.py` | Finding 7, the app's part: `Bridge.reportOutputVolume`, the JNI bridge, `SystemReports.java` and `scm_engine_report_output_volume` carry the output device's id, which the engine compares with its open output; interfaces.md to match. Argument: the repository's root. | Historical |",
    "| `android_port/edit_settle_reference.py` | `dsp_checks.cpp`'s reference for the lock-in filter's 99 % settling brought to the exact Erlang quantile (scipy.stats.gamma.ppf(0.99, 4) = 10.045117514831617), which a39b2600 computes. Argument: the repository's root. | Historical |",
    "| `android_port/append_review_verdicts.py` | Appends `review_verdicts.md` to `../android_aaudio_review.md`, refusing if its verdicts stand there. Argument: the review's path. | Historical |",
    "| `android_port/insert_159_56.py` | Inserts `section159_56.md` at the end of Section 159, before Section 160, refusing unless 159.55 stands before it and 159.56 is absent. Argument: the plan's path. | Historical |",
    "| `android_port/readme_159_56.py` | These rows, after the row of `edit_section159_55_choices.py`. Argument: this index's path. | Historical |",
    "| `android_port/commit_159_56.py` | The commit of Section 159.56 on android-port through a private index: every edited file rebuilt from HEAD by the scripts above in a scratch copy and taken only when it equals the working file, the new files from the working tree. Arguments: the repository's root, a scratch folder, a message file. | Historical |",
]

with open(README, "rb") as fh:
    raw = fh.read()
crlf = b"\r\n" in raw
lines = raw.decode("utf-8").replace("\r\n", "\n").split("\n")
if any(line.startswith("| `android_port/section159_56.md` |") for line in lines):
    sys.exit("the index holds these rows already")
at = [i for i, line in enumerate(lines) if line.startswith(AFTER)]
if len(at) != 1:
    sys.exit(f"the row of edit_section159_55_choices.py occurs {len(at)} times, not once")
lines[at[0] + 1:at[0] + 1] = ROWS
text = "\n".join(lines)
out = text.replace("\n", "\r\n") if crlf else text
tmp = README + ".tmp"
with open(tmp, "wb") as fh:
    fh.write(out.encode("utf-8"))
os.replace(tmp, README)
print(f"{len(ROWS)} rows inserted after the row of edit_section159_55_choices.py ({'CRLF' if crlf else 'LF'})")
