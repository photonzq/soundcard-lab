// What only the app's Java side can read on Android, reported into the engine by the app (framework_plan.md, Section
// 159.28; interfaces.md, Section 27.7): the media volume that Android applies to the engine's output, and the effects
// that Android applies to the engine's input, with whether Android silences that input. The app calls the engine's
// exported functions (engine_main.cpp) once a second; a program run from adb's shell gets no reports, so its volume and
// its input's effects stay unknown there, as before. Any thread may call these; a mutex keeps each report whole.
#pragma once

#include <cstdint>

struct AndroidVolumeReport {
    bool known;     // the app found the output's device and read its volume
    bool mute;      // AudioManager.isStreamMute for the media stream
    double db;      // AudioManager.getStreamVolumeDb for the media stream on the output device's type
    double scalar;  // the media stream's volume index over its largest index: the slider's position, 0 to 1
};

struct AndroidEffectsReport {
    bool known;     // the app read the capture's effects (API 29 and later)
    uint32_t on;    // the effects as the bits of the effect lists (wasapi_stream.h, EffectBit)
    bool silenced;  // AudioRecordingConfiguration.isClientSilenced
};

// The AAudio device of the engine's open output, 0 while none is open: the app reads the volume for that device's type.
void android_reports_set_output_device(int32_t device_id);
int32_t android_reports_output_device();

void android_reports_set_volume(bool known, bool mute, double db, double scalar);
AndroidVolumeReport android_reports_volume();

// tags: the effects as the app names them, separated by commas: "aec", "ns", "agc", or "other" for any other type.
void android_reports_set_effects(bool known, const char* tags, bool silenced);
AndroidEffectsReport android_reports_effects();
