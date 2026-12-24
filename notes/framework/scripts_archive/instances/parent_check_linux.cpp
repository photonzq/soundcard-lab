// Checks launcher.cpp's choice of the instance on Linux against live processes (framework_plan.md, Section 148.7),
// reading /proc and the directory mappings only, so that it can run beside a copy of the program in use:
// started_by_launcher counts the engine of a running launcher (its parent runs the program soundcardlab) as a
// launcher's, and not this check (whose parent is a shell), the launcher itself (its parent init or a shell), nor a
// process number that no process has; pick_instance, with a launcher's engine as instance 1, takes instance 2 with
// nothing to use. launcher.cpp is compiled into this file with its main renamed, so that its static functions
// themselves are checked:
//   g++ -std=c++20 -O1 -Dmain=launcher_main -I<repo>/launcher -I<repo>/engine/src parent_check_linux.cpp \
//       <repo>/engine/src/engine_dir.cpp <repo>/engine/src/platform_posix.cpp <repo>/engine/src/shm_posix.cpp \
//       -o parent_check -lpthread -lrt
// Run:  parent_check ENGINE_PID LAUNCHER_PID   (the engine of a running launcher, and that launcher)
#include "launcher.cpp"
#undef main

#include <cmath>

static int g_checks = 0, g_failed = 0;
static void check(const char* what, double value, double ref) {
    const bool ok = value == ref;
    ++g_checks;
    if (!ok) ++g_failed;
    std::printf("  %s %s: value %g, reference %g, error %g, tolerance 0\n", ok ? "ok  " : "FAIL", what, value, ref,
                std::fabs(value - ref));
}

int main(int argc, char** argv) {
    if (argc < 3) {
        std::printf("usage: parent_check ENGINE_PID LAUNCHER_PID\n");
        return 2;
    }
    const uint32_t engine = static_cast<uint32_t>(std::strtoul(argv[1], nullptr, 10));
    const uint32_t launcher = static_cast<uint32_t>(std::strtoul(argv[2], nullptr, 10));
    std::printf("started_by_launcher against live processes\n");
    check("a running launcher's engine (1 = a launcher's)", started_by_launcher(engine) ? 1 : 0, 1);
    check("this check, whose parent is a shell", started_by_launcher(static_cast<uint32_t>(getpid())) ? 1 : 0, 0);
    check("the launcher itself, whose parent is no launcher", started_by_launcher(launcher) ? 1 : 0, 0);
    check("a process number above pid_max's largest, 2^22", started_by_launcher(4194311u) ? 1 : 0, 0);
    std::printf("pick_instance with a launcher's engine as instance 1\n");
    check("instance 1's engine runs (1 = yes)", running_engine(1) == engine ? 1 : 0, 1);
    uint32_t reuse = 99;
    const unsigned k = pick_instance(16, &reuse);
    check("the instance taken", k, 2);
    check("  no engine to use (its process, 0 = none)", reuse, 0);
    std::printf("%d checks, %d failed\n", g_checks, g_failed);
    return g_failed == 0 ? 0 : 1;
}
