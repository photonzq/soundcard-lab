// Read-only probe: what signal processing Windows applies to each capture endpoint in shared mode, and whether a
// stream can bypass it (raw mode) or switch it off (IAudioEffectsManager). Streams are initialised but never started.
// Build from a Visual Studio x64 developer prompt:  cl /EHsc /O2 mic_effects_probe.cpp ole32.lib propsys.lib
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <initguid.h>
#include <audioclient.h>
#include <propkeydef.h>
#include <functiondiscoverykeys_devpkey.h>
#include <mmdeviceapi.h>
#include <propkey.h>
#include <cstdio>

static const char* effect_name(const GUID& g) {
    static const char* names[] = {"acoustic echo cancellation", "noise suppression", "automatic gain control",
                                  "beamforming", "constant tone removal", "equalizer", "loudness equalizer",
                                  "bass boost", "virtual surround", "virtual headphones", "speaker fill",
                                  "room correction", "bass management", "environmental effects", "speaker protection",
                                  "speaker compensation", "dynamic range compression", "far-field beamforming",
                                  "deep noise suppression"};
    const unsigned char tail[8] = {0x8c, 0x70, 0x2c, 0x27, 0xd7, 0xf0, 0x01, 0xfa};
    if (g.Data2 == 0x8211 && g.Data3 == 0x11e2 && memcmp(g.Data4, tail, 8) == 0 && g.Data1 >= 0x6f64adbe &&
        g.Data1 <= 0x6f64add0)
        return names[g.Data1 - 0x6f64adbe];
    return nullptr;
}

static void list_effects(IMMDevice* dev, AUDIO_STREAM_CATEGORY cat, bool raw, const char* label) {
    IAudioClient2* c = nullptr;
    if (FAILED(dev->Activate(__uuidof(IAudioClient2), CLSCTX_ALL, nullptr, (void**)&c))) {
        std::printf("    %s: no IAudioClient2\n", label);
        return;
    }
    AudioClientProperties p = {};
    p.cbSize = sizeof(p);
    p.eCategory = cat;
    p.Options = raw ? AUDCLNT_STREAMOPTIONS_RAW : AUDCLNT_STREAMOPTIONS_NONE;
    HRESULT hr = c->SetClientProperties(&p);
    if (FAILED(hr)) {
        std::printf("    %s: SetClientProperties failed 0x%08lx\n", label, (unsigned long)hr);
        c->Release();
        return;
    }
    WAVEFORMATEX* mix = nullptr;
    c->GetMixFormat(&mix);
    hr = c->Initialize(AUDCLNT_SHAREMODE_SHARED, 0, 2000000, 0, mix, nullptr);
    CoTaskMemFree(mix);
    if (FAILED(hr)) {
        std::printf("    %s: Initialize failed 0x%08lx\n", label, (unsigned long)hr);
        c->Release();
        return;
    }
    IAudioEffectsManager* m = nullptr;
    hr = c->GetService(__uuidof(IAudioEffectsManager), (void**)&m);
    if (FAILED(hr)) {
        std::printf("    %s: no effects manager (0x%08lx)\n", label, (unsigned long)hr);
        c->Release();
        return;
    }
    AUDIO_EFFECT* e = nullptr;
    UINT32 n = 0;
    m->GetAudioEffects(&e, &n);
    std::printf("    %s: %u effect(s)\n", label, n);
    for (UINT32 i = 0; i < n; ++i) {
        const char* nm = effect_name(e[i].id);
        wchar_t gs[64];
        StringFromGUID2(e[i].id, gs, 64);
        std::printf("      %-28s %s, %s", nm ? nm : "(other)", e[i].state == AUDIO_EFFECT_STATE_ON ? "on" : "off",
                    e[i].canSetState ? "settable" : "fixed");
        if (!nm) std::printf("  %ls", gs);
        if (e[i].canSetState && e[i].state == AUDIO_EFFECT_STATE_ON) {
            HRESULT h2 = m->SetAudioEffectState(e[i].id, AUDIO_EFFECT_STATE_OFF);
            std::printf("  -> switching off on this stream: 0x%08lx", (unsigned long)h2);
        }
        std::printf("\n");
    }
    CoTaskMemFree(e);
    if (n > 0) {  // read back after the attempts
        m->GetAudioEffects(&e, &n);
        int on = 0;
        for (UINT32 i = 0; i < n; ++i) on += e[i].state == AUDIO_EFFECT_STATE_ON;
        std::printf("      after: %d of %u on\n", on, n);
        CoTaskMemFree(e);
    }
    m->Release();
    c->Release();
}

int main() {
    CoInitializeEx(nullptr, COINIT_MULTITHREADED);
    IMMDeviceEnumerator* en = nullptr;
    CoCreateInstance(__uuidof(MMDeviceEnumerator), nullptr, CLSCTX_ALL, __uuidof(IMMDeviceEnumerator), (void**)&en);
    IMMDeviceCollection* col = nullptr;
    en->EnumAudioEndpoints(eCapture, DEVICE_STATE_ACTIVE, &col);
    UINT cnt = 0;
    col->GetCount(&cnt);
    for (UINT i = 0; i < cnt; ++i) {
        IMMDevice* dev = nullptr;
        col->Item(i, &dev);
        IPropertyStore* ps = nullptr;
        dev->OpenPropertyStore(STGM_READ, &ps);
        PROPVARIANT v;
        PropVariantInit(&v);
        ps->GetValue(PKEY_Device_FriendlyName, &v);
        std::printf("capture %u: %ls\n", i, v.vt == VT_LPWSTR ? v.pwszVal : L"?");
        PropVariantClear(&v);
        ps->GetValue(PKEY_Devices_AudioDevice_RawProcessingSupported, &v);
        std::printf("  raw processing supported: %s\n",
                    v.vt == VT_BOOL ? (v.boolVal ? "yes" : "no") : "not stated");
        PropVariantClear(&v);
        ps->GetValue(PKEY_AudioEndpoint_Disable_SysFx, &v);
        std::printf("  system effects disabled (endpoint setting): %s\n",
                    v.vt == VT_UI4 ? (v.ulVal ? "yes" : "no") : "not stated");
        PropVariantClear(&v);
        ps->Release();
        list_effects(dev, AudioCategory_Other, false, "category Other");
        list_effects(dev, AudioCategory_Other, true, "category Other, raw");
        list_effects(dev, AudioCategory_Communications, false, "category Communications");
        list_effects(dev, AudioCategory_Communications, true, "category Communications, raw");
        dev->Release();
    }
    col->Release();
    en->Release();
    CoUninitialize();
    return 0;
}
