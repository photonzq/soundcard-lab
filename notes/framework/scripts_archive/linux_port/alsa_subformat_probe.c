/* Which subformats a card's PCM offers for S32_LE, and the significant bits ALSA reports for each (framework plan,
   Section 37.3). Build: cc alsa_subformat_probe.c -lasound. Usage: ./a.out hw:CARD=PCH,DEV=0 [capture|playback] */
#include <alsa/asoundlib.h>
#include <stdio.h>
#include <string.h>

int main(int argc, char** argv) {
    const char* name = argc > 1 ? argv[1] : "hw:0,0";
    const int capture = argc > 2 && strcmp(argv[2], "playback") == 0 ? 0 : 1;
    snd_pcm_t* pcm;
    int e = snd_pcm_open(&pcm, name, capture ? SND_PCM_STREAM_CAPTURE : SND_PCM_STREAM_PLAYBACK, SND_PCM_NONBLOCK);
    if (e < 0) { printf("open %s: %s\n", name, snd_strerror(e)); return 1; }
    printf("alsa-lib %s, PCM %s, %s\n", snd_asoundlib_version(), name, capture ? "capture" : "playback");
    for (int sf = 0; sf <= 3; ++sf) {
        snd_pcm_hw_params_t* hw;
        snd_pcm_hw_params_alloca(&hw);
        snd_pcm_hw_params_any(pcm, hw);
        snd_pcm_hw_params_set_access(pcm, hw, SND_PCM_ACCESS_RW_INTERLEAVED);
        snd_pcm_hw_params_set_format(pcm, hw, SND_PCM_FORMAT_S32_LE);
        int t = snd_pcm_hw_params_test_subformat(pcm, hw, (snd_pcm_subformat_t)sf);
        int s = t == 0 ? snd_pcm_hw_params_set_subformat(pcm, hw, (snd_pcm_subformat_t)sf) : t;
        int bits_refined = snd_pcm_hw_params_get_sbits(hw);
        snd_pcm_hw_params_set_channels(pcm, hw, 2);
        unsigned r = 48000;
        snd_pcm_hw_params_set_rate_near(pcm, hw, &r, NULL);
        int inst = s == 0 ? snd_pcm_hw_params(pcm, hw) : -1;
        printf("subformat %d (%s): test %d, set %d, sbits before install %d, install %d, sbits after %d\n", sf,
               snd_pcm_subformat_name((snd_pcm_subformat_t)sf), t, s, bits_refined, inst,
               inst == 0 ? snd_pcm_hw_params_get_sbits(hw) : -1);
        if (inst == 0) snd_pcm_hw_free(pcm);
    }
    snd_pcm_close(pcm);
    return 0;
}
