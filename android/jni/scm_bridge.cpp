// The JNI calls between the app's services and the programs (framework_plan.md, Sections 159.10 and 159.23). A
// service process loads this library, libscmbridge.so, and through it runs its program: the program's library
// (libengine.so, libgateway.so) is opened by name from the app's own native libraries, its entry function
// (scm_engine_main, scm_gateway_main) is called on the service's thread with the arguments the service built, and its
// standard output and error go into the program's log file, which the activity shows as the console. The stop calls
// the program's stop function (scm_engine_stop, scm_gateway_stop), which does what SIGINT and SIGTERM do from a shell.
// The programs themselves know nothing of Java.
#include <jni.h>

#include <dlfcn.h>
#include <fcntl.h>
#include <unistd.h>

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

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

// The program's standard output and error into its log (appended: the service starts each run with an empty file),
// standard input from /dev/null. Standard output becomes line-buffered, as on a terminal, so that the console shows
// each line when it is printed rather than when a buffer fills.
void redirect_output(const std::string& log_path) {
    std::fflush(stdout);
    std::fflush(stderr);
    const int fd = open(log_path.c_str(), O_WRONLY | O_CREAT | O_APPEND | O_CLOEXEC, 0600);
    if (fd >= 0) {
        dup2(fd, STDOUT_FILENO);
        dup2(fd, STDERR_FILENO);
        close(fd);
    }
    const int in = open("/dev/null", O_RDONLY | O_CLOEXEC);
    if (in >= 0) {
        dup2(in, STDIN_FILENO);
        close(in);
    }
    std::setvbuf(stdout, nullptr, _IOLBF, 0);
    std::setvbuf(stderr, nullptr, _IONBF, 0);
}

}  // namespace

extern "C" JNIEXPORT jint JNICALL Java_scm_app_Bridge_run(JNIEnv* env, jclass, jstring library, jstring entry,
                                                         jobjectArray argv, jstring log_path, jobjectArray environment) {
    const std::string lib = utf8(env, library);
    const std::string fn = utf8(env, entry);
    // NAME=value pairs: the folders the programs take from their environment (HOME, TMPDIR), set in this process before
    // the program reads them.
    for (const std::string& pair : utf8_array(env, environment)) {
        const size_t eq = pair.find('=');
        if (eq != std::string::npos && eq > 0) setenv(pair.substr(0, eq).c_str(), pair.substr(eq + 1).c_str(), 1);
    }
    redirect_output(utf8(env, log_path));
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
    std::vector<std::string> args = utf8_array(env, argv);
    std::vector<char*> ptrs;
    for (std::string& a : args) ptrs.push_back(&a[0]);
    ptrs.push_back(nullptr);
    const int code = main_fn(static_cast<int>(args.size()), ptrs.data());
    std::fflush(stdout);
    std::fflush(stderr);
    return code;  // the library stays loaded: the service ends its process after the program, as Section 159.10 asks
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
