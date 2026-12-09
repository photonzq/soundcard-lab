#include "wasapi_stream.h"

#include <cstdio>
#include <cstring>

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <audioclient.h>
#include <avrt.h>
#include <endpointvolume.h>
#include <mmdeviceapi.h>
#include <mmreg.h>
#include <propsys.h>

#include "wasapi_devices.h"

// System.Devices.AudioDevice.RawProcessingSupported (propkey.h).
static const PROPERTYKEY kRawSupported = {{0x8943B373, 0x388C, 0x4395, {0xB5, 0x57, 0xBC, 0x6D, 0xBA, 0xFF, 0xAF, 0xDB}},
                                          2};

const char* effect_bit_name(uint32_t k) {
    static const char* names[] = {"echo cancellation", "noise suppression", "gain control", "beamforming",
                                  "constant tone removal", "equalizer", "loudness equalizer", "bass boost",
                                  "virtual surround", "virtual headphones", "speaker fill", "room correction",
                                  "bass management", "environmental effects", "speaker protection",
                                  "speaker compensation", "dynamic range compression", "far-field beamforming",
                                  "deep noise suppression"};
    if (k < 19) return names[k];
    return k == 31 ? "other" : "?";
}

// The bit of an effect type: the AUDIO_EFFECT_TYPE GUIDs of ksmedia.h differ only in their first field, from
// 6f64adbe (acoustic echo cancellation) to 6f64add0 (deep noise suppression).
static uint32_t effect_bit(const GUID& g) {
    static const unsigned char tail[8] = {0x8c, 0x70, 0x2c, 0x27, 0xd7, 0xf0, 0x01, 0xfa};
    if (g.Data2 == 0x8211 && g.Data3 == 0x11e2 && std::memcmp(g.Data4, tail, 8) == 0 && g.Data1 >= 0x6f64adbe &&
        g.Data1 <= 0x6f64add0)
        return 1u << (g.Data1 - 0x6f64adbe);
    return EFF_OTHER;
}

// List the stream's effects; with `switch_off`, switch off those the stream may switch, then list again.
static void survey_effects(WasapiStream* s, bool switch_off) {
    IAudioEffectsManager* m = nullptr;
    if (FAILED(static_cast<IAudioClient*>(s->client)->GetService(__uuidof(IAudioEffectsManager),
                                                              reinterpret_cast<void**>(&m))))
        return;  // before Windows 11, or a driver without the interface: unknown
    for (int pass = 0; pass < 2; ++pass) {
        AUDIO_EFFECT* e = nullptr;
        UINT32 n = 0;
        if (FAILED(m->GetAudioEffects(&e, &n))) break;
        s->effects_known = true;
        s->effects_on = 0;
        s->effects_fixed = 0;
        bool switched = false;
        for (UINT32 i = 0; i < n; ++i) {
            if (e[i].state != AUDIO_EFFECT_STATE_ON) continue;
            const uint32_t b = effect_bit(e[i].id);
            if (pass == 0 && switch_off && e[i].canSetState &&
                SUCCEEDED(m->SetAudioEffectState(e[i].id, AUDIO_EFFECT_STATE_OFF))) {
                s->effects_switched_off |= b;
                switched = true;
                continue;
            }
            s->effects_on |= b;
            if (!e[i].canSetState) s->effects_fixed |= b;
        }
        CoTaskMemFree(e);
        if (!switched) break;  // read back only after a change
    }
    m->Release();
}

static const PROPERTYKEY kFriendlyName = {{0xa45c254e, 0xdf1c, 0x4efd, {0x80, 0x20, 0x67, 0xd1, 0x46, 0xa8, 0x50, 0xe0}},
                                          14};

template <typename T> static void release(T** p) {
    if (*p) {
        (*p)->Release();
        *p = nullptr;
    }
}

static IMMDevice* dev_of(WasapiStream* s) { return static_cast<IMMDevice*>(s->device); }
static IAudioClient* client_of(WasapiStream* s) { return static_cast<IAudioClient*>(s->client); }
static IAudioCaptureClient* capture_of(WasapiStream* s) { return static_cast<IAudioCaptureClient*>(s->capture); }
static IAudioRenderClient* render_of(WasapiStream* s) { return static_cast<IAudioRenderClient*>(s->render_client); }
static IAudioClock* clock_of(WasapiStream* s) { return static_cast<IAudioClock*>(s->clock); }

static int fail(char* err, size_t errlen, const char* what, HRESULT hr) {
    std::snprintf(err, errlen, "%s failed, HRESULT 0x%08lx", what, static_cast<unsigned long>(hr));
    return -1;
}

void wasapi_close(WasapiStream* s) {
    IAudioCaptureClient* cap = capture_of(s);
    IAudioRenderClient* rc = render_of(s);
    IAudioClock* clk = clock_of(s);
    IAudioClient* cl = client_of(s);
    IMMDevice* dev = dev_of(s);
    IAudioEndpointVolume* vol = static_cast<IAudioEndpointVolume*>(s->endpoint_volume);
    release(&cap);
    release(&rc);
    release(&clk);
    release(&cl);
    release(&vol);
    release(&dev);
    if (s->event) CloseHandle(static_cast<HANDLE>(s->event));
    if (s->timer) CloseHandle(static_cast<HANDLE>(s->timer));
    std::memset(s, 0, sizeof(*s));
}

// Initialize the client for one format; in exclusive event mode, repeat once with an aligned period if asked to.
static HRESULT init_client(WasapiStream* s, const WAVEFORMATEX* wfx, DWORD flags, REFERENCE_TIME buffer,
                           REFERENCE_TIME period) {
    AUDCLNT_SHAREMODE mode = s->share == SHARE_EXCLUSIVE ? AUDCLNT_SHAREMODE_EXCLUSIVE : AUDCLNT_SHAREMODE_SHARED;
    IAudioClient* cl = client_of(s);
    HRESULT hr = cl->Initialize(mode, flags, buffer, period, wfx, nullptr);
    if (hr == AUDCLNT_E_BUFFER_SIZE_NOT_ALIGNED) {
        // The documented remedy: take the aligned buffer size, convert it to a duration, and initialise a fresh
        // client with that duration.
        UINT32 frames = 0;
        cl->GetBufferSize(&frames);
        REFERENCE_TIME aligned =
            static_cast<REFERENCE_TIME>(10000000.0 * frames / wfx->nSamplesPerSec + 0.5);
        release(&cl);
        s->client = nullptr;
        hr = dev_of(s)->Activate(__uuidof(IAudioClient), CLSCTX_ALL, nullptr, reinterpret_cast<void**>(&cl));
        if (FAILED(hr)) return hr;
        s->client = cl;
        hr = cl->Initialize(mode, flags, aligned, s->wait == WAIT_EVENT && s->share == SHARE_EXCLUSIVE ? aligned : period,
                            wfx, nullptr);
    }
    return hr;
}

bool wasapi_effects_refresh(WasapiStream* s) {
    if (s->share != SHARE_SHARED || s->client == nullptr) return false;
    const uint32_t on = s->effects_on, fixed = s->effects_fixed;
    const bool known = s->effects_known;
    survey_effects(s, false);
    return s->effects_on != on || s->effects_fixed != fixed || s->effects_known != known;
}

bool wasapi_volume_read(WasapiStream* s, VolumeReading* v) {
    *v = VolumeReading{};
    IMMDevice* dev = dev_of(s);
    if (dev == nullptr) return false;
    IAudioEndpointVolume* vol = static_cast<IAudioEndpointVolume*>(s->endpoint_volume);
    if (vol == nullptr) {
        if (FAILED(dev->Activate(__uuidof(IAudioEndpointVolume), CLSCTX_ALL, nullptr, reinterpret_cast<void**>(&vol))))
            return false;
        s->endpoint_volume = vol;
    }
    float db = 0.0f, scalar = 0.0f;
    BOOL mute = FALSE;
    DWORD hw = 0;
    if (FAILED(vol->GetMasterVolumeLevel(&db)) || FAILED(vol->GetMasterVolumeLevelScalar(&scalar)) ||
        FAILED(vol->GetMute(&mute)))
        return false;
    if (FAILED(vol->QueryHardwareSupport(&hw))) hw = 0;
    v->known = true;
    v->mute = mute != FALSE;
    v->hardware = (hw & ENDPOINT_HARDWARE_SUPPORT_VOLUME) != 0;
    v->db = db;
    v->scalar = scalar;
    return true;
}

int wasapi_open(WasapiStream* s, const StreamConfig* cfg, char* err, size_t errlen) {
    std::memset(s, 0, sizeof(*s));
    s->share = cfg->share;
    s->wait = cfg->wait;
    s->poll_ms = cfg->poll_ms ? cfg->poll_ms : 2;
    s->render = cfg->render;
    IMMDeviceEnumerator* en = nullptr;
    IMMDevice* dev = nullptr;
    IAudioClient* cl = nullptr;
    HRESULT hr = CoCreateInstance(__uuidof(MMDeviceEnumerator), nullptr, CLSCTX_ALL, __uuidof(IMMDeviceEnumerator),
                                  reinterpret_cast<void**>(&en));
    if (FAILED(hr)) return fail(err, errlen, "CoCreateInstance(MMDeviceEnumerator)", hr);
    hr = cfg->device_id ? en->GetDevice(cfg->device_id, &dev)
                        : en->GetDefaultAudioEndpoint(cfg->render ? eRender : eCapture, eConsole, &dev);
    release(&en);
    if (FAILED(hr)) return fail(err, errlen, "opening the endpoint", hr);
    s->device = dev;
    wchar_t* id = nullptr;
    if (SUCCEEDED(dev->GetId(&id))) {
        wcsncpy_s(s->id, id, _TRUNCATE);
        CoTaskMemFree(id);
    }
    IPropertyStore* props = nullptr;
    if (SUCCEEDED(dev->OpenPropertyStore(STGM_READ, &props))) {
        PROPVARIANT v;
        PropVariantInit(&v);
        if (SUCCEEDED(props->GetValue(kFriendlyName, &v)) && v.vt == VT_LPWSTR)
            WideCharToMultiByte(CP_UTF8, 0, v.pwszVal, -1, s->name, sizeof(s->name), nullptr, nullptr);
        PropVariantClear(&v);
        if (SUCCEEDED(props->GetValue(kRawSupported, &v)) && v.vt == VT_BOOL) s->raw_supported = v.boolVal != 0;
        PropVariantClear(&v);
        release(&props);
    }
    hr = dev->Activate(__uuidof(IAudioClient), CLSCTX_ALL, nullptr, reinterpret_cast<void**>(&cl));
    if (FAILED(hr)) {
        wasapi_close(s);
        return fail(err, errlen, "IMMDevice::Activate(IAudioClient)", hr);
    }
    s->client = cl;
    // Raw mode is a property of the stream, set before Initialize; it needs IAudioClient2 (Windows 8.1 and later).
    if (cfg->share == SHARE_SHARED && cfg->processing == PROC_RAW && s->raw_supported) {
        IAudioClient2* c2 = nullptr;
        if (SUCCEEDED(cl->QueryInterface(__uuidof(IAudioClient2), reinterpret_cast<void**>(&c2)))) {
            AudioClientProperties p = {};
            p.cbSize = sizeof(p);
            p.eCategory = AudioCategory_Other;
            p.Options = AUDCLNT_STREAMOPTIONS_RAW;
            s->raw_active = SUCCEEDED(c2->SetClientProperties(&p));
            c2->Release();
        }
    }

    WAVEFORMATEX* mix = nullptr;
    hr = cl->GetMixFormat(&mix);
    if (FAILED(hr)) {
        wasapi_close(s);
        return fail(err, errlen, "GetMixFormat", hr);
    }
    uint32_t mix_rate = 0, mix_channels = 0, mix_bits = 0;
    SampleFormat mix_format = FMT_UNKNOWN;
    wasapi_parse_format(mix, &mix_rate, &mix_channels, &mix_format, &mix_bits);
    REFERENCE_TIME def_period = 0, min_period = 0;
    cl->GetDevicePeriod(&def_period, &min_period);
    const uint32_t rate = cfg->rate ? cfg->rate : mix_rate;
    const uint32_t channels = cfg->channels ? cfg->channels : mix_channels;

    WAVEFORMATEXTENSIBLE fmt;
    DWORD flags = (s->wait == WAIT_EVENT) ? AUDCLNT_STREAMFLAGS_EVENTCALLBACK : 0;
    REFERENCE_TIME buffer = static_cast<REFERENCE_TIME>(cfg->buffer_100ns), period = 0;
    if (s->share == SHARE_EXCLUSIVE) {
        if (s->wait == WAIT_EVENT) {
            if (buffer == 0) buffer = def_period;
            if (buffer < min_period) buffer = min_period;
            period = buffer;  // event-driven exclusive: buffer duration equal to the period [W3]
        } else {
            if (buffer == 0) buffer = 2000000;  // 200 ms
            period = static_cast<REFERENCE_TIME>(cfg->period_100ns);  // 0: the default device period
        }
        const SampleFormat order[] = {FMT_I24_IN_32, FMT_I32, FMT_I24, FMT_I16, FMT_F32};
        bool found = false;
        for (SampleFormat f : order) {
            if (cfg->format != FMT_UNKNOWN && f != cfg->format) continue;
            wasapi_make_format(&fmt, rate, channels, f);
            if (cl->IsFormatSupported(AUDCLNT_SHAREMODE_EXCLUSIVE, reinterpret_cast<WAVEFORMATEX*>(&fmt), nullptr) ==
                S_OK) {
                found = true;
                break;
            }
        }
        if (!found) {
            CoTaskMemFree(mix);
            wasapi_close(s);
            std::snprintf(err, errlen, "no format accepted in exclusive mode at %u Hz, %u channels", rate, channels);
            return -1;
        }
    } else {
        // Shared mode: the mix format, converted by Windows if another rate or channel count is asked for.
        std::memcpy(&fmt, mix, mix->cbSize + sizeof(WAVEFORMATEX) <= sizeof(fmt) ? mix->cbSize + sizeof(WAVEFORMATEX)
                                                                                  : sizeof(fmt));
        if (rate != mix_rate || channels != mix_channels) {
            wasapi_make_format(&fmt, rate, channels, FMT_F32);
            flags |= AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM | AUDCLNT_STREAMFLAGS_SRC_DEFAULT_QUALITY;
        }
        if (buffer == 0) buffer = (s->wait == WAIT_EVENT) ? 200000 : 2000000;  // 20 ms or 200 ms
        period = 0;  // must be 0 in shared mode [W3]
    }
    CoTaskMemFree(mix);

    hr = init_client(s, reinterpret_cast<WAVEFORMATEX*>(&fmt), flags, buffer, period);
    if (FAILED(hr)) {
        const bool exclusive = s->share == SHARE_EXCLUSIVE;  // read before wasapi_close clears the stream
        wasapi_close(s);
        return fail(err, errlen, exclusive ? "IAudioClient::Initialize (exclusive)" : "IAudioClient::Initialize (shared)",
                    hr);
    }
    cl = client_of(s);
    if (cfg->share == SHARE_SHARED) survey_effects(s, cfg->processing == PROC_RAW);
    UINT32 frames = 0;
    cl->GetBufferSize(&frames);
    s->buffer_frames = frames;
    wasapi_parse_format(&fmt, &s->rate, &s->channels, &s->format, &s->valid_bits);
    s->buffer_100ns = static_cast<uint64_t>(10000000.0 * frames / s->rate + 0.5);
    // The period in use: the buffer duration in event-driven exclusive mode, the requested period (as Windows may
    // clamp it, the packet sizes show the period granted) or the default otherwise.
    if (s->share == SHARE_EXCLUSIVE && s->wait == WAIT_EVENT) s->period_100ns = s->buffer_100ns;
    else if (s->share == SHARE_EXCLUSIVE && cfg->period_100ns > 0) s->period_100ns = cfg->period_100ns;
    else s->period_100ns = static_cast<uint64_t>(def_period);

    if (s->wait == WAIT_EVENT) {
        HANDLE ev = CreateEventW(nullptr, FALSE, FALSE, nullptr);
        s->event = ev;
        hr = cl->SetEventHandle(ev);
        if (FAILED(hr)) {
            wasapi_close(s);
            return fail(err, errlen, "SetEventHandle", hr);
        }
    } else {
        HANDLE t = CreateWaitableTimerExW(nullptr, nullptr, CREATE_WAITABLE_TIMER_HIGH_RESOLUTION, TIMER_ALL_ACCESS);
        if (t == nullptr) t = CreateWaitableTimerExW(nullptr, nullptr, 0, TIMER_ALL_ACCESS);
        s->timer = t;
    }
    if (s->render) {
        IAudioRenderClient* rc = nullptr;
        hr = cl->GetService(__uuidof(IAudioRenderClient), reinterpret_cast<void**>(&rc));
        if (FAILED(hr)) {
            wasapi_close(s);
            return fail(err, errlen, "GetService(IAudioRenderClient)", hr);
        }
        s->render_client = rc;
    } else {
        IAudioCaptureClient* cap = nullptr;
        hr = cl->GetService(__uuidof(IAudioCaptureClient), reinterpret_cast<void**>(&cap));
        if (FAILED(hr)) {
            wasapi_close(s);
            return fail(err, errlen, "GetService(IAudioCaptureClient)", hr);
        }
        s->capture = cap;
    }
    IAudioClock* clk = nullptr;
    if (SUCCEEDED(cl->GetService(__uuidof(IAudioClock), reinterpret_cast<void**>(&clk)))) {
        s->clock = clk;
        UINT64 f = 0;
        if (SUCCEEDED(clk->GetFrequency(&f))) s->clock_freq = f;
    }
    return 0;
}

int wasapi_start(WasapiStream* s) {
    if (s->timer) {
        LARGE_INTEGER due;
        due.QuadPart = -static_cast<LONGLONG>(s->poll_ms) * 10000;
        SetWaitableTimer(static_cast<HANDLE>(s->timer), &due, static_cast<LONG>(s->poll_ms), nullptr, nullptr, FALSE);
    }
    return SUCCEEDED(client_of(s)->Start()) ? 0 : -1;
}

int wasapi_stop(WasapiStream* s) {
    if (s->timer) CancelWaitableTimer(static_cast<HANDLE>(s->timer));
    return SUCCEEDED(client_of(s)->Stop()) ? 0 : -1;
}

int wasapi_capture_loop(WasapiStream* s, Ingest* in, std::atomic<int>* stop, long* hr_out) {
    DWORD task_index = 0;
    HANDLE task = AvSetMmThreadCharacteristicsW(L"Pro Audio", &task_index);
    IAudioCaptureClient* cap = capture_of(s);
    HANDLE wait = static_cast<HANDLE>(s->event ? s->event : s->timer);
    int end = LOOP_STOPPED;
    *hr_out = 0;
    while (stop->load(std::memory_order_relaxed) == 0) {
        DWORD w = WaitForSingleObject(wait, 500);
        if (w != WAIT_OBJECT_0 && w != WAIT_TIMEOUT) {
            end = LOOP_ERROR;
            *hr_out = static_cast<long>(GetLastError());
            break;
        }
        for (;;) {
            BYTE* data = nullptr;
            UINT32 frames = 0;
            DWORD flags = 0;
            UINT64 position = 0, qpc = 0;
            HRESULT hr = cap->GetBuffer(&data, &frames, &flags, &position, &qpc);
            if (hr == AUDCLNT_S_BUFFER_EMPTY) break;
            if (FAILED(hr)) {
                *hr_out = hr;
                end = (hr == AUDCLNT_E_DEVICE_INVALIDATED) ? LOOP_DEVICE_LOST : LOOP_ERROR;
                break;
            }
            uint32_t bf = 0;
            if (flags & AUDCLNT_BUFFERFLAGS_DATA_DISCONTINUITY) bf |= BLK_DISCONTINUITY;
            if (flags & AUDCLNT_BUFFERFLAGS_SILENT) bf |= BLK_SILENT;
            if (flags & AUDCLNT_BUFFERFLAGS_TIMESTAMP_ERROR) bf |= BLK_TIMESTAMP_ERROR;
            if (frames > 0) ingest_packet(in, data, frames, position, qpc, bf);
            cap->ReleaseBuffer(frames);  // a refused packet is released too: the next position shows the gap
        }
        if (end != LOOP_STOPPED) break;
    }
    if (end == LOOP_DEVICE_LOST)
        event_write(in->events, in->stream_id, EV_DEVICE_LOST, ring_write_count(in->ring), 0, in->session,
                    static_cast<uint64_t>(static_cast<uint32_t>(*hr_out)), 0, nullptr);
    if (task) AvRevertMmThreadCharacteristics(task);
    return end;
}

// The play position in frames since the stream started: the device position divided by its frequency [W17; W18].
static uint64_t play_frames(WasapiStream* s, uint64_t* qpc) {
    IAudioClock* clk = clock_of(s);
    UINT64 pos = 0, q = 0;
    *qpc = 0;
    if (clk == nullptr || s->clock_freq == 0 || FAILED(clk->GetPosition(&pos, &q))) return 0;
    *qpc = q;
    return static_cast<uint64_t>(static_cast<double>(pos) * s->rate / static_cast<double>(s->clock_freq) + 0.5);
}

static HRESULT write_frames(WasapiStream* s, Output* out, uint32_t n, uint64_t play, uint64_t qpc) {
    BYTE* data = nullptr;
    HRESULT hr = render_of(s)->GetBuffer(n, &data);
    if (FAILED(hr)) return hr;
    const float* x = output_render(out, n, play, qpc, 0);
    convert_from_samples(s->format, x, data, static_cast<uint64_t>(n) * s->channels);
    return render_of(s)->ReleaseBuffer(n, 0);
}

int wasapi_render_loop(WasapiStream* s, Output* out, std::atomic<int>* stop, long* hr_out, const RenderLoopConfig* cfg) {
    DWORD task_index = 0;
    HANDLE task = AvSetMmThreadCharacteristicsW(L"Pro Audio", &task_index);
    IAudioClient* cl = client_of(s);
    const bool event_excl = s->wait == WAIT_EVENT && s->share == SHARE_EXCLUSIVE;
    uint64_t target = event_excl ? s->buffer_frames : cfg->queue_frames;
    if (target == 0 || target > s->buffer_frames) target = s->buffer_frames;
    if (target > out->largest_write) target = out->largest_write;
    int end = LOOP_STOPPED;
    *hr_out = 0;
    uint64_t written = 0;  // frames written plus frames skipped: the device's time line
    // Fill before starting: one buffer in event-driven exclusive mode [W3], the target queue otherwise.
    HRESULT hr = write_frames(s, out, static_cast<uint32_t>(target), 0, 0);
    if (FAILED(hr)) {
        *hr_out = hr;
        if (task) AvRevertMmThreadCharacteristics(task);
        return LOOP_ERROR;
    }
    written += target;
    if (s->timer) {
        LARGE_INTEGER due;
        due.QuadPart = -static_cast<LONGLONG>(s->poll_ms) * 10000;
        SetWaitableTimer(static_cast<HANDLE>(s->timer), &due, static_cast<LONG>(s->poll_ms), nullptr, nullptr, FALSE);
    }
    hr = cl->Start();
    if (FAILED(hr)) {
        *hr_out = hr;
        if (task) AvRevertMmThreadCharacteristics(task);
        return LOOP_ERROR;
    }
    const ULONGLONG t0 = GetTickCount64();
    bool stalled = false;
    HANDLE wait = static_cast<HANDLE>(s->event ? s->event : s->timer);
    while (stop->load(std::memory_order_relaxed) == 0) {
        DWORD w = WaitForSingleObject(wait, 500);
        if (w != WAIT_OBJECT_0 && w != WAIT_TIMEOUT) {
            end = LOOP_ERROR;
            *hr_out = static_cast<long>(GetLastError());
            break;
        }
        if (cfg->stall_ms > 0 && !stalled && GetTickCount64() - t0 >= cfg->stall_after_ms) {
            stalled = true;
            Sleep(cfg->stall_ms);  // debug: the render thread is late on purpose
        }
        uint64_t qpc = 0;
        uint64_t play = play_frames(s, &qpc);
        if (play > written + cfg->tolerance_frames) {  // the device played frames that were never written
            uint64_t k = play - written;
            output_skip(out, k, play, qpc);
            written += k;
        }
        uint64_t n = 0;
        if (event_excl) {
            n = s->buffer_frames;
        } else {
            UINT32 padding = 0;
            hr = cl->GetCurrentPadding(&padding);
            if (FAILED(hr)) {
                *hr_out = hr;
                end = (hr == AUDCLNT_E_DEVICE_INVALIDATED) ? LOOP_DEVICE_LOST : LOOP_ERROR;
                break;
            }
            // The queue found empty while the play position has caught up with the frames written: the device ran
            // dry or is about to. (A padding of 0 alone is not enough: some drivers take frames into a buffer of their
            // own ahead of playing them, which empties the endpoint buffer while much is still queued.)
            if (padding == 0 && written <= play + cfg->tolerance_frames)
                event_write(out->events, out->stream_id, EV_UNDERRUN, output_next_index(out), qpc, out->session, 0,
                            play, "empty");
            if (padding < target) n = target - padding;
            if (n > s->buffer_frames - padding) n = s->buffer_frames - padding;
        }
        if (n > 0) {
            hr = write_frames(s, out, static_cast<uint32_t>(n), play, qpc);
            if (FAILED(hr)) {
                *hr_out = hr;
                end = (hr == AUDCLNT_E_DEVICE_INVALIDATED) ? LOOP_DEVICE_LOST : LOOP_ERROR;
                break;
            }
            written += n;
        }
    }
    if (end == LOOP_DEVICE_LOST)
        event_write(out->events, out->stream_id, EV_DEVICE_LOST, output_next_index(out), 0, out->session,
                    static_cast<uint64_t>(static_cast<uint32_t>(*hr_out)), 0, nullptr);
    if (task) AvRevertMmThreadCharacteristics(task);
    return end;
}
