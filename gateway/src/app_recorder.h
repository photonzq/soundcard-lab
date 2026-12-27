// The app's recorder on Android (framework_plan.md, Section 159.24). Inside the app the gateway cannot start the
// recorder as a program of its own, beside an executable it does not have: the engine's service keeps one recorder
// service ready instead, idle in a process of its own and listening on an abstract socket, whose name the gateway's
// service passes in SCM_APP_RECORDER. A recording takes it: the request carries the recorder's arguments and its log's
// descriptor, the reply the recorder's process number, and the connection, kept open, says when the recorder has ended
// and with which exit code. The app records one recording at a time; while the recorder is taken, or in the moment
// after it ends before the next is ready, a start is refused. From adb's shell, where SCM_APP_RECORDER is not set, the
// gateway starts the recorder program as on Linux.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

#if defined(__ANDROID__)
// The messages between the gateway and the recorder's service, on a SOCK_SEQPACKET connection as the hub's
// (shm_android.cpp); the app's JNI bridge (android/jni/scm_bridge.cpp) includes this header for the other side.
namespace app_recorder_protocol {
constexpr uint32_t kRequest = 0x31434552;  // "REC1": the request, then the argument count, then the arguments
constexpr uint32_t kStarted = 1;           // the reply: the recorder's process number
constexpr uint32_t kEnded = 2;             // at the recorder's end: its exit code
constexpr size_t kRequestMax = 16384;      // a request's largest size, far above the arguments' few hundred bytes
struct Message {
    uint32_t what;
    uint32_t value;
};
}  // namespace app_recorder_protocol

// Whether this gateway runs in the app: its service sets SCM_APP_RECORDER to the recorder's socket name.
bool app_recorder_present();
// Hands a recording to the app's recorder: its process number, with *link the connection that tells its end; 0, with
// *error, when the recorder did not take it.
uint32_t app_recorder_start(const std::vector<std::string>& args, int log_fd, int* link, std::string* error);
// Whether the recorder still runs; once it has ended, false with *code its exit code (1 when its process ended without
// saying one).
bool app_recorder_running(int link, uint32_t* code);
void app_recorder_close(int link);
// Whether pid is the app's recorder process, by its process name ("<application id>:recorder").
bool app_recorder_process(int64_t pid);
#endif
