// ALSA streams (alsa_stream.h; framework plan, Sections 37.1 and 37.2).
#include "alsa_stream.h"

#include <cerrno>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include <poll.h>
#include <pthread.h>
#include <sched.h>

#include "alsa_common.h"
#include "events.h"
#include "platform.h"
#include "ring.h"

static snd_pcm_t* pcm_of(AlsaStream* s) { return static_cast<snd_pcm_t*>(s->pcm); }

static void fail(char* err, size_t errlen, const char* what, int code) {
    if (err != nullptr && errlen > 0) std::snprintf(err, errlen, "%s: %s", what, snd_strerror(code));
}

// The PCM to open, from the configuration's identifier and mode (alsa_stream.h, audio_open).
static bool resolve(const StreamConfig* cfg, char* pcm, size_t n, char* err, size_t errlen) {
    char id[256] = "";
    if (cfg->device_id != nullptr) plat_wide_to_utf8(cfg->device_id, id, sizeof(id));
    const bool is_default = std::strcmp(id, "default") == 0;
    if (cfg->share == SHARE_SHARED) {
        if (id[0] != 0 && !is_default) {
            std::snprintf(err, errlen, "shared mode opens the PCM \"default\" only, not %s", id);
            return false;
        }
        std::snprintf(pcm, n, "default");
        return true;
    }
    if (is_default) {
        std::snprintf(err, errlen, "the PCM \"default\" is the sound server's: open it in shared mode");
        return false;
    }
    if (id[0] != 0) {
        std::snprintf(pcm, n, "%s", id);
        return true;
    }
    DeviceInfo devs[32];
    const int k = audio_list(!cfg->render, devs, 32, err, errlen);
    for (int i = 0; i < k; ++i) {
        char d[256];
        plat_wide_to_utf8(devs[i].id, d, sizeof(d));
        if (std::strcmp(d, "default") != 0) {
            std::snprintf(pcm, n, "%s", d);
            return true;
        }
    }
    std::snprintf(err, errlen, "no sound card with a %s PCM", cfg->render ? "playback" : "capture");
    return false;
}

// The friendly name of a card's PCM ("HDA Intel PCH, ALC283 Analog"), as the device list gives it.
static void friendly_name(const char* pcm_name, bool render, char* out, size_t n) {
    std::snprintf(out, n, "%s", pcm_name);
    DeviceInfo devs[32];
    char err[64];
    const int k = audio_list(!render, devs, 32, err, sizeof(err));
    for (int i = 0; i < k; ++i) {
        char d[256];
        plat_wide_to_utf8(devs[i].id, d, sizeof(d));
        if (std::strcmp(d, pcm_name) == 0) {
            std::snprintf(out, n, "%s", devs[i].name);
            return;
        }
    }
}

// The mixer of a PCM: hw:CARD=<card> for hw:CARD=<card>,DEV=<n>, the control "default" for the shared PCM.
static void mixer_of(const char* pcm_name, char* out, size_t n) {
    if (std::strncmp(pcm_name, "hw:CARD=", 8) == 0) {
        const char* comma = std::strchr(pcm_name, ',');
        const size_t len = comma != nullptr ? static_cast<size_t>(comma - pcm_name) : std::strlen(pcm_name);
        std::snprintf(out, n, "%.*s", static_cast<int>(len), pcm_name);
    } else {
        std::snprintf(out, n, "default");
    }
}

int audio_open(AlsaStream* s, const StreamConfig* cfg, char* err, size_t errlen) {
    std::memset(s, 0, sizeof(*s));
    alsa_quiet_errors();
    char pcm_name[256];
    if (!resolve(cfg, pcm_name, sizeof(pcm_name), err, errlen)) return -1;
    const bool shared = cfg->share == SHARE_SHARED;
    const snd_pcm_stream_t dir = cfg->render ? SND_PCM_STREAM_PLAYBACK : SND_PCM_STREAM_CAPTURE;
    snd_pcm_t* pcm = nullptr;
    int e = snd_pcm_open(&pcm, pcm_name, dir, SND_PCM_NONBLOCK);
    if (e < 0) {
        if (e == -EBUSY)
            std::snprintf(err, errlen,
                          "%s is in use: PipeWire or another program holds the card; stop what plays on it, or wait "
                          "a few seconds for PipeWire to suspend it",
                          pcm_name);
        else
            fail(err, errlen, pcm_name, e);
        return -1;
    }
    snd_pcm_hw_params_t* hw;
    snd_pcm_hw_params_alloca(&hw);
    snd_pcm_hw_params_any(pcm, hw);
    e = snd_pcm_hw_params_set_access(pcm, hw, SND_PCM_ACCESS_RW_INTERLEAVED);
    if (e < 0) {
        fail(err, errlen, "interleaved access", e);
        snd_pcm_close(pcm);
        return -1;
    }
    if (!shared) snd_pcm_hw_params_set_rate_resample(pcm, hw, 0);  // the card's own rates only

    // The format: 32-bit float for the shared PCM; for a card the one asked for, or the first it accepts of
    // int24-in-32 or int32 (both S32_LE), packed int24, int16, float32.
    snd_pcm_format_t fmt = SND_PCM_FORMAT_UNKNOWN;
    if (shared) {
        fmt = SND_PCM_FORMAT_FLOAT_LE;
    } else if (cfg->format != FMT_UNKNOWN) {
        fmt = alsa_format_of(cfg->format);
    } else {
        static const snd_pcm_format_t order[] = {SND_PCM_FORMAT_S32_LE, SND_PCM_FORMAT_S24_3LE, SND_PCM_FORMAT_S16_LE,
                                                 SND_PCM_FORMAT_FLOAT_LE};
        for (snd_pcm_format_t f : order)
            if (snd_pcm_hw_params_test_format(pcm, hw, f) == 0) {
                fmt = f;
                break;
            }
    }
    e = fmt == SND_PCM_FORMAT_UNKNOWN ? -EINVAL : snd_pcm_hw_params_set_format(pcm, hw, fmt);
    if (e < 0) {
        fail(err, errlen, "no format the engine converts", e);
        snd_pcm_close(pcm);
        return -1;
    }
    unsigned channels = cfg->channels != 0 ? cfg->channels : kAlsaSharedChannels;
    e = snd_pcm_hw_params_set_channels_near(pcm, hw, &channels);
    if (e < 0) {
        fail(err, errlen, "channels", e);
        snd_pcm_close(pcm);
        return -1;
    }
    unsigned rate = cfg->rate != 0 ? cfg->rate : kAlsaSharedRate;
    // Never silently substitute a neighbouring rate for an explicit measurement rate.
    e = !shared && cfg->rate ? snd_pcm_hw_params_set_rate(pcm, hw, rate, 0)
                             : snd_pcm_hw_params_set_rate_near(pcm, hw, &rate, nullptr);
    if (e < 0) {
        fail(err, errlen, "rate", e);
        snd_pcm_close(pcm);
        return -1;
    }
    // Buffer and period. Event-driven: the period is buffer_100ns (0: 10 ms), the buffer four periods for an input and
    // three for an output, which the render loop keeps full. Timer-driven: the buffer is buffer_100ns (0: 200 ms) and
    // the period a quarter of it, at most 10 ms.
    const bool event = cfg->wait == WAIT_EVENT;
    snd_pcm_uframes_t period, buffer;
    if (event) {
        const uint64_t p100 = cfg->buffer_100ns != 0 ? cfg->buffer_100ns : 100000;
        period = static_cast<snd_pcm_uframes_t>(std::llround(static_cast<double>(p100) * 1e-7 * rate));
        buffer = period * (cfg->render ? 3 : 4);
    } else {
        const uint64_t b100 = cfg->buffer_100ns != 0 ? cfg->buffer_100ns : 2000000;
        buffer = static_cast<snd_pcm_uframes_t>(std::llround(static_cast<double>(b100) * 1e-7 * rate));
        period = buffer / 4;
        if (period > rate / 100) period = rate / 100;
    }
    if (period < 16) period = 16;
    snd_pcm_hw_params_set_period_size_near(pcm, hw, &period, nullptr);
    snd_pcm_hw_params_set_buffer_size_near(pcm, hw, &buffer);
    e = snd_pcm_hw_params(pcm, hw);
    if (e < 0) {
        fail(err, errlen, "hardware parameters", e);
        snd_pcm_close(pcm);
        return -1;
    }
    snd_pcm_hw_params_get_period_size(hw, &period, nullptr);
    snd_pcm_hw_params_get_buffer_size(hw, &buffer);
    snd_pcm_hw_params_get_rate(hw, &rate, nullptr);
    snd_pcm_hw_params_get_channels(hw, &channels);
    const int sbits = snd_pcm_hw_params_get_sbits(hw);

    // Software parameters: time stamps on CLOCK_MONOTONIC; the stream started by the loop, never stopped by ALSA on an
    // overrun or underrun (the stop threshold is the boundary); an output silences what it played, so that a late
    // write plays zeros, not old frames.
    snd_pcm_sw_params_t* sw;
    snd_pcm_sw_params_alloca(&sw);
    snd_pcm_sw_params_current(pcm, sw);
    snd_pcm_uframes_t boundary = 0;
    snd_pcm_sw_params_get_boundary(sw, &boundary);
    snd_pcm_sw_params_set_tstamp_mode(pcm, sw, SND_PCM_TSTAMP_ENABLE);
    const bool mono = snd_pcm_sw_params_set_tstamp_type(pcm, sw, SND_PCM_TSTAMP_TYPE_MONOTONIC) == 0;
    snd_pcm_sw_params_set_avail_min(pcm, sw, period);
    snd_pcm_sw_params_set_start_threshold(pcm, sw, boundary);
    snd_pcm_sw_params_set_stop_threshold(pcm, sw, boundary);
    if (cfg->render) {
        snd_pcm_sw_params_set_silence_threshold(pcm, sw, 0);
        snd_pcm_sw_params_set_silence_size(pcm, sw, boundary);
    }
    e = snd_pcm_sw_params(pcm, sw);
    if (e < 0) {
        fail(err, errlen, "software parameters", e);
        snd_pcm_close(pcm);
        return -1;
    }
    e = snd_pcm_prepare(pcm);
    if (e < 0) {
        fail(err, errlen, "prepare", e);
        snd_pcm_close(pcm);
        return -1;
    }

    s->pcm = pcm;
    s->render = cfg->render;
    s->share = cfg->share;
    s->wait = cfg->wait;
    s->format = alsa_sample_format(fmt, sbits);
    s->rate = rate;
    s->channels = channels;
    s->valid_bits = sbits > 0 ? static_cast<uint32_t>(sbits) : format_bytes(s->format) * 8;
    s->buffer_frames = static_cast<uint32_t>(buffer);
    s->period_frames = static_cast<uint32_t>(period);
    s->poll_ms = cfg->poll_ms != 0 ? cfg->poll_ms : 2;
    s->period_100ns = static_cast<uint64_t>(std::llround(static_cast<double>(period) * 1e7 / rate));
    s->buffer_100ns = static_cast<uint64_t>(std::llround(static_cast<double>(buffer) * 1e7 / rate));
    s->rt_priority = cfg->rt_priority;
    s->tstamp_monotonic = mono;
    std::snprintf(s->pcm_name, sizeof(s->pcm_name), "%s", pcm_name);
    plat_utf8_to_wide(pcm_name, s->id, 256);
    mixer_of(pcm_name, s->mixer_name, sizeof(s->mixer_name));
    if (shared)
        std::snprintf(s->name, sizeof(s->name), "Default %s", cfg->render ? "output" : "input");
    else
        friendly_name(pcm_name, cfg->render, s->name, sizeof(s->name));
    s->io = std::calloc(static_cast<size_t>(buffer) * channels, format_bytes(s->format));
    if (s->io == nullptr) {
        std::snprintf(err, errlen, "out of memory");
        audio_close(s);
        return -1;
    }
    return 0;
}

int audio_start(AlsaStream* s) {
    if (s->render) return 0;  // the render loop starts its stream after the first fill
    s->frames = 0;
    return snd_pcm_start(pcm_of(s)) < 0 ? -1 : 0;
}

int audio_stop(AlsaStream* s) { return s->pcm != nullptr && snd_pcm_drop(pcm_of(s)) < 0 ? -1 : 0; }

void audio_close(AlsaStream* s) {
    if (s->mixer != nullptr) snd_mixer_close(static_cast<snd_mixer_t*>(s->mixer));
    if (s->pcm != nullptr) snd_pcm_close(pcm_of(s));
    std::free(s->io);
    std::memset(s, 0, sizeof(*s));
}

bool audio_effects_refresh(AlsaStream*) { return false; }

// ---- volume ------------------------------------------------------------------------------------------------------

static snd_mixer_elem_t* find_elem(snd_mixer_t* m, const char* name) {
    snd_mixer_selem_id_t* sid;
    snd_mixer_selem_id_alloca(&sid);
    snd_mixer_selem_id_set_index(sid, 0);
    snd_mixer_selem_id_set_name(sid, name);
    return snd_mixer_find_selem(m, sid);
}

static void open_mixer(AlsaStream* s) {
    s->mixer_tried = true;
    snd_mixer_t* m = nullptr;
    if (snd_mixer_open(&m, 0) < 0) return;
    if (snd_mixer_attach(m, s->mixer_name) < 0 || snd_mixer_selem_register(m, nullptr, nullptr) < 0 ||
        snd_mixer_load(m) < 0) {
        snd_mixer_close(m);
        return;
    }
    snd_mixer_elem_t* el = nullptr;
    if (s->render) {
        el = find_elem(m, "Master");
        if (el == nullptr || !snd_mixer_selem_has_playback_volume(el)) el = find_elem(m, "PCM");
        if (el != nullptr && !snd_mixer_selem_has_playback_volume(el)) el = nullptr;
    } else {
        el = find_elem(m, "Capture");
        if (el != nullptr && !snd_mixer_selem_has_capture_volume(el)) el = nullptr;
    }
    if (el == nullptr) {
        snd_mixer_close(m);
        return;
    }
    s->mixer = m;
    s->mixer_elem = el;
}

bool audio_volume_read(AlsaStream* s, VolumeReading* v) {
    std::memset(v, 0, sizeof(*v));
    if (s->mixer == nullptr && !s->mixer_tried) open_mixer(s);
    if (s->mixer == nullptr) return false;
    snd_mixer_t* m = static_cast<snd_mixer_t*>(s->mixer);
    snd_mixer_elem_t* el = static_cast<snd_mixer_elem_t*>(s->mixer_elem);
    // Take in the changes since the last reading; poll with no wait, so that a blocking control never blocks here.
    struct pollfd fds[8];
    const int nfd = snd_mixer_poll_descriptors(m, fds, 8);
    if (nfd > 0 && poll(fds, static_cast<nfds_t>(nfd), 0) > 0) snd_mixer_handle_events(m);
    const snd_mixer_selem_channel_id_t ch = SND_MIXER_SCHN_FRONT_LEFT;
    long lo = 0, hi = 0, val = 0, cdb = 0;
    int on = 1;
    bool have_db;
    if (s->render) {
        snd_mixer_selem_get_playback_volume_range(el, &lo, &hi);
        snd_mixer_selem_get_playback_volume(el, ch, &val);
        have_db = snd_mixer_selem_get_playback_dB(el, ch, &cdb) == 0;
        if (snd_mixer_selem_has_playback_switch(el)) snd_mixer_selem_get_playback_switch(el, ch, &on);
    } else {
        snd_mixer_selem_get_capture_volume_range(el, &lo, &hi);
        snd_mixer_selem_get_capture_volume(el, ch, &val);
        have_db = snd_mixer_selem_get_capture_dB(el, ch, &cdb) == 0;
        if (snd_mixer_selem_has_capture_switch(el)) snd_mixer_selem_get_capture_switch(el, ch, &on);
    }
    v->scalar = hi > lo ? static_cast<double>(val - lo) / static_cast<double>(hi - lo) : 0.0;
    const bool card = std::strcmp(s->mixer_name, "default") != 0;
    if (have_db) {
        v->db = static_cast<double>(cdb) / 100.0;  // ALSA gives hundredths of a dB
    } else if (!card) {
        // PipeWire's control: the value is the cube root of the linear gain (ctl_pipewire.c, VOLUME_METHOD_CUBIC).
        v->db = v->scalar > 1e-6 ? 60.0 * std::log10(v->scalar) : -360.0;
    } else {
        return false;  // a card element without dB information
    }
    v->mute = on == 0;
    v->hardware = card;
    v->known = true;
    return true;
}

// ---- loops -------------------------------------------------------------------------------------------------------

static void raise_priority(AlsaStream* s, const char* what) {
    s->rt_active = false;
    if (s->rt_priority == 0) {
        std::printf("%s thread: normal priority (--rt-priority 0)\n", what);
        std::fflush(stdout);
        return;
    }
    sched_param sp = {};
    sp.sched_priority = static_cast<int>(s->rt_priority);
    const int e = pthread_setschedparam(pthread_self(), SCHED_FIFO, &sp);
    if (e == 0) {
        s->rt_active = true;
        std::printf("%s thread: real-time priority %u (SCHED_FIFO)\n", what, s->rt_priority);
    } else {
        std::printf("%s thread: normal priority; SCHED_FIFO %u was refused (%s): see engine/README.md, the audio "
                    "group and its limit\n",
                    what, s->rt_priority, std::strerror(e));
    }
    std::fflush(stdout);
}

// One status of the PCM: its state, the frames available, the delay, and the time the hardware pointer was read, in
// units of 100 ns on CLOCK_MONOTONIC.
struct Snap {
    snd_pcm_state_t state;
    uint64_t avail;
    int64_t delay;
    uint64_t t100;
};

static int snap(AlsaStream* s, snd_pcm_status_t* st, Snap* o) {
    const int e = snd_pcm_status(pcm_of(s), st);
    if (e < 0) return e;
    o->state = snd_pcm_status_get_state(st);
    o->avail = snd_pcm_status_get_avail(st);
    o->delay = snd_pcm_status_get_delay(st);
    snd_htimestamp_t ts;
    snd_pcm_status_get_htstamp(st, &ts);
    if (s->tstamp_monotonic && (ts.tv_sec != 0 || ts.tv_nsec != 0))
        o->t100 = static_cast<uint64_t>(ts.tv_sec) * 10000000ull + static_cast<uint64_t>(ts.tv_nsec) / 100u;
    else
        o->t100 = plat_monotonic_100ns();
    return 0;
}

// Wait for the next read or write: on the PCM's descriptors (event-driven) or the poll interval (timer-driven).
// Returns 0, or a negative errno from the wait.
static int wait_next(AlsaStream* s) {
    if (s->wait == WAIT_EVENT) {
        const int r = snd_pcm_wait(pcm_of(s), 500);
        return r < 0 ? r : 0;
    }
    plat_sleep_ms(s->poll_ms);
    return 0;
}

static bool device_gone(int code) { return code == -ENODEV || code == -EBADFD || code == -ENXIO; }

// A PCM that stopped after all (an xrun on a plugin that ignores the stop threshold, a suspend): prepare it again.
static int recover(AlsaStream* s, snd_pcm_state_t state) {
    snd_pcm_t* pcm = pcm_of(s);
    if (state == SND_PCM_STATE_SUSPENDED) {
        int r;
        for (int i = 0; i < 100 && (r = snd_pcm_resume(pcm)) == -EAGAIN; ++i) plat_sleep_ms(10);
        if (r == 0) return 0;
    }
    return snd_pcm_prepare(pcm);
}

int audio_capture_loop(AlsaStream* s, Ingest* in, std::atomic<int>* stop, long* code_out) {
    raise_priority(s, "capture");
    snd_pcm_t* pcm = pcm_of(s);
    snd_pcm_status_t* st;
    snd_pcm_status_alloca(&st);
    const double fs = static_cast<double>(s->rate);
    int end = LOOP_STOPPED;
    *code_out = 0;
    uint32_t pending = 0;     // flags for the next packet
    bool have_next = false;   // next_t is the expected capture time of the next frame
    double next_t = 0.0;
    bool restarted = false;   // the PCM was prepared and started again: count the frames lost meanwhile by time
    while (stop->load(std::memory_order_relaxed) == 0) {
        int e = wait_next(s);
        Snap sn;
        if (e == 0 || e == -EPIPE || e == -ESTRPIPE || e == -EINTR) e = snap(s, st, &sn);
        if (e < 0) {
            *code_out = e;
            end = device_gone(e) ? LOOP_DEVICE_LOST : LOOP_ERROR;
            break;
        }
        if (sn.state == SND_PCM_STATE_DISCONNECTED) {
            *code_out = -ENODEV;
            end = LOOP_DEVICE_LOST;
            break;
        }
        if (sn.state == SND_PCM_STATE_XRUN || sn.state == SND_PCM_STATE_SUSPENDED) {
            e = recover(s, sn.state);
            if (e == 0) e = snd_pcm_start(pcm);
            if (e < 0) {
                *code_out = e;
                end = device_gone(e) ? LOOP_DEVICE_LOST : LOOP_ERROR;
                break;
            }
            restarted = true;
            pending |= BLK_DISCONTINUITY;
            continue;
        }
        uint64_t a = sn.avail;
        if (a == 0) continue;
        // An overrun: the hardware overwrote the oldest frames. Skip them and one period more (the hardware may be
        // writing there now) and count them, so that the ingest fills them with zeros.
        if (a > s->buffer_frames) {
            uint64_t lost = a - s->buffer_frames + s->period_frames;
            if (lost > a) lost = a;
            const snd_pcm_sframes_t f = snd_pcm_forward(pcm, static_cast<snd_pcm_uframes_t>(lost));
            if (f > 0) {
                s->frames += static_cast<uint64_t>(f);
                a -= static_cast<uint64_t>(f);
            }
            pending |= BLK_DISCONTINUITY;
        }
        // Eq. (118): the first available frame was captured a / fs before the time stamp.
        const double t0 = static_cast<double>(sn.t100) - static_cast<double>(a) * 1e7 / fs;
        if (restarted) {  // the frames between the last frame read and this one were lost while the PCM was stopped
            if (have_next && t0 > next_t) s->frames += static_cast<uint64_t>(std::llround((t0 - next_t) * fs * 1e-7));
            restarted = false;
        }
        uint64_t done = 0;
        bool failed = false;
        while (a > 0) {
            const uint64_t n = a < s->buffer_frames ? a : s->buffer_frames;
            const snd_pcm_sframes_t r = snd_pcm_readi(pcm, s->io, static_cast<snd_pcm_uframes_t>(n));
            if (r == -EAGAIN || r == 0) break;
            if (r < 0) {
                if (r == -EPIPE || r == -ESTRPIPE) break;  // the next status shows the xrun or the suspend
                *code_out = static_cast<long>(r);
                end = device_gone(static_cast<int>(r)) ? LOOP_DEVICE_LOST : LOOP_ERROR;
                failed = true;
                break;
            }
            const uint64_t qpc = static_cast<uint64_t>(std::llround(t0 + static_cast<double>(done) * 1e7 / fs));
            ingest_packet(in, s->io, static_cast<uint32_t>(r), s->frames, qpc, pending);
            pending = 0;
            s->frames += static_cast<uint64_t>(r);
            done += static_cast<uint64_t>(r);
            a -= static_cast<uint64_t>(r);
        }
        if (failed) break;
        next_t = t0 + static_cast<double>(done) * 1e7 / fs;
        have_next = true;
    }
    if (end == LOOP_DEVICE_LOST)
        event_write(in->events, in->stream_id, EV_DEVICE_LOST, ring_write_count(in->ring), 0, in->session,
                    static_cast<uint64_t>(static_cast<uint32_t>(*code_out)), 0, nullptr);
    return end;
}

// Render n frames at the output's next index and write them; returns 0 or a negative errno.
static int write_frames(AlsaStream* s, Output* out, uint64_t n, uint64_t play, uint64_t qpc) {
    const float* x = output_render(out, static_cast<uint32_t>(n), play, qpc, 0);
    convert_from_samples(s->format, x, s->io, n * s->channels);
    const uint32_t bpf = format_bytes(s->format) * s->channels;
    const char* p = static_cast<const char*>(s->io);
    uint64_t left = n;
    for (int tries = 0; left > 0 && tries < 50; ++tries) {
        const snd_pcm_sframes_t r = snd_pcm_writei(pcm_of(s), p, static_cast<snd_pcm_uframes_t>(left));
        if (r == -EAGAIN) {
            snd_pcm_wait(pcm_of(s), 10);
            continue;
        }
        if (r < 0) return static_cast<int>(r);
        p += static_cast<uint64_t>(r) * bpf;
        left -= static_cast<uint64_t>(r);
    }
    return left == 0 ? 0 : -EAGAIN;
}

int audio_render_loop(AlsaStream* s, Output* out, std::atomic<int>* stop, long* code_out, const RenderLoopConfig* cfg) {
    raise_priority(s, "render");
    snd_pcm_t* pcm = pcm_of(s);
    snd_pcm_status_t* st;
    snd_pcm_status_alloca(&st);
    const double fs = static_cast<double>(s->rate);
    // The queue: event-driven, the whole buffer (the loop wakes when a period has played); timer-driven, queue_frames,
    // at most the buffer less a period.
    uint64_t target = s->buffer_frames;
    if (s->wait != WAIT_EVENT) {
        target = cfg->queue_frames;
        const uint64_t room = s->buffer_frames > s->period_frames ? s->buffer_frames - s->period_frames : s->buffer_frames;
        if (target == 0 || target > room) target = room;
    }
    if (target > out->largest_write) target = out->largest_write;
    int end = LOOP_STOPPED;
    *code_out = 0;
    s->frames = 0;  // frames written plus frames skipped: the device's time line
    int e = write_frames(s, out, target, 0, 0);
    if (e == 0) e = snd_pcm_start(pcm);
    if (e < 0) {
        *code_out = e;
        return LOOP_ERROR;
    }
    s->frames = target;
    const uint64_t t_start = plat_monotonic_100ns();
    bool stalled = false;
    uint64_t dry_t = 0;  // when the queue last seen would run dry (xrun fallback)
    while (stop->load(std::memory_order_relaxed) == 0) {
        e = wait_next(s);
        if (cfg->stall_ms > 0 && !stalled && plat_monotonic_100ns() - t_start >= uint64_t{cfg->stall_after_ms} * 10000) {
            stalled = true;
            plat_sleep_ms(cfg->stall_ms);  // debug: the render thread is late on purpose
        }
        Snap sn;
        if (e == 0 || e == -EPIPE || e == -ESTRPIPE || e == -EINTR) e = snap(s, st, &sn);
        if (e < 0) {
            *code_out = e;
            end = device_gone(e) ? LOOP_DEVICE_LOST : LOOP_ERROR;
            break;
        }
        if (sn.state == SND_PCM_STATE_DISCONNECTED) {
            *code_out = -ENODEV;
            end = LOOP_DEVICE_LOST;
            break;
        }
        if (sn.state == SND_PCM_STATE_XRUN || sn.state == SND_PCM_STATE_SUSPENDED) {
            // The PCM stopped after all: the frames that would have played since the queue ran dry are skipped, and
            // the stream is filled and started again.
            const uint64_t now = plat_monotonic_100ns();
            const uint64_t k = dry_t != 0 && now > dry_t
                                   ? static_cast<uint64_t>(std::llround(static_cast<double>(now - dry_t) * 1e-7 * fs))
                                   : 0;
            if (k > 0) {
                output_skip(out, k, s->frames + k, now);
                s->frames += k;
            }
            event_write(out->events, out->stream_id, EV_UNDERRUN, output_next_index(out), now, out->session, 0,
                        s->frames, "xrun");
            e = recover(s, sn.state);
            if (e == 0) e = write_frames(s, out, target, s->frames, now);
            if (e == 0) e = snd_pcm_start(pcm);
            if (e < 0) {
                *code_out = e;
                end = device_gone(e) ? LOOP_DEVICE_LOST : LOOP_ERROR;
                break;
            }
            s->frames += target;
            dry_t = 0;
            continue;
        }
        // Eq. (119): the play position is the frames written less the delay. With the stream running free, a delay
        // below zero means the device has played that many frames of silence past the last frame written.
        const int64_t d = sn.delay;
        const uint64_t play = d >= 0 ? (s->frames > static_cast<uint64_t>(d) ? s->frames - static_cast<uint64_t>(d) : 0)
                                     : s->frames + static_cast<uint64_t>(-d);
        const uint64_t qpc = sn.t100;
        if (play > s->frames + cfg->tolerance_frames) {  // the device played frames that were never written
            const uint64_t k = play - s->frames;
            output_skip(out, k, play, qpc);
            const snd_pcm_sframes_t f = snd_pcm_forward(pcm, static_cast<snd_pcm_uframes_t>(k));
            if (f < static_cast<snd_pcm_sframes_t>(k))
                std::printf("render: the write position could be moved on by %ld of %llu frames\n",
                            static_cast<long>(f), static_cast<unsigned long long>(k));
            s->frames += k;
        }
        const uint64_t queued = s->frames > play ? s->frames - play : 0;
        if (queued == 0)
            event_write(out->events, out->stream_id, EV_UNDERRUN, output_next_index(out), qpc, out->session, 0, play,
                        "empty");
        uint64_t n = target > queued ? target - queued : 0;
        const uint64_t space = s->buffer_frames > queued ? s->buffer_frames - queued : 0;
        if (n > space) n = space;
        if (n > out->largest_write) n = out->largest_write;
        if (n > 0) {
            e = write_frames(s, out, n, play, qpc);
            if (e == -EPIPE || e == -ESTRPIPE) continue;  // the next status shows the xrun or the suspend
            if (e < 0) {
                *code_out = e;
                end = device_gone(e) ? LOOP_DEVICE_LOST : LOOP_ERROR;
                break;
            }
            s->frames += n;
        }
        const uint64_t ahead = s->frames > play ? s->frames - play : 0;
        dry_t = qpc + static_cast<uint64_t>(std::llround(static_cast<double>(ahead) * 1e7 / fs));
    }
    if (end == LOOP_DEVICE_LOST)
        event_write(out->events, out->stream_id, EV_DEVICE_LOST, output_next_index(out), 0, out->session,
                    static_cast<uint64_t>(static_cast<uint32_t>(*code_out)), 0, nullptr);
    return end;
}
