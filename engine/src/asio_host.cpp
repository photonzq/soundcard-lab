// The ASIO host (asio_host.h; framework_plan.md, Section 110).
#include "asio_host.h"

#include <cstdio>
#include <cstring>

#include <windows.h>
#include <objbase.h>  // the COM declarations the SDK's headers use, which WIN32_LEAN_AND_MEAN leaves out of windows.h

#include "asiosys.h"  // first: the platform's definitions for asio.h
#include "asio.h"
#include "host/asiodrivers.h"

// host/asiodrivers.cpp defines these without declaring them in a header.
extern AsioDrivers* asioDrivers;
bool loadAsioDriver(char* name);

// ---- the control thread -------------------------------------------------------------------------------------------

namespace {

// A function to run on the control thread. Posted to its window, not to the thread, so that a modal loop that a
// driver runs on this thread (its settings window) still dispatches it.
constexpr UINT kRunMessage = WM_APP + 1;
struct RunTask {
    const std::function<void()>* f;
    HANDLE done;
};

LRESULT CALLBACK control_window_proc(HWND h, UINT m, WPARAM w, LPARAM l) {
    if (m == kRunMessage) {
        RunTask* t = reinterpret_cast<RunTask*>(l);
        (*t->f)();
        SetEvent(t->done);
        return 0;
    }
    return DefWindowProcW(h, m, w, l);
}

}  // namespace

unsigned long __stdcall AsioControl::main(void* p) {
    AsioControl* self = static_cast<AsioControl*>(p);
    const HRESULT hr = CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED);
    if (FAILED(hr)) {
        std::snprintf(self->why_, sizeof(self->why_), "CoInitializeEx (single-threaded apartment): 0x%08lx",
                      static_cast<unsigned long>(hr));
        SetEvent(self->ready_);
        return 1;
    }
    WNDCLASSW wc = {};
    wc.lpfnWndProc = control_window_proc;
    wc.hInstance = GetModuleHandleW(nullptr);
    wc.lpszClassName = L"scm-asio-control";
    RegisterClassW(&wc);  // a second start finds it registered already
    // A top-level window that is never shown: some drivers own their settings window by it.
    HWND hwnd = CreateWindowExW(0, wc.lpszClassName, L"ASIO control", WS_OVERLAPPEDWINDOW, 0, 0, 0, 0, nullptr, nullptr,
                                wc.hInstance, nullptr);
    if (hwnd == nullptr) {
        std::snprintf(self->why_, sizeof(self->why_), "CreateWindowEx: error %lu", GetLastError());
        CoUninitialize();
        SetEvent(self->ready_);
        return 1;
    }
    self->hwnd_ = hwnd;
    self->ok_ = true;
    SetEvent(self->ready_);
    MSG msg;
    while (GetMessageW(&msg, nullptr, 0, 0) > 0) {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
    DestroyWindow(hwnd);
    CoUninitialize();
    return 0;
}

bool AsioControl::start(char* err, size_t errlen) {
    if (thread_ != nullptr) return ok_;
    ready_ = CreateEventW(nullptr, TRUE, FALSE, nullptr);
    DWORD tid = 0;
    thread_ = CreateThread(nullptr, 0, &AsioControl::main, this, 0, &tid);
    if (thread_ == nullptr) {
        std::snprintf(err, errlen, "CreateThread: error %lu", GetLastError());
        CloseHandle(ready_);
        ready_ = nullptr;
        return false;
    }
    tid_ = tid;
    WaitForSingleObject(ready_, INFINITE);
    if (!ok_) {
        std::snprintf(err, errlen, "the ASIO control thread did not start: %s", why_);
        WaitForSingleObject(thread_, INFINITE);
        CloseHandle(thread_);
        CloseHandle(ready_);
        thread_ = ready_ = nullptr;
        return false;
    }
    return true;
}

void AsioControl::run(const std::function<void()>& f) {
    if (!ok_) return;
    if (GetCurrentThreadId() == tid_) {
        f();
        return;
    }
    RunTask t = {&f, CreateEventW(nullptr, FALSE, FALSE, nullptr)};
    while (!PostMessageW(static_cast<HWND>(hwnd_), kRunMessage, 0, reinterpret_cast<LPARAM>(&t))) Sleep(1);
    WaitForSingleObject(t.done, INFINITE);
    CloseHandle(t.done);
}

void AsioControl::stop() {
    if (thread_ == nullptr) return;
    if (ok_) PostThreadMessageW(tid_, WM_QUIT, 0, 0);
    WaitForSingleObject(thread_, INFINITE);
    CloseHandle(thread_);
    CloseHandle(ready_);
    thread_ = ready_ = nullptr;
    hwnd_ = nullptr;
    ok_ = false;
}

void asio_pump_messages(uint32_t ms) {
    const ULONGLONG end = GetTickCount64() + ms;
    for (;;) {
        const ULONGLONG now = GetTickCount64();
        if (now >= end) return;
        MsgWaitForMultipleObjects(0, nullptr, FALSE, static_cast<DWORD>(end - now), QS_ALLINPUT);
        MSG msg;
        while (PeekMessageW(&msg, nullptr, 0, 0, PM_REMOVE)) {
            if (msg.message == WM_QUIT) {
                PostQuitMessage(static_cast<int>(msg.wParam));  // for the thread's own loop
                return;
            }
            TranslateMessage(&msg);
            DispatchMessageW(&msg);
        }
    }
}

// ---- the driver ---------------------------------------------------------------------------------------------------

static void ensure_list() {
    if (asioDrivers == nullptr) asioDrivers = new AsioDrivers();  // the SDK's one list, read from the registry
}

std::vector<std::string> asio_driver_names() {
    ensure_list();
    std::vector<std::string> out;
    const int32_t n = asioDrivers->asioGetNumDev();
    for (int32_t i = 0; i < n; ++i) {
        char name[kASIODriverNameLength] = {};
        if (asioDrivers->asioGetDriverName(i, name, kASIODriverNameLength) == S_OK) out.emplace_back(name);
    }
    return out;
}

bool asio_load(const char* name, void* hwnd, AsioDesc* d, char* err, size_t errlen) {
    ensure_list();
    char n[kASIODriverNameLength] = {};
    std::snprintf(n, sizeof(n), "%s", name);
    if (!loadAsioDriver(n)) {
        std::snprintf(err, errlen, "the ASIO driver \"%s\" is not registered or could not be created", name);
        return false;
    }
    ASIODriverInfo info = {};
    info.asioVersion = 2;
    info.sysRef = hwnd;
    const ASIOError e = ASIOInit(&info);
    if (e != ASE_OK) {
        info.errorMessage[kASIOErrorMessageLength - 1] = 0;
        std::snprintf(err, errlen, "ASIOInit of \"%s\": %s (%s)", name, asio_error_name(e), info.errorMessage);
        asioDrivers->removeCurrentDriver();  // ASIOInit forgets a driver that failed without releasing it
        return false;
    }
    if (d != nullptr) {
        info.name[kASIODriverNameLength - 1] = 0;
        std::snprintf(d->name, sizeof(d->name), "%s", info.name);
        d->driver_version = info.driverVersion;
    }
    return true;
}

void asio_unload() { ASIOExit(); }

const double kAsioProbeRates[] = {8000,   11025,  16000,  22050,  32000,  44100,  48000,  88200,
                                  96000,  176400, 192000, 352800, 384000, 705600, 768000};
const size_t kAsioProbeRateCount = sizeof(kAsioProbeRates) / sizeof(kAsioProbeRates[0]);

static bool failed(const char* what, ASIOError e, char* err, size_t errlen) {
    std::snprintf(err, errlen, "%s: %s", what, asio_error_name(e));
    return false;
}

bool asio_describe(AsioDesc* d, char* err, size_t errlen) {
    const std::string keep_name = d->name;  // from asio_load
    const int32_t keep_version = d->driver_version;
    *d = AsioDesc();
    std::snprintf(d->name, sizeof(d->name), "%s", keep_name.c_str());
    d->driver_version = keep_version;
    ASIOInt32 in = 0, out = 0;
    ASIOError e = ASIOGetChannels(&in, &out);
    if (e != ASE_OK) return failed("ASIOGetChannels", e, err, errlen);
    d->inputs = in;
    d->outputs = out;
    ASIOInt32 mn = 0, mx = 0, pref = 0, gran = 0;
    e = ASIOGetBufferSize(&mn, &mx, &pref, &gran);
    if (e != ASE_OK) return failed("ASIOGetBufferSize", e, err, errlen);
    d->min_size = mn;
    d->max_size = mx;
    d->preferred_size = pref;
    d->granularity = gran;
    if (gran == -1) {  // powers of two from the smallest to the largest
        for (int64_t s = mn; s > 0 && s <= mx; s *= 2) d->sizes.push_back(static_cast<int32_t>(s));
    } else if (gran > 0) {
        for (int64_t s = mn; s <= mx && d->sizes.size() < 4096; s += gran) d->sizes.push_back(static_cast<int32_t>(s));
    } else {
        d->sizes.push_back(pref);  // one size: the smallest equals the largest
    }
    ASIOSampleRate r = 0.0;
    if (ASIOGetSampleRate(&r) == ASE_OK) d->rate = r;
    for (size_t i = 0; i < kAsioProbeRateCount; ++i)
        if (ASIOCanSampleRate(kAsioProbeRates[i]) == ASE_OK) d->rates.push_back(kAsioProbeRates[i]);
    for (int dir = 0; dir < 2; ++dir) {
        const int32_t count = dir == 0 ? in : out;
        for (int32_t i = 0; i < count; ++i) {
            ASIOChannelInfo ci = {};
            ci.channel = i;
            ci.isInput = dir == 0 ? ASIOTrue : ASIOFalse;
            e = ASIOGetChannelInfo(&ci);
            if (e != ASE_OK) return failed("ASIOGetChannelInfo", e, err, errlen);
            AsioChannelDesc c = {};
            c.index = i;
            c.input = dir == 0;
            c.group = ci.channelGroup;
            c.type = ci.type;
            ci.name[kASIOChannelInfoNameLength - 1] = 0;
            std::snprintf(c.name, sizeof(c.name), "%s", ci.name);
            d->channels.push_back(c);
        }
    }
    ASIOClockSource cs[16] = {};
    ASIOInt32 nc = 16;
    if (ASIOGetClockSources(cs, &nc) == ASE_OK) {
        for (ASIOInt32 i = 0; i < nc && i < 16; ++i) {
            AsioClockDesc c = {};
            c.index = cs[i].index;
            c.current = cs[i].isCurrentSource == ASIOTrue;
            cs[i].name[kASIOClockSourceNameLength - 1] = 0;
            std::snprintf(c.name, sizeof(c.name), "%s", cs[i].name);
            d->clocks.push_back(c);
        }
    }
    d->can_time_info = ASIOFuture(kAsioCanTimeInfo, nullptr) == ASE_SUCCESS;
    d->can_report_overload = ASIOFuture(kAsioCanReportOverload, nullptr) == ASE_SUCCESS;
    return true;
}

// Callbacks for buffers that are created only to read the latencies: the driver is never started.
static void quiet_switch(ASIOInt32, ASIOBool) {}
static void quiet_rate(ASIOSampleRate) {}
static ASIOInt32 quiet_message(ASIOInt32 selector, ASIOInt32 value, void*, double*) {
    if (selector == kAsioSelectorSupported) return value == kAsioEngineVersion ? 1 : 0;
    if (selector == kAsioEngineVersion) return 2;
    return 0;
}
static ASIOTime* quiet_time_info(ASIOTime*, ASIOInt32, ASIOBool) { return nullptr; }

bool asio_latencies(const AsioDesc& d, int32_t size, AsioLatency* l, char* err, size_t errlen) {
    *l = AsioLatency();
    l->size = size;
    std::vector<ASIOBufferInfo> bi;
    for (const AsioChannelDesc& c : d.channels) {
        ASIOBufferInfo b = {};
        b.isInput = c.input ? ASIOTrue : ASIOFalse;
        b.channelNum = c.index;
        bi.push_back(b);
    }
    static ASIOCallbacks cb = {quiet_switch, quiet_rate, quiet_message, quiet_time_info};
    ASIOError e = ASIOCreateBuffers(bi.data(), static_cast<ASIOInt32>(bi.size()), size, &cb);
    if (e != ASE_OK) return failed("ASIOCreateBuffers", e, err, errlen);
    ASIOInt32 li = 0, lo = 0;
    e = ASIOGetLatencies(&li, &lo);
    if (e != ASE_OK) {
        ASIODisposeBuffers();
        return failed("ASIOGetLatencies", e, err, errlen);
    }
    l->input = li;
    l->output = lo;
    ASIOInternalBufferInfo ib = {};
    l->internal_known = ASIOFuture(kAsioGetInternalBufferSamples, &ib) == ASE_SUCCESS;
    l->internal_input = ib.inputSamples;
    l->internal_output = ib.outputSamples;
    l->output_ready = ASIOOutputReady() == ASE_OK;
    ASIODisposeBuffers();
    return true;
}

const char* asio_sample_type_name(int32_t t) {
    switch (t) {
        case ASIOSTInt16MSB: return "Int16MSB";
        case ASIOSTInt24MSB: return "Int24MSB";
        case ASIOSTInt32MSB: return "Int32MSB";
        case ASIOSTFloat32MSB: return "Float32MSB";
        case ASIOSTFloat64MSB: return "Float64MSB";
        case ASIOSTInt32MSB16: return "Int32MSB16";
        case ASIOSTInt32MSB18: return "Int32MSB18";
        case ASIOSTInt32MSB20: return "Int32MSB20";
        case ASIOSTInt32MSB24: return "Int32MSB24";
        case ASIOSTInt16LSB: return "Int16LSB";
        case ASIOSTInt24LSB: return "Int24LSB";
        case ASIOSTInt32LSB: return "Int32LSB";
        case ASIOSTFloat32LSB: return "Float32LSB";
        case ASIOSTFloat64LSB: return "Float64LSB";
        case ASIOSTInt32LSB16: return "Int32LSB16";
        case ASIOSTInt32LSB18: return "Int32LSB18";
        case ASIOSTInt32LSB20: return "Int32LSB20";
        case ASIOSTInt32LSB24: return "Int32LSB24";
        case ASIOSTDSDInt8LSB1: return "DSDInt8LSB1";
        case ASIOSTDSDInt8MSB1: return "DSDInt8MSB1";
        case ASIOSTDSDInt8NER8: return "DSDInt8NER8";
        default: return "unknown";
    }
}

uint32_t asio_sample_type_bytes(int32_t t) {
    switch (t) {
        case ASIOSTInt16MSB:
        case ASIOSTInt16LSB: return 2;
        case ASIOSTInt24MSB:
        case ASIOSTInt24LSB: return 3;
        case ASIOSTFloat64MSB:
        case ASIOSTFloat64LSB: return 8;
        case ASIOSTInt32MSB:
        case ASIOSTFloat32MSB:
        case ASIOSTInt32MSB16:
        case ASIOSTInt32MSB18:
        case ASIOSTInt32MSB20:
        case ASIOSTInt32MSB24:
        case ASIOSTInt32LSB:
        case ASIOSTFloat32LSB:
        case ASIOSTInt32LSB16:
        case ASIOSTInt32LSB18:
        case ASIOSTInt32LSB20:
        case ASIOSTInt32LSB24: return 4;
        default: return 0;  // DSD: not a PCM sample
    }
}

const char* asio_error_name(int32_t e) {
    switch (e) {
        case ASE_OK: return "ok";
        case ASE_SUCCESS: return "success";
        case ASE_NotPresent: return "not present (ASE_NotPresent)";
        case ASE_HWMalfunction: return "hardware malfunction (ASE_HWMalfunction)";
        case ASE_InvalidParameter: return "invalid parameter (ASE_InvalidParameter)";
        case ASE_InvalidMode: return "invalid mode (ASE_InvalidMode)";
        case ASE_SPNotAdvancing: return "sample position not advancing (ASE_SPNotAdvancing)";
        case ASE_NoClock: return "no clock (ASE_NoClock)";
        case ASE_NoMemory: return "no memory (ASE_NoMemory)";
        default: return "unknown error";
    }
}
