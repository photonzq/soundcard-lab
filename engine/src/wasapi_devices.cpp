#include "wasapi_devices.h"

#include <cstdio>
#include <cstring>

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <audioclient.h>
#include <mmdeviceapi.h>
#include <mmreg.h>
#include <propsys.h>

// Constants defined here so that no GUID library is needed.
static const GUID kSubtypePcm = {0x00000001, 0x0000, 0x0010, {0x80, 0x00, 0x00, 0xaa, 0x00, 0x38, 0x9b, 0x71}};
static const GUID kSubtypeFloat = {0x00000003, 0x0000, 0x0010, {0x80, 0x00, 0x00, 0xaa, 0x00, 0x38, 0x9b, 0x71}};
static const PROPERTYKEY kFriendlyName = {{0xa45c254e, 0xdf1c, 0x4efd, {0x80, 0x20, 0x67, 0xd1, 0x46, 0xa8, 0x50, 0xe0}},
                                          14};
// PKEY_Device_ContainerId (functiondiscoverykeys_devpkey.h), as wasapi_stream.cpp reads it for the duplex mode: one
// GUID for every endpoint of one physical device, the computer's own devices sharing the computer's container
// (framework_plan.md, Section 185.3).
static const PROPERTYKEY kContainerId = {{0x8C7ED206, 0x3F8A, 0x4827, {0xB3, 0xAB, 0xAE, 0x9E, 0x1F, 0xAE, 0xFC, 0x6C}},
                                         2};

template <typename T> static void release(T** p) {
    if (*p) {
        (*p)->Release();
        *p = nullptr;
    }
}

bool wasapi_make_format(void* out, uint32_t rate, uint32_t channels, SampleFormat f) {
    WAVEFORMATEXTENSIBLE* w = static_cast<WAVEFORMATEXTENSIBLE*>(out);
    std::memset(w, 0, sizeof(*w));
    uint32_t container = format_bytes(f) * 8, valid = container;
    if (f == FMT_UNKNOWN) return false;
    if (f == FMT_I24_IN_32) valid = 24;
    w->Format.wFormatTag = WAVE_FORMAT_EXTENSIBLE;
    w->Format.nChannels = static_cast<WORD>(channels);
    w->Format.nSamplesPerSec = rate;
    w->Format.wBitsPerSample = static_cast<WORD>(container);
    w->Format.nBlockAlign = static_cast<WORD>(channels * container / 8);
    w->Format.nAvgBytesPerSec = rate * w->Format.nBlockAlign;
    w->Format.cbSize = sizeof(WAVEFORMATEXTENSIBLE) - sizeof(WAVEFORMATEX);
    w->Samples.wValidBitsPerSample = static_cast<WORD>(valid);
    w->dwChannelMask = channels == 1 ? SPEAKER_FRONT_CENTER
                       : channels == 2 ? (SPEAKER_FRONT_LEFT | SPEAKER_FRONT_RIGHT)
                                       : 0;
    w->SubFormat = (f == FMT_F32) ? kSubtypeFloat : kSubtypePcm;
    return true;
}

bool wasapi_parse_format(const void* in, uint32_t* rate, uint32_t* channels, SampleFormat* f, uint32_t* valid_bits) {
    const WAVEFORMATEX* w = static_cast<const WAVEFORMATEX*>(in);
    *rate = w->nSamplesPerSec;
    *channels = w->nChannels;
    *f = FMT_UNKNOWN;
    *valid_bits = w->wBitsPerSample;
    bool is_float = false, is_pcm = false;
    if (w->wFormatTag == WAVE_FORMAT_EXTENSIBLE && w->cbSize >= 22) {
        const WAVEFORMATEXTENSIBLE* x = static_cast<const WAVEFORMATEXTENSIBLE*>(in);
        *valid_bits = x->Samples.wValidBitsPerSample ? x->Samples.wValidBitsPerSample : w->wBitsPerSample;
        is_float = IsEqualGUID(x->SubFormat, kSubtypeFloat) != 0;
        is_pcm = IsEqualGUID(x->SubFormat, kSubtypePcm) != 0;
    } else {
        is_float = w->wFormatTag == WAVE_FORMAT_IEEE_FLOAT;
        is_pcm = w->wFormatTag == WAVE_FORMAT_PCM;
    }
    if (is_float && w->wBitsPerSample == 32) *f = FMT_F32;
    if (is_pcm && w->wBitsPerSample == 16) *f = FMT_I16;
    if (is_pcm && w->wBitsPerSample == 24) *f = FMT_I24;
    if (is_pcm && w->wBitsPerSample == 32) *f = (*valid_bits == 24) ? FMT_I24_IN_32 : FMT_I32;
    return *f != FMT_UNKNOWN;
}

static void to_utf8(const wchar_t* s, char* out, int outlen) {
    if (WideCharToMultiByte(CP_UTF8, 0, s, -1, out, outlen, nullptr, nullptr) == 0 && outlen > 0) out[0] = 0;
}

int wasapi_list(bool capture, DeviceInfo* out, int max, char* err, size_t errlen) {
    IMMDeviceEnumerator* en = nullptr;
    IMMDeviceCollection* col = nullptr;
    IMMDevice* def = nullptr;
    wchar_t* def_id = nullptr;
    int found = -1;
    EDataFlow flow = capture ? eCapture : eRender;
    HRESULT hr = CoCreateInstance(__uuidof(MMDeviceEnumerator), nullptr, CLSCTX_ALL, __uuidof(IMMDeviceEnumerator),
                                  reinterpret_cast<void**>(&en));
    if (FAILED(hr)) {
        std::snprintf(err, errlen, "CoCreateInstance(MMDeviceEnumerator) failed, 0x%08lx", static_cast<unsigned long>(hr));
        return -1;
    }
    if (SUCCEEDED(en->GetDefaultAudioEndpoint(flow, eConsole, &def))) def->GetId(&def_id);
    hr = en->EnumAudioEndpoints(flow, DEVICE_STATE_ACTIVE, &col);
    UINT count = 0;
    if (FAILED(hr) || FAILED(col->GetCount(&count))) {
        std::snprintf(err, errlen, "EnumAudioEndpoints failed, 0x%08lx", static_cast<unsigned long>(hr));
        goto done;
    }
    found = 0;
    for (UINT i = 0; i < count && found < max; ++i) {
        IMMDevice* dev = nullptr;
        IPropertyStore* props = nullptr;
        IAudioClient* client = nullptr;
        wchar_t* id = nullptr;
        if (FAILED(col->Item(i, &dev))) continue;
        DeviceInfo* d = &out[found];
        std::memset(d, 0, sizeof(*d));
        if (SUCCEEDED(dev->GetId(&id))) {
            wcsncpy_s(d->id, id, _TRUNCATE);
            d->is_default = def_id != nullptr && wcscmp(id, def_id) == 0;
            CoTaskMemFree(id);
        }
        if (SUCCEEDED(dev->OpenPropertyStore(STGM_READ, &props))) {
            PROPVARIANT v;
            PropVariantInit(&v);
            if (SUCCEEDED(props->GetValue(kFriendlyName, &v)) && v.vt == VT_LPWSTR) to_utf8(v.pwszVal, d->name, 128);
            PropVariantClear(&v);
            // the interface's key: the container's GUID as text (device_list.cpp numbers the keys)
            PropVariantInit(&v);
            if (SUCCEEDED(props->GetValue(kContainerId, &v)) && v.vt == VT_CLSID && v.puuid != nullptr) {
                const GUID& g = *v.puuid;
                std::snprintf(d->group, sizeof(d->group), "%08lx-%04x-%04x-%02x%02x-%02x%02x%02x%02x%02x%02x",
                              static_cast<unsigned long>(g.Data1), g.Data2, g.Data3, g.Data4[0], g.Data4[1], g.Data4[2],
                              g.Data4[3], g.Data4[4], g.Data4[5], g.Data4[6], g.Data4[7]);
            }
            PropVariantClear(&v);
        }
        if (SUCCEEDED(dev->Activate(__uuidof(IAudioClient), CLSCTX_ALL, nullptr, reinterpret_cast<void**>(&client)))) {
            WAVEFORMATEX* mix = nullptr;
            if (SUCCEEDED(client->GetMixFormat(&mix))) {
                wasapi_parse_format(mix, &d->mix_rate, &d->mix_channels, &d->mix_format, &d->mix_valid_bits);
                CoTaskMemFree(mix);
            }
            REFERENCE_TIME def_period = 0, min_period = 0;
            if (SUCCEEDED(client->GetDevicePeriod(&def_period, &min_period))) {
                d->default_period_100ns = static_cast<uint64_t>(def_period);
                d->min_period_100ns = static_cast<uint64_t>(min_period);
            }
        }
        release(&client);
        release(&props);
        release(&dev);
        ++found;
    }
done:
    if (def_id) CoTaskMemFree(def_id);
    release(&def);
    release(&col);
    release(&en);
    return found;
}

int wasapi_exclusive_formats(const wchar_t* id, uint32_t max_channels, FormatSupport* out, int max) {
    static const uint32_t rates[] = {44100, 48000, 88200, 96000, 176400, 192000, 352800, 384000};
    static const SampleFormat formats[] = {FMT_I16, FMT_I24, FMT_I24_IN_32, FMT_I32, FMT_F32};
    IMMDeviceEnumerator* en = nullptr;
    IMMDevice* dev = nullptr;
    IAudioClient* client = nullptr;
    int found = -1;
    if (FAILED(CoCreateInstance(__uuidof(MMDeviceEnumerator), nullptr, CLSCTX_ALL, __uuidof(IMMDeviceEnumerator),
                                reinterpret_cast<void**>(&en))))
        return -1;
    if (SUCCEEDED(en->GetDevice(id, &dev)) &&
        SUCCEEDED(dev->Activate(__uuidof(IAudioClient), CLSCTX_ALL, nullptr, reinterpret_cast<void**>(&client)))) {
        found = 0;
        for (uint32_t ch = 1; ch <= max_channels; ++ch)
            for (uint32_t r : rates)
                for (SampleFormat f : formats) {
                    WAVEFORMATEXTENSIBLE w;
                    wasapi_make_format(&w, r, ch, f);
                    HRESULT hr = client->IsFormatSupported(AUDCLNT_SHAREMODE_EXCLUSIVE,
                                                           reinterpret_cast<WAVEFORMATEX*>(&w), nullptr);
                    if (hr == S_OK && found < max) out[found++] = {r, ch, f};
                }
    }
    release(&client);
    release(&dev);
    release(&en);
    return found;
}
