// The settings, readings and results that the audio layers share (framework plan, Sections 4, 17, 18 and 37): WASAPI
// on Windows (wasapi_stream.h, wasapi_devices.h) and ALSA on Linux (alsa_stream.h) take the same stream settings,
// report endpoints in the same record and end their loops in the same way, so that the engine (apps/engine_main.cpp)
// uses either through audio.h.
#pragma once

#include <cstddef>
#include <cstdint>

#include "sample.h"

// Exclusive: the engine owns the device and its format (WASAPI's exclusive mode; on Linux the card's own PCM,
// hw:CARD=<card>,DEV=<device>). Shared: the system mixes the stream with other programs' (WASAPI's shared mode; on Linux
// PipeWire's ALSA plugin, the PCM "default").
enum ShareMode : uint32_t { SHARE_EXCLUSIVE = 0, SHARE_SHARED = 1 };

// Event: the loop waits for the device (WASAPI's event; on Linux poll on the PCM's descriptors). Timer: the loop sleeps
// the poll interval between reads.
enum WaitMode : uint32_t { WAIT_EVENT = 0, WAIT_TIMER = 1 };

// Windows' own signal processing on a shared-mode stream (wasapi_stream.h). PROC_RAW asks for raw mode or switches off
// the effects that may be switched; PROC_DEFAULT leaves the processing as Windows applies it. Linux applies no system
// effects to a PCM, so both mean the same there (interfaces.md, Section 27.4).
enum ProcessingMode : uint32_t { PROC_RAW = 0, PROC_DEFAULT = 1 };

struct StreamConfig {
    const wchar_t* device_id;  // null: the default endpoint of the direction
    ShareMode share;
    WaitMode wait;
    uint32_t rate;           // 0: the mix rate (Windows) or 48 kHz if the device accepts it (Linux)
    uint32_t channels;       // 0: the mix channel count (Windows) or 2 if the device accepts it (Linux)
    SampleFormat format;     // exclusive, FMT_UNKNOWN: the first of int24-in-32, int32, int24, int16, float32 accepted
                             // shared: ignored, the mix format (Windows) or 32-bit float (Linux) is used
    uint64_t buffer_100ns;   // 0: event-driven exclusive uses the default device period, others 20 ms (event) or
                             // 200 ms (timer)
    uint32_t poll_ms;        // timer-driven: interval between polls
    bool render;             // false: capture stream, true: render stream
    uint64_t period_100ns;   // timer-driven exclusive: requested device period, clamped by Windows [W3]; 0: default
    ProcessingMode processing;  // shared mode: PROC_RAW (the zero default) or PROC_DEFAULT
    uint32_t rt_priority;    // Linux: the SCHED_FIFO priority of the loop's thread, 0 for normal scheduling. Windows
                             // raises the loop's thread to MMCSS's "Pro Audio" task instead and ignores it.
};

// The volume settings of a stream's endpoint (interfaces.md Sections 22.1 and 27.4).
struct VolumeReading {
    bool known;     // the endpoint's volume could be read
    bool mute;
    bool hardware;  // Windows: ENDPOINT_HARDWARE_SUPPORT_VOLUME; Linux: the card's own mixer (not PipeWire's)
    double db;      // master volume level, dB
    double scalar;  // the same on the 0 to 1 slider scale
};

enum LoopEnd { LOOP_STOPPED = 0, LOOP_DEVICE_LOST = 1, LOOP_ERROR = 2 };

struct RenderLoopConfig {
    uint64_t queue_frames;      // timer-driven and shared event-driven: frames kept queued ahead of the device
    uint64_t tolerance_frames;  // how far the play position may run ahead of the frames written before it counts
                                // as an underrun (allows for position jitter)
    uint32_t stall_after_ms;    // debug: hold the render thread once, this long after the start (0: never)
    uint32_t stall_ms;
};

// One endpoint of a direction, as the device list (device_list.h) records it.
struct DeviceInfo {
    wchar_t id[256];  // endpoint identifier: IMMDevice::GetId on Windows, the ALSA PCM name on Linux
    char name[128];   // friendly name, UTF-8
    bool is_default;  // the default endpoint of the direction (Windows: for the console role)
    uint32_t mix_rate;      // shared mode's format; zero for a Linux card opened directly
    uint32_t mix_channels;
    SampleFormat mix_format;
    uint32_t mix_valid_bits;
    uint64_t default_period_100ns;
    uint64_t min_period_100ns;
};

struct FormatSupport {
    uint32_t rate;
    uint32_t channels;
    SampleFormat format;
};
