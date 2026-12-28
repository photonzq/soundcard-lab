"""Finding 7 of notes/framework/android_aaudio_review.md, the app's part, as the user asked: the app's volume report names
the output device it read the volume for, and the engine takes it only while that device is still its open output, so
that a late report for the previous output cannot stand for the next one (the engine's part, dropping the report when
the device changes, is in edit_aaudio_review.py). scm_engine_report_output_volume gains the device id as its first
argument, through Bridge.reportOutputVolume and the JNI bridge; interfaces.md says so.

Exact replacements, each found once; a file that holds the new text already is left as it is. Line ends kept.

    python edit_volume_tag.py <repository root>
"""
import os
import sys

ROOT = sys.argv[1]

EDITS = {
    "engine/src/android_reports.h": [
        ("""void android_reports_set_volume(bool known, bool mute, double db, double scalar);
""",
         """// The volume the app read for output device device_id: taken only while that device is still the open output, so that a
// report for the output before never stands for the next one (android_aaudio_review.md, finding 7).
void android_reports_set_volume(int32_t device_id, bool known, bool mute, double db, double scalar);
"""),
    ],
    "engine/src/android_reports.cpp": [
        ("""void android_reports_set_volume(bool known, bool mute, double db, double scalar) {
    std::lock_guard<std::mutex> lock(g_mutex);
""",
         """void android_reports_set_volume(int32_t device_id, bool known, bool mute, double db, double scalar) {
    std::lock_guard<std::mutex> lock(g_mutex);
    if (device_id != g_output_device) return;  // a report for an output that is no longer open
"""),
    ],
    "engine/apps/engine_main.cpp": [
        ("""extern "C" void scm_engine_report_output_volume(int known, int mute, double db, double scalar) {
    android_reports_set_volume(known != 0, mute != 0, db, scalar);
""",
         """extern "C" void scm_engine_report_output_volume(int device_id, int known, int mute, double db, double scalar) {
    android_reports_set_volume(device_id, known != 0, mute != 0, db, scalar);
"""),
    ],
    "android/jni/scm_bridge.cpp": [
        ("""extern "C" JNIEXPORT jboolean JNICALL Java_scm_app_Bridge_reportOutputVolume(JNIEnv*, jclass, jboolean known,
                                                                            jboolean mute, jdouble db,
                                                                            jdouble scalar) {
    void* handle = nullptr;
    const auto fn = engine_function<void (*)(int, int, double, double)>("scm_engine_report_output_volume", &handle);
    if (fn != nullptr) fn(known ? 1 : 0, mute ? 1 : 0, db, scalar);
""",
         """extern "C" JNIEXPORT jboolean JNICALL Java_scm_app_Bridge_reportOutputVolume(JNIEnv*, jclass, jint device_id,
                                                                            jboolean known, jboolean mute, jdouble db,
                                                                            jdouble scalar) {
    void* handle = nullptr;
    const auto fn =
        engine_function<void (*)(int, int, int, double, double)>("scm_engine_report_output_volume", &handle);
    if (fn != nullptr) fn(static_cast<int>(device_id), known ? 1 : 0, mute ? 1 : 0, db, scalar);
"""),
    ],
    "android/src/scm/app/Bridge.java": [
        ("""     * 159.31): whether it is known, Android's mute, the level in dB and the index over the largest index. False unless
     * this process runs the engine.
     */
    static native boolean reportOutputVolume(boolean known, boolean mute, double db, double scalar);
""",
         """     * 159.31): the output device it was read for, whether it is known, Android's mute, the level in dB and the index
     * over the largest index. The engine takes it only while that device is still its open output. False unless this
     * process runs the engine.
     */
    static native boolean reportOutputVolume(int deviceId, boolean known, boolean mute, double db, double scalar);
"""),
    ],
    "android/src/scm/app/SystemReports.java": [
        ("""        if (device == null) {  // no output open, or Android lists no output device of that id
            Bridge.reportOutputVolume(false, false, 0, 0);
""",
         """        if (device == null) {  // no output open, or Android lists no output device of that id
            Bridge.reportOutputVolume(id, false, false, 0, 0);
"""),
        ("""            // (getStreamVolumeDb in AudioManager.java checks both): unknown until the next report.
            Bridge.reportOutputVolume(false, false, 0, 0);
""",
         """            // (getStreamVolumeDb in AudioManager.java checks both): unknown until the next report.
            Bridge.reportOutputVolume(id, false, false, 0, 0);
"""),
        ("""        if (Double.isNaN(db)) {
            Bridge.reportOutputVolume(false, false, 0, 0);
""",
         """        if (Double.isNaN(db)) {
            Bridge.reportOutputVolume(id, false, false, 0, 0);
"""),
        ("""        Bridge.reportOutputVolume(true, mute, db, max > 0 ? (double) index / max : 0);
""",
         """        Bridge.reportOutputVolume(id, true, mute, db, max > 0 ? (double) index / max : 0);
"""),
    ],
    "notes/framework/interfaces.md": [
        ("""- `void scm_engine_report_output_volume(int known, int mute, double db, double scalar)`: the volume of the media
  stream, which Android applies to the engine's output (usage media): `db` from `AudioManager.getStreamVolumeDb` for
  the stream's index on the type of the output's device (API 28), `scalar` the index over the largest index, `mute`
  from `isStreamMute` (API 23); `known` 0 where the app finds no output device.
""",
         """- `void scm_engine_report_output_volume(int device_id, int known, int mute, double db, double scalar)`: the volume of
  the media stream, which Android applies to the engine's output (usage media): `device_id` the output device it was
  read for, which the engine compares with its open output and otherwise ignores the report, `db` from
  `AudioManager.getStreamVolumeDb` for the stream's index on the type of the output's device (API 28), `scalar` the
  index over the largest index, `mute` from `isStreamMute` (API 23); `known` 0 where the app finds no output device.
  The engine drops the volume whenever its output device changes or closes (framework_plan.md, Section 159.56).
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
