"""Plan Section 159.55, claims 1a and 1b: the recorder's arguments stay in the bridge as the bytes the gateway sent
(no Java string, whose JNI conversions take modified UTF-8), and the recorder's socket reads a request with a 3 s
timeout. Edits android/jni/scm_bridge.cpp, android/src/scm/app/Bridge.java and RecorderService.java; every anchor
must occur once, else nothing is written; each file keeps its line endings. Run from the repository's root."""
import sys
from pathlib import Path

EDITS = {
    "android/jni/scm_bridge.cpp": [
        ("#include <sys/socket.h>\n#include <sys/un.h>\n",
         "#include <sys/socket.h>\n#include <sys/time.h>\n#include <sys/un.h>\n"),
        ("""// The recorder's service: the gateway's connection, which hears the recorder's start and end, and the recording's log.
int g_link = -1;
int g_log = -1;
""",
         """// The recorder's service: the gateway's connection, which hears the recorder's start and end, the recording's log,
// and the recorder's arguments as the gateway sent them. The arguments stay here as bytes: JNI's string functions take
// and give modified UTF-8, which writes a character beyond the Basic Multilingual Plane as two three-byte surrogates,
// so that a folder's name holding one would reach the recorder changed (framework_plan.md, Section 159.55, claim 1a).
int g_link = -1;
int g_log = -1;
std::vector<std::string> g_args;
// How long the recorder's socket waits for a connection's request, as the engine's hub's clients wait for its reply
// (kRequestTimeoutMs, engine/src/shm_android.cpp): a connection that sends nothing in that time is closed, so that it
// cannot keep the recorder from the next recording (Section 159.55, claim 1b).
constexpr int kRecorderRequestTimeoutMs = 3000;
"""),
        ("""// The recorder's service, idle: listens on the abstract socket of that name until the gateway asks for a recording,
// then stops listening, so that the name is free until the next service, and returns the recorder's arguments; null
// when the socket cannot be opened, as when another process holds the name.
extern "C" JNIEXPORT jobjectArray JNICALL Java_scm_app_Bridge_waitRecorder(JNIEnv* env, jclass, jstring name) {""",
         """// The recorder's service, idle: listens on the abstract socket of that name until the gateway asks for a recording,
// then stops listening, so that the name is free until the next service, and keeps the recorder's arguments for
// runRecorder; false when the socket cannot be opened, as when another process holds the name.
extern "C" JNIEXPORT jboolean JNICALL Java_scm_app_Bridge_waitRecorder(JNIEnv* env, jclass, jstring name) {"""),
        ("""    if (n.empty() || n.size() + 1 > sizeof(addr.sun_path)) return nullptr;""",
         """    if (n.empty() || n.size() + 1 > sizeof(addr.sun_path)) return JNI_FALSE;"""),
        ("""    if (listener < 0) return nullptr;
    if (bind(listener, reinterpret_cast<sockaddr*>(&addr), addr_len) != 0 || listen(listener, 4) != 0) {
        close(listener);
        return nullptr;
    }""",
         """    if (listener < 0) return JNI_FALSE;
    if (bind(listener, reinterpret_cast<sockaddr*>(&addr), addr_len) != 0 || listen(listener, 4) != 0) {
        close(listener);
        return JNI_FALSE;
    }"""),
        ("""            if (errno == EINTR) continue;
            close(listener);
            return nullptr;
        }
        std::vector<char> buffer(kRequestMax);""",
         """            if (errno == EINTR) continue;
            close(listener);
            return JNI_FALSE;
        }
        const timeval wait{kRecorderRequestTimeoutMs / 1000, (kRecorderRequestTimeoutMs % 1000) * 1000};
        setsockopt(c, SOL_SOCKET, SO_RCVTIMEO, &wait, sizeof(wait));  // a request that does not come fails the read
        std::vector<char> buffer(kRequestMax);"""),
        ("""    close(listener);
    jobjectArray out = env->NewObjectArray(static_cast<jsize>(args.size()), env->FindClass("java/lang/String"), nullptr);
    for (size_t i = 0; i < args.size(); ++i) {
        jstring s = env->NewStringUTF(args[i].c_str());
        env->SetObjectArrayElement(out, static_cast<jsize>(i), s);
        env->DeleteLocalRef(s);
    }
    return out;
}""",
         """    close(listener);
    g_args = args;
    return JNI_TRUE;
}"""),
        ("""// The recorder's service, taken: answers the gateway with this process's number, runs the recorder with its output in
// the recording's log, and tells the gateway its exit code, which the gateway hears while it still listens.
extern "C" JNIEXPORT jint JNICALL Java_scm_app_Bridge_runRecorder(JNIEnv* env, jclass, jstring library, jstring entry,
                                                                 jobjectArray argv, jobjectArray environment) {""",
         """// The recorder's service, taken: answers the gateway with this process's number, runs the recorder with the arguments
// that waitRecorder kept and its output in the recording's log, and tells the gateway its exit code, which the gateway
// hears while it still listens.
extern "C" JNIEXPORT jint JNICALL Java_scm_app_Bridge_runRecorder(JNIEnv* env, jclass, jstring library, jstring entry,
                                                                 jobjectArray environment) {"""),
        ("""    const int code = call_entry(utf8(env, library), utf8(env, entry), utf8_array(env, argv));
    const Message ended{kEnded, static_cast<uint32_t>(code)};""",
         """    const int code = call_entry(utf8(env, library), utf8(env, entry), g_args);
    const Message ended{kEnded, static_cast<uint32_t>(code)};"""),
    ],
    "android/src/scm/app/Bridge.java": [
        ("""     * The recorder's service, idle: listens on the abstract socket of this name until the gateway asks for a recording,
     * and returns the recorder's arguments; null if the socket could not be opened (Section 159.24).
     */
    static native String[] waitRecorder(String socketName);""",
         """     * The recorder's service, idle: listens on the abstract socket of this name until the gateway asks for a recording,
     * and keeps the recorder's arguments in the bridge, as the bytes the gateway sent; false if the socket could not be
     * opened (Sections 159.24 and 159.55).
     */
    static native boolean waitRecorder(String socketName);"""),
        ("""     * The recorder's service, taken: tells the gateway this process's number, runs the recorder's entry function with
     * its output in the recording's log, which came with the request, and tells the gateway its exit status.
     */
    static native int runRecorder(String library, String entry, String[] argv, String[] environment);""",
         """     * The recorder's service, taken: tells the gateway this process's number, runs the recorder's entry function with
     * the arguments that waitRecorder kept and its output in the recording's log, which came with the request, and tells
     * the gateway its exit status.
     */
    static native int runRecorder(String library, String entry, String[] environment);"""),
    ],
    "android/src/scm/app/RecorderService.java": [
        ("""        final String[] args = Bridge.waitRecorder(SOCKET);
        if (args == null) {""",
         """        if (!Bridge.waitRecorder(SOCKET)) {"""),
        ("""        final int status = Bridge.runRecorder("librecorder.so", "scm_recorder_main", args, files.environment());""",
         """        final int status = Bridge.runRecorder("librecorder.so", "scm_recorder_main", files.environment());"""),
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
