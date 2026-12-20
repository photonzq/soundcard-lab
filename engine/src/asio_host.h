// The ASIO host (framework_plan.md, Section 110.3, steps 2 and 5; Section 110.12, step 4): the control thread that
// makes every call to a driver, the list of the drivers in the registry, and the description of a loaded driver.
// Windows, in builds with ENGINE_WITH_ASIO (SCM_ASIO) only. The SDK holds one driver per program in global state, so
// one AsioControl serves the program, and every function below except the names runs on its thread (AsioControl::run).
#pragma once

#include <cstddef>
#include <cstdint>
#include <functional>
#include <string>
#include <vector>

// A COM single-threaded apartment with a message loop and a hidden window, whose handle the driver takes as its
// system reference (ASIOInit's sysRef), for instance as the owner of its settings window. run() executes a function on
// this thread and returns when it has run; the driver's own callbacks come from the driver's threads, not this one.
class AsioControl {
public:
    AsioControl() = default;
    AsioControl(const AsioControl&) = delete;
    AsioControl& operator=(const AsioControl&) = delete;
    ~AsioControl() { stop(); }
    bool start(char* err, size_t errlen);
    void run(const std::function<void()>& f);
    void stop();
    void* window() const { return hwnd_; }  // HWND
private:
    void* thread_ = nullptr;  // HANDLE
    unsigned long tid_ = 0;
    void* hwnd_ = nullptr;
    void* ready_ = nullptr;   // HANDLE: the thread runs its loop (or failed)
    bool ok_ = false;
    char why_[160] = {};
    static unsigned long __stdcall main(void* self);
};

constexpr size_t kAsioNameLength = 32;  // kASIODriverNameLength, kASIOChannelInfoNameLength (asio.h)

// The drivers registered under HKEY_LOCAL_MACHINE\SOFTWARE\ASIO, by their descriptions (host/pc/asiolist.cpp), as the
// SDK compares them: at most kAsioNameLength - 1 characters.
std::vector<std::string> asio_driver_names();

// Run the control thread's messages for `ms` milliseconds: a task that waits on the control thread (a probe's run)
// keeps the driver's window messages moving.
void asio_pump_messages(uint32_t ms);

struct AsioDesc;
// Load a driver by its name and initialise it with the control thread's window; the driver's name and version go to
// d (if not null). False with the driver's message.
bool asio_load(const char* name, void* hwnd, AsioDesc* d, char* err, size_t errlen);
void asio_unload();  // ASIOExit: the driver is released

struct AsioChannelDesc {
    int32_t index;
    bool input;
    int32_t group;
    int32_t type;  // ASIOSampleType
    char name[kAsioNameLength];
};

struct AsioClockDesc {
    int32_t index;
    bool current;
    char name[kAsioNameLength];
};

// What a loaded driver reports (Section 110.2).
struct AsioDesc {
    char name[kAsioNameLength];
    int32_t driver_version;
    int32_t inputs, outputs;                                // ASIOGetChannels
    int32_t min_size, max_size, preferred_size, granularity;  // ASIOGetBufferSize
    std::vector<int32_t> sizes;                             // the sizes those four allow, from the smallest
    double rate;                                            // ASIOGetSampleRate
    std::vector<double> rates;                              // of kAsioProbeRates, those ASIOCanSampleRate accepts
    std::vector<AsioChannelDesc> channels;                  // inputs, then outputs (ASIOGetChannelInfo)
    std::vector<AsioClockDesc> clocks;                      // ASIOGetClockSources
    bool can_time_info, can_report_overload;                // ASIOFuture kAsioCanTimeInfo, kAsioCanReportOverload
};

// The rates a description tries, Hz.
extern const double kAsioProbeRates[];
extern const size_t kAsioProbeRateCount;

bool asio_describe(AsioDesc* d, char* err, size_t errlen);

// The latencies with buffers of `size` frames for every channel (ASIOCreateBuffers, ASIOGetLatencies, ASIOFuture
// kAsioGetInternalBufferSamples, ASIOOutputReady's support), the buffers disposed again. False with the reason.
struct AsioLatency {
    int32_t size;
    int32_t input, output;                     // frames
    bool internal_known;
    int32_t internal_input, internal_output;  // the driver's own buffering within them, frames
    bool output_ready;                         // ASIOOutputReady is supported
};
bool asio_latencies(const AsioDesc& d, int32_t size, AsioLatency* l, char* err, size_t errlen);

const char* asio_sample_type_name(int32_t type);
uint32_t asio_sample_type_bytes(int32_t type);  // bytes per sample in the driver's buffers; 0 for a DSD type
const char* asio_error_name(int32_t e);
