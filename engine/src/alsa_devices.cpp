// The ALSA endpoints (alsa_stream.h, audio_list and audio_exclusive_formats): the PCM "default" for shared mode and
// each card's PCM devices for exclusive mode (framework plan, Section 37.3; interfaces.md, Section 27.3).
#include "alsa_stream.h"

#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "alsa_common.h"
#include "platform.h"

// The PCM "default" exists (on a desktop, PipeWire's plugin) if it opens; the open is non-blocking and closed at once.
static bool default_opens(snd_pcm_stream_t dir) {
    snd_pcm_t* p = nullptr;
    if (snd_pcm_open(&p, "default", dir, SND_PCM_NONBLOCK) < 0) return false;
    snd_pcm_close(p);
    return true;
}

// The description ALSA's configuration gives the PCM "default", for example "Default ALSA Output (currently PipeWire
// Media Server)"; empty if it has none.
static void default_description(char* out, size_t n) {
    out[0] = 0;
    void** hints = nullptr;
    if (snd_device_name_hint(-1, "pcm", &hints) < 0) return;
    for (void** h = hints; *h != nullptr; ++h) {
        char* name = snd_device_name_get_hint(*h, "NAME");
        if (name != nullptr && std::strcmp(name, "default") == 0) {
            char* desc = snd_device_name_get_hint(*h, "DESC");
            if (desc != nullptr) {
                std::snprintf(out, n, "%s", desc);
                std::free(desc);
            }
        }
        std::free(name);
        if (out[0] != 0) break;
    }
    snd_device_name_free_hint(hints);
}

int audio_list(bool capture, DeviceInfo* out, int max, char* err, size_t errlen) {
    alsa_quiet_errors();
    const snd_pcm_stream_t dir = capture ? SND_PCM_STREAM_CAPTURE : SND_PCM_STREAM_PLAYBACK;
    int k = 0;
    if (k < max && default_opens(dir)) {
        DeviceInfo& d = out[k++];
        std::memset(&d, 0, sizeof(d));
        plat_utf8_to_wide("default", d.id, 256);
        char desc[160];
        default_description(desc, sizeof(desc));
        const bool pipewire = std::strstr(desc, "PipeWire") != nullptr;
        std::snprintf(d.name, sizeof(d.name), "Default %s%s", capture ? "input" : "output",
                      pipewire ? " (PipeWire)" : "");
        d.is_default = true;
        d.mix_rate = kAlsaSharedRate;
        d.mix_channels = kAlsaSharedChannels;
        d.mix_format = FMT_F32;
        d.mix_valid_bits = 32;
        std::snprintf(d.group, sizeof(d.group), "default");  // one interface, the sound server's (Section 185.3)
    }
    int card = -1;
    int cards = 0;
    while (snd_card_next(&card) == 0 && card >= 0 && k < max) {
        ++cards;
        char hw[32];
        std::snprintf(hw, sizeof(hw), "hw:%d", card);
        snd_ctl_t* ctl = nullptr;
        if (snd_ctl_open(&ctl, hw, 0) < 0) continue;
        snd_ctl_card_info_t* ci;
        snd_ctl_card_info_alloca(&ci);
        if (snd_ctl_card_info(ctl, ci) < 0) {
            snd_ctl_close(ctl);
            continue;
        }
        const char* card_id = snd_ctl_card_info_get_id(ci);
        const char* card_name = snd_ctl_card_info_get_name(ci);
        int dev = -1;
        while (snd_ctl_pcm_next_device(ctl, &dev) == 0 && dev >= 0 && k < max) {
            snd_pcm_info_t* pi;
            snd_pcm_info_alloca(&pi);
            snd_pcm_info_set_device(pi, static_cast<unsigned>(dev));
            snd_pcm_info_set_subdevice(pi, 0);
            snd_pcm_info_set_stream(pi, dir);
            if (snd_ctl_pcm_info(ctl, pi) < 0) continue;  // the device has no PCM of this direction
            DeviceInfo& d = out[k++];
            std::memset(&d, 0, sizeof(d));
            char id[96];
            std::snprintf(id, sizeof(id), "hw:CARD=%s,DEV=%d", card_id, dev);
            plat_utf8_to_wide(id, d.id, 256);
            std::snprintf(d.name, sizeof(d.name), "%s, %s", card_name, snd_pcm_info_get_name(pi));
            // a card's PCMs are one interface, run by the card's clock (framework_plan.md, Section 185.3)
            std::snprintf(d.group, sizeof(d.group), "card:%s", card_id);
        }
        snd_ctl_close(ctl);
    }
    if (k == 0 && cards == 0 && err != nullptr && errlen > 0) std::snprintf(err, errlen, "no sound card found");
    return k;
}

int audio_exclusive_formats(bool capture, const wchar_t* id, uint32_t max_channels, FormatSupport* out, int max) {
    alsa_quiet_errors();
    char name[256];
    plat_wide_to_utf8(id, name, sizeof(name));
    if (name[0] == 0 || std::strcmp(name, "default") == 0) return 0;
    snd_pcm_t* pcm = nullptr;
    if (snd_pcm_open(&pcm, name, capture ? SND_PCM_STREAM_CAPTURE : SND_PCM_STREAM_PLAYBACK, SND_PCM_NONBLOCK) < 0)
        return -1;
    snd_pcm_hw_params_t* any;
    snd_pcm_hw_params_alloca(&any);
    snd_pcm_hw_params_t* hw;
    snd_pcm_hw_params_alloca(&hw);
    snd_pcm_hw_params_t* pair;
    snd_pcm_hw_params_alloca(&pair);
    if (snd_pcm_hw_params_any(pcm, any) < 0) {
        snd_pcm_close(pcm);
        return -1;
    }
    snd_pcm_hw_params_set_access(pcm, any, SND_PCM_ACCESS_RW_INTERLEAVED);
    snd_pcm_hw_params_set_rate_resample(pcm, any, 0);
    // Channel counts up to max_channels, or up to the card's least count where that is more: a card that opens only
    // with all its channels (a USB interface with 6 and no 2-channel setting) is found too.
    unsigned ch_min = 0;
    if (snd_pcm_hw_params_get_channels_min(any, &ch_min) == 0 && ch_min > max_channels) max_channels = ch_min;
    static const unsigned rates[] = {44100, 48000, 88200, 96000, 176400, 192000, 352800, 384000};
    static const snd_pcm_format_t formats[] = {SND_PCM_FORMAT_S32_LE, SND_PCM_FORMAT_S24_3LE, SND_PCM_FORMAT_S16_LE,
                                               SND_PCM_FORMAT_FLOAT_LE};
    int k = 0;
    for (snd_pcm_format_t f : formats) {
        snd_pcm_hw_params_copy(hw, any);
        if (snd_pcm_hw_params_set_format(pcm, hw, f) < 0) continue;
        const SampleFormat sf = alsa_sample_format(f, snd_pcm_hw_params_get_sbits(hw));
        for (unsigned rate : rates) {
            for (uint32_t ch = 1; ch <= max_channels; ++ch) {
                if (snd_pcm_hw_params_test_channels(pcm, hw, ch) < 0) continue;
                if (snd_pcm_hw_params_test_rate(pcm, hw, rate, 0) < 0) continue;
                // Channels and rate are each possible with this format; check the pair together.
                snd_pcm_hw_params_copy(pair, hw);
                if (snd_pcm_hw_params_set_channels(pcm, pair, ch) < 0 ||
                    snd_pcm_hw_params_test_rate(pcm, pair, rate, 0) < 0)
                    continue;
                if (k < max) out[k] = FormatSupport{rate, ch, sf};
                ++k;
            }
        }
    }
    snd_pcm_close(pcm);
    return k < max ? k : max;
}
