// A smoke test of the NDK toolchain for the Android port (plan Section 159.9): it builds for arm64-v8a against AAudio
// and, when run on a phone, opens and closes the default output and input, printing what each stream reports. It uses
// only calls of API 26, below the port's floor of API 28 (Section 159.10).
#include <aaudio/AAudio.h>

#include <cstdio>

static void report(aaudio_direction_t dir) {
    const char* name = dir == AAUDIO_DIRECTION_INPUT ? "input" : "output";
    AAudioStreamBuilder* b = nullptr;
    if (AAudio_createStreamBuilder(&b) != AAUDIO_OK) {
        std::printf("%s: no stream builder\n", name);
        return;
    }
    AAudioStreamBuilder_setDirection(b, dir);
    AAudioStream* s = nullptr;
    const aaudio_result_t r = AAudioStreamBuilder_openStream(b, &s);
    if (r == AAUDIO_OK) {
        std::printf("%s: %d Hz, %d channels, format %d, sharing mode %d\n", name, AAudioStream_getSampleRate(s),
                    AAudioStream_getChannelCount(s), AAudioStream_getFormat(s), AAudioStream_getSharingMode(s));
        AAudioStream_close(s);
    } else {
        std::printf("%s: not opened: %s\n", name, AAudio_convertResultToText(r));
    }
    AAudioStreamBuilder_delete(b);
}

int main() {
    report(AAUDIO_DIRECTION_OUTPUT);
    report(AAUDIO_DIRECTION_INPUT);
    return 0;
}
