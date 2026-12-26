// platform.h on Windows.
#include "platform.h"

#include <cstdio>
#include <cstring>
#include <cwchar>
#include <string>

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <objbase.h>

static std::atomic<int>* g_stop_flag = nullptr;

static BOOL WINAPI on_ctrl(DWORD event) {
    if (g_stop_flag != nullptr) g_stop_flag->store(1);
    // Closing the console window, logging off or shutting down ends the process as soon as this handler returns, before
    // the engine has ramped its output down and put back the endpoints' settings. The handler waits instead: main's
    // return ends the process, and this thread with it, once the engine has stopped as on Ctrl+C (Windows ends it
    // anyway after its time-out of about 5 s).
    if (event == CTRL_CLOSE_EVENT || event == CTRL_LOGOFF_EVENT || event == CTRL_SHUTDOWN_EVENT) Sleep(INFINITE);
    return TRUE;
}

const char* plat_name_prefix() { return "Local\\scm"; }

uint32_t plat_pid() { return GetCurrentProcessId(); }

uint64_t plat_utc_100ns() {
    FILETIME ft;
    GetSystemTimePreciseAsFileTime(&ft);
    return (uint64_t{ft.dwHighDateTime} << 32) | ft.dwLowDateTime;
}

uint64_t plat_monotonic_100ns() {
    static const uint64_t freq = [] {
        LARGE_INTEGER f;
        QueryPerformanceFrequency(&f);
        return static_cast<uint64_t>(f.QuadPart);
    }();
    LARGE_INTEGER c;
    QueryPerformanceCounter(&c);
    const uint64_t t = static_cast<uint64_t>(c.QuadPart);
    return (t / freq) * 10000000ull + (t % freq) * 10000000ull / freq;
}

void plat_local_time(unsigned* hour, unsigned* minute, unsigned* second) {
    SYSTEMTIME st = {};
    GetLocalTime(&st);
    *hour = st.wHour;
    *minute = st.wMinute;
    *second = st.wSecond;
}

void plat_local_clock(uint64_t utc_100ns, unsigned* hour, unsigned* minute, unsigned* second, unsigned* millisecond) {
    FILETIME ft;
    ft.dwLowDateTime = static_cast<DWORD>(utc_100ns & 0xFFFFFFFFu);
    ft.dwHighDateTime = static_cast<DWORD>(utc_100ns >> 32);
    SYSTEMTIME utc = {}, local = {};
    // the time zone's rule for that moment (daylight saving included); UTC itself should the conversion fail
    if (!FileTimeToSystemTime(&ft, &utc) || !SystemTimeToTzSpecificLocalTime(nullptr, &utc, &local)) local = utc;
    *hour = local.wHour;
    *minute = local.wMinute;
    *second = local.wSecond;
    *millisecond = local.wMilliseconds;
}

void plat_sleep_ms(uint32_t ms) { Sleep(ms); }

void plat_sleep_ms_precise(uint32_t ms) {
    // one timer per thread that waits, for the process's life (Windows 10 1803 and later have high-resolution timers)
    thread_local HANDLE timer =
        CreateWaitableTimerExW(nullptr, nullptr, CREATE_WAITABLE_TIMER_HIGH_RESOLUTION, TIMER_ALL_ACCESS);
    LARGE_INTEGER due;
    due.QuadPart = -static_cast<LONGLONG>(ms) * 10000;  // relative, in 100 ns
    if (timer == nullptr || !SetWaitableTimer(timer, &due, 0, nullptr, nullptr, FALSE)) {
        Sleep(ms);
        return;
    }
    WaitForSingleObject(timer, INFINITE);
}

bool plat_process_alive(uint32_t pid) {
    HANDLE h = OpenProcess(SYNCHRONIZE, FALSE, pid);
    if (h == nullptr) return false;
    const bool alive = WaitForSingleObject(h, 0) == WAIT_TIMEOUT;
    CloseHandle(h);
    return alive;
}

int plat_lock_take(const char* name, char* err, size_t errlen) {
    wchar_t w[128];
    if (!plat_utf8_to_wide(name, w, 128)) {
        std::snprintf(err, errlen, "the instance's lock name %s is too long", name);
        return -1;
    }
    HANDLE h = CreateMutexW(nullptr, FALSE, w);
    if (h == nullptr) {
        std::snprintf(err, errlen, "the instance's lock %s could not be made (Windows error %lu)", name,
                      GetLastError());
        return -1;
    }
    for (int i = 0; i < 5; ++i) {
        const DWORD r = WaitForSingleObject(h, 0);
        if (r == WAIT_OBJECT_0 || r == WAIT_ABANDONED) {  // abandoned: an engine before this one ended holding it
            // owned by this thread, its handle open, until the process ends; the event marks the holder
            wchar_t ev[160];
            std::swprintf(ev, 160, L"%ls-%lu", w, static_cast<unsigned long>(GetCurrentProcessId()));
            CreateEventW(nullptr, TRUE, TRUE, ev);  // kept open until the process ends
            return 1;
        }
        if (r != WAIT_TIMEOUT) {
            std::snprintf(err, errlen, "the instance's lock %s could not be taken (Windows error %lu)", name,
                          GetLastError());
            CloseHandle(h);
            return -1;
        }
        Sleep(20);
    }
    CloseHandle(h);
    return 0;
}

bool plat_lock_held(const char* name) {
    wchar_t w[128];
    if (!plat_utf8_to_wide(name, w, 128)) return false;
    HANDLE h = OpenMutexW(SYNCHRONIZE | MUTEX_MODIFY_STATE, FALSE, w);
    if (h == nullptr) return false;  // no such mutex: no engine has it
    const DWORD r = WaitForSingleObject(h, 0);
    if (r == WAIT_OBJECT_0 || r == WAIT_ABANDONED) ReleaseMutex(h);
    CloseHandle(h);
    return r == WAIT_TIMEOUT;
}

bool plat_lock_taken_by(const char* name, uint32_t pid) {
    wchar_t w[128], ev[160];
    if (!plat_utf8_to_wide(name, w, 128)) return false;
    std::swprintf(ev, 160, L"%ls-%lu", w, static_cast<unsigned long>(pid));
    HANDLE h = OpenEventW(SYNCHRONIZE, FALSE, ev);
    if (h == nullptr) return false;
    CloseHandle(h);
    return true;
}

bool plat_init(std::atomic<int>* stop, char* err, size_t errlen) {
    g_stop_flag = stop;
    SetConsoleOutputCP(CP_UTF8);
    SetConsoleCtrlHandler(on_ctrl, TRUE);
    if (FAILED(CoInitializeEx(nullptr, COINIT_MULTITHREADED))) {
        std::snprintf(err, errlen, "COM initialisation failed");
        return false;
    }
    return true;
}

void plat_done() { CoUninitialize(); }

void plat_thread_begin() { CoInitializeEx(nullptr, COINIT_MULTITHREADED); }

void plat_thread_end() { CoUninitialize(); }

bool plat_utf8_to_wide(const char* s, wchar_t* out, size_t n) {
    out[0] = 0;
    if (s == nullptr || s[0] == 0) return false;
    if (MultiByteToWideChar(CP_UTF8, 0, s, -1, out, static_cast<int>(n)) <= 0) {
        out[0] = 0;
        return false;
    }
    return true;
}

void plat_wide_to_utf8(const wchar_t* w, char* out, size_t n) {
    out[0] = 0;
    if (w == nullptr || w[0] == 0) return;
    const int need = WideCharToMultiByte(CP_UTF8, 0, w, -1, nullptr, 0, nullptr, nullptr);
    if (need <= 0) return;
    std::string s(static_cast<size_t>(need), '\0');
    if (WideCharToMultiByte(CP_UTF8, 0, w, -1, s.data(), need, nullptr, nullptr) <= 0) return;
    size_t k = std::strlen(s.c_str());
    if (k >= n) {  // cut at a whole character: not inside a sequence's continuation bytes
        k = n - 1;
        while (k > 0 && (static_cast<unsigned char>(s[k]) & 0xC0) == 0x80) --k;
    }
    std::memcpy(out, s.data(), k);
    out[k] = 0;
}
