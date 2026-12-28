// The JNI calls between the app's services and the programs (framework_plan.md, Sections 159.10, 159.23, 159.24 and
// 159.31). A service process loads this library, libscmbridge.so, and through it runs its program: the program's
// library (libengine.so, libgateway.so, librecorder.so) is opened by name from the app's own native libraries, its
// entry function (scm_engine_main, scm_gateway_main, scm_recorder_main) is called on the service's thread with the
// arguments the service built, and its standard output and error go into its log: the program's log file, which the
// activity shows as the console, or for the recorder the recording's own log, which the gateway opened. The stop calls
// the program's stop function (scm_engine_stop, scm_gateway_stop), which does what SIGINT and SIGTERM do from a shell.
// The recorder's service waits, idle, for the gateway's request on an abstract socket (app_recorder.h). The engine's
// service also reports into the engine what only Java can read (interfaces.md, Section 27.7). The programs themselves
// know nothing of Java.
#include <jni.h>

#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <stddef.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <sys/un.h>
#include <unistd.h>

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "app_recorder.h"  // gateway/src: the messages between the gateway and the recorder's service

namespace {

std::string utf8(JNIEnv* env, jstring s) {
    if (s == nullptr) return std::string();
    const char* c = env->GetStringUTFChars(s, nullptr);
    std::string out(c != nullptr ? c : "");
    if (c != nullptr) env->ReleaseStringUTFChars(s, c);
    return out;
}

std::vector<std::string> utf8_array(JNIEnv* env, jobjectArray a) {
    std::vector<std::string> out;
    const jsize n = a != nullptr ? env->GetArrayLength(a) : 0;
    for (jsize i = 0; i < n; ++i) {
        jstring s = static_cast<jstring>(env->GetObjectArrayElement(a, i));
        out.push_back(utf8(env, s));
        env->DeleteLocalRef(s);
    }
    return out;
}

// NAME=value pairs: the folders the programs take from their environment (HOME, TMPDIR), set in this process before
// the program reads them.
void set_environment(JNIEnv* env, jobjectArray environment) {
    for (const std::string& pair : utf8_array(env, environment)) {
        const size_t eq = pair.find('=');
        if (eq != std::string::npos && eq > 0) setenv(pair.substr(0, eq).c_str(), pair.substr(eq + 1).c_str(), 1);
    }
}

// The program's standard output and error into the log's descriptor, standard input from /dev/null. Standard output
// becomes line-buffered, as on a terminal, so that a line shows when it is printed rather than when a buffer fills.
void redirect_output(int log_fd) {
    std::fflush(stdout);
    std::fflush(stderr);
    if (log_fd >= 0) {
        dup2(log_fd, STDOUT_FILENO);
        dup2(log_fd, STDERR_FILENO);
        close(log_fd);
    }
    const int in = open("/dev/null", O_RDONLY | O_CLOEXEC);
    if (in >= 0) {
        dup2(in, STDIN_FILENO);
        close(in);
    }
    std::setvbuf(stdout, nullptr, _IOLBF, 0);
    std::setvbuf(stderr, nullptr, _IONBF, 0);
}

// Opens the program's library and calls its entry function with these arguments: its exit status, or 127 when the
// library or the function is missing, with the reason on the standard error.
int call_entry(const std::string& lib, const std::string& fn, std::vector<std::string> args) {
    void* handle = dlopen(lib.c_str(), RTLD_NOW);
    if (handle == nullptr) {
        std::fprintf(stderr, "The app could not load %s: %s\n", lib.c_str(), dlerror());
        return 127;
    }
    using EntryFunction = int (*)(int, char**);
    const auto main_fn = reinterpret_cast<EntryFunction>(dlsym(handle, fn.c_str()));
    if (main_fn == nullptr) {
        std::fprintf(stderr, "The app found no %s in %s: %s\n", fn.c_str(), lib.c_str(), dlerror());
        return 127;
    }
    std::vector<char*> ptrs;
    for (std::string& a : args) ptrs.push_back(&a[0]);
    ptrs.push_back(nullptr);
    const int code = main_fn(static_cast<int>(args.size()), ptrs.data());
    std::fflush(stdout);
    std::fflush(stderr);
    return code;  // the library stays loaded: the service ends its process after the program, as Section 159.10 asks
}

// The recorder's service: the gateway's connection, which hears the recorder's start and end, the recording's log,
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

}  // namespace

extern "C" JNIEXPORT jint JNICALL Java_scm_app_Bridge_run(JNIEnv* env, jclass, jstring library, jstring entry,
                                                         jobjectArray argv, jstring log_path, jobjectArray environment) {
    set_environment(env, environment);
    // appended: the service starts each run with an empty file
    redirect_output(open(utf8(env, log_path).c_str(), O_WRONLY | O_CREAT | O_APPEND | O_CLOEXEC, 0600));
    return call_entry(utf8(env, library), utf8(env, entry), utf8_array(env, argv));
}

extern "C" JNIEXPORT jboolean JNICALL Java_scm_app_Bridge_stop(JNIEnv* env, jclass, jstring library, jstring entry) {
    const std::string lib = utf8(env, library);
    const std::string fn = utf8(env, entry);
    void* handle = dlopen(lib.c_str(), RTLD_NOW | RTLD_NOLOAD);  // only a program this process runs
    if (handle == nullptr) return JNI_FALSE;
    using StopFunction = void (*)();
    const auto stop_fn = reinterpret_cast<StopFunction>(dlsym(handle, fn.c_str()));
    if (stop_fn != nullptr) stop_fn();
    dlclose(handle);  // the reference RTLD_NOLOAD took; the program's own stays
    return stop_fn != nullptr ? JNI_TRUE : JNI_FALSE;
}

// The app's reports into the engine (framework_plan.md, Sections 159.31 and 159.34; interfaces.md, Section 27.7): the
// calls that libengine.so exports for what only Java can read on Android. As the stop, they are found only while this
// process runs the engine; any thread may make them at any time of the run, before it and after it, since the engine
// keeps the reports in storage of its own that lasts as long as the process (android_reports.cpp).
namespace {

// The engine's exported function of this name, with the reference that RTLD_NOLOAD took in *handle (to be closed after
// the call); null while this process has not loaded the engine.
template <typename Function>
Function engine_function(const char* name, void** handle) {
    *handle = dlopen("libengine.so", RTLD_NOW | RTLD_NOLOAD);
    return *handle != nullptr ? reinterpret_cast<Function>(dlsym(*handle, name)) : nullptr;
}

}  // namespace

extern "C" JNIEXPORT jboolean JNICALL Java_scm_app_Bridge_reportOutputVolume(JNIEnv*, jclass, jint device_id,
                                                                            jboolean known, jboolean mute, jdouble db,
                                                                            jdouble scalar) {
    void* handle = nullptr;
    const auto fn =
        engine_function<void (*)(int, int, int, double, double)>("scm_engine_report_output_volume", &handle);
    if (fn != nullptr) fn(static_cast<int>(device_id), known ? 1 : 0, mute ? 1 : 0, db, scalar);
    if (handle != nullptr) dlclose(handle);  // the reference RTLD_NOLOAD took; the engine's own stays
    return fn != nullptr ? JNI_TRUE : JNI_FALSE;
}

extern "C" JNIEXPORT jboolean JNICALL Java_scm_app_Bridge_reportInputEffects(JNIEnv* env, jclass, jboolean known,
                                                                            jstring tags, jboolean silenced) {
    void* handle = nullptr;
    const auto fn = engine_function<void (*)(int, const char*, int)>("scm_engine_report_input_effects", &handle);
    if (fn != nullptr) fn(known ? 1 : 0, utf8(env, tags).c_str(), silenced ? 1 : 0);
    if (handle != nullptr) dlclose(handle);
    return fn != nullptr ? JNI_TRUE : JNI_FALSE;
}

// The devices of one direction as standard UTF-8 bytes, which Java gives with String.getBytes: JNI's own strings are
// modified UTF-8, which writes a character beyond the Basic Multilingual Plane as two three-byte surrogates. The bytes
// go into a vector, zero-terminated: std::string's resize would link libc++'s string.cpp in whole.
extern "C" JNIEXPORT jboolean JNICALL Java_scm_app_Bridge_reportDevices(JNIEnv* env, jclass, jboolean capture,
                                                                       jbyteArray utf8_lines) {
    const jsize n = utf8_lines != nullptr ? env->GetArrayLength(utf8_lines) : 0;
    std::vector<char> lines(static_cast<size_t>(n) + 1, 0);
    if (n > 0) env->GetByteArrayRegion(utf8_lines, 0, n, reinterpret_cast<jbyte*>(lines.data()));
    void* handle = nullptr;
    const auto fn = engine_function<void (*)(int, const char*)>("scm_engine_report_devices", &handle);
    if (fn != nullptr) fn(capture ? 1 : 0, lines.data());
    if (handle != nullptr) dlclose(handle);
    return fn != nullptr ? JNI_TRUE : JNI_FALSE;
}

extern "C" JNIEXPORT jint JNICALL Java_scm_app_Bridge_outputDeviceId(JNIEnv*, jclass) {
    void* handle = nullptr;
    const auto fn = engine_function<int (*)()>("scm_engine_output_device_id", &handle);
    const int id = fn != nullptr ? fn() : 0;
    if (handle != nullptr) dlclose(handle);
    return id;
}

// The gateway's announcement through the app (framework_plan.md, Section 159.37; interfaces.md, Section 27.8): the
// calls that libgateway.so exports, found only while this process runs the gateway, as its stop is. Names go both ways
// as standard UTF-8 bytes, for the reason given at reportDevices.
namespace {

template <typename Function>
Function gateway_function(const char* name, void** handle) {
    *handle = dlopen("libgateway.so", RTLD_NOW | RTLD_NOLOAD);
    return *handle != nullptr ? reinterpret_cast<Function>(dlsym(*handle, name)) : nullptr;
}

std::vector<char> utf8_bytes(JNIEnv* env, jbyteArray a) {
    const jsize n = a != nullptr ? env->GetArrayLength(a) : 0;
    std::vector<char> out(static_cast<size_t>(n) + 1, 0);
    if (n > 0) env->GetByteArrayRegion(a, 0, n, reinterpret_cast<jbyte*>(out.data()));
    return out;
}

}  // namespace

// The request standing: the port, a tab and the instance name, as UTF-8; null while there is none.
extern "C" JNIEXPORT jbyteArray JNICALL Java_scm_app_Bridge_gatewayAnnounceRequest(JNIEnv* env, jclass) {
    void* handle = nullptr;
    const auto fn = gateway_function<int (*)(char*, int)>("scm_gateway_announce_request", &handle);
    char name[256] = {};
    const int port = fn != nullptr ? fn(name, static_cast<int>(sizeof(name))) : 0;
    if (handle != nullptr) dlclose(handle);
    if (port <= 0) return nullptr;
    char line[300];
    const int n = std::snprintf(line, sizeof(line), "%d\t%s", port, name);
    if (n <= 0 || n >= static_cast<int>(sizeof(line))) return nullptr;
    jbyteArray out = env->NewByteArray(n);
    if (out != nullptr) env->SetByteArrayRegion(out, 0, n, reinterpret_cast<const jbyte*>(line));
    return out;
}

// The registration's outcome: kind 1, the name announced (got); kind 2, the reason it failed. False unless this
// process runs the gateway.
extern "C" JNIEXPORT jboolean JNICALL Java_scm_app_Bridge_gatewayAnnounceOutcome(JNIEnv* env, jclass, jint kind,
                                                                                jbyteArray got, jbyteArray reason) {
    const std::vector<char> g = utf8_bytes(env, got);
    const std::vector<char> r = utf8_bytes(env, reason);
    void* handle = nullptr;
    const auto fn = gateway_function<void (*)(int, const char*, const char*)>("scm_gateway_announce_outcome", &handle);
    if (fn != nullptr) fn(static_cast<int>(kind), g.data(), r.data());
    if (handle != nullptr) dlclose(handle);
    return fn != nullptr ? JNI_TRUE : JNI_FALSE;
}

// The recorder's service, idle: listens on the abstract socket of that name until the gateway asks for a recording,
// then stops listening, so that the name is free until the next service, and keeps the recorder's arguments for
// runRecorder; false when the socket cannot be opened, as when another process holds the name.
extern "C" JNIEXPORT jboolean JNICALL Java_scm_app_Bridge_waitRecorder(JNIEnv* env, jclass, jstring name) {
    using namespace app_recorder_protocol;
    const std::string n = utf8(env, name);
    sockaddr_un addr{};
    addr.sun_family = AF_UNIX;
    if (n.empty() || n.size() + 1 > sizeof(addr.sun_path)) return JNI_FALSE;
    std::memcpy(addr.sun_path + 1, n.data(), n.size());  // the abstract namespace: a null byte first
    const auto addr_len = static_cast<socklen_t>(offsetof(sockaddr_un, sun_path) + 1 + n.size());
    const int listener = socket(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0);
    if (listener < 0) return JNI_FALSE;
    if (bind(listener, reinterpret_cast<sockaddr*>(&addr), addr_len) != 0 || listen(listener, 4) != 0) {
        close(listener);
        return JNI_FALSE;
    }
    std::vector<std::string> args;
    for (;;) {
        const int c = accept4(listener, nullptr, nullptr, SOCK_CLOEXEC);
        if (c < 0) {
            if (errno == EINTR) continue;
            close(listener);
            return JNI_FALSE;
        }
        const timeval wait{kRecorderRequestTimeoutMs / 1000, (kRecorderRequestTimeoutMs % 1000) * 1000};
        setsockopt(c, SOL_SOCKET, SO_RCVTIMEO, &wait, sizeof(wait));  // a request that does not come fails the read
        std::vector<char> buffer(kRequestMax);
        char control[CMSG_SPACE(sizeof(int))] = {};
        iovec iov{buffer.data(), buffer.size()};
        msghdr msg{};
        msg.msg_iov = &iov;
        msg.msg_iovlen = 1;
        msg.msg_control = control;
        msg.msg_controllen = sizeof(control);
        const ssize_t got = recvmsg(c, &msg, MSG_CMSG_CLOEXEC);
        int fd = -1;
        for (cmsghdr* h = CMSG_FIRSTHDR(&msg); h != nullptr; h = CMSG_NXTHDR(&msg, h)) {
            if (h->cmsg_level == SOL_SOCKET && h->cmsg_type == SCM_RIGHTS) std::memcpy(&fd, CMSG_DATA(h), sizeof(int));
        }
        uint32_t head[2] = {0, 0};
        if (got >= static_cast<ssize_t>(sizeof(head))) std::memcpy(head, buffer.data(), sizeof(head));
        args.clear();
        for (size_t i = sizeof(head); got > 0 && i < static_cast<size_t>(got);) {
            const char* s = buffer.data() + i;
            const size_t len = strnlen(s, static_cast<size_t>(got) - i);
            args.emplace_back(s, len);
            i += len + 1;
        }
        if (head[0] == kRequest && fd >= 0 && !args.empty() && args.size() == head[1]) {
            g_link = c;
            g_log = fd;
            break;
        }
        if (fd >= 0) close(fd);  // not a recording's request: wait for the next
        close(c);
    }
    close(listener);
    g_args = args;
    return JNI_TRUE;
}

// The recorder's service, taken: answers the gateway with this process's number, runs the recorder with the arguments
// that waitRecorder kept and its output in the recording's log, and tells the gateway its exit code, which the gateway
// hears while it still listens.
extern "C" JNIEXPORT jint JNICALL Java_scm_app_Bridge_runRecorder(JNIEnv* env, jclass, jstring library, jstring entry,
                                                                 jobjectArray environment) {
    using namespace app_recorder_protocol;
    set_environment(env, environment);
    redirect_output(g_log);
    g_log = -1;
    const Message started{kStarted, static_cast<uint32_t>(getpid())};
    send(g_link, &started, sizeof(started), MSG_NOSIGNAL);
    const int code = call_entry(utf8(env, library), utf8(env, entry), g_args);
    const Message ended{kEnded, static_cast<uint32_t>(code)};
    send(g_link, &ended, sizeof(ended), MSG_NOSIGNAL);  // a gateway that no longer listens makes this fail, harmlessly
    close(g_link);
    g_link = -1;
    return code;
}
