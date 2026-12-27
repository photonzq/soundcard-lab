"""Adds Section 27.7 to the interface notes (notes/framework/interfaces.md), before Section 28: the app's reports on
Android of the output's volume and the input's effects, through the three calls that libengine.so exports. Writes
nothing unless the anchor occurs once and 27.7 is absent; keeps the file's own line endings. Argument: the
repository root."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
path = root / "notes" / "framework" / "interfaces.md"
text = path.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in text else "\n"
t = text.replace("\r\n", "\n")

anchor = "\n## 28. The input's controls\n"
section = """
### 27.7 The app's reports on Android: the output's volume and the input's effects

Android gives the volume that it applies to a stream, and the effects that it applies to a capture, only to Java
(framework_plan.md, Section 159.28). The app reads them and reports them into the engine, which runs in the app's
process as a library, through three calls that `libengine.so` exports (`engine_main.cpp`; the app's bridge finds them
with `dlsym`, as it finds `scm_engine_stop`):

- `void scm_engine_report_output_volume(int known, int mute, double db, double scalar)`: the volume of the media
  stream, which Android applies to the engine's output (usage media): `db` from `AudioManager.getStreamVolumeDb` for
  the stream's index on the type of the output's device (API 28), `scalar` the index over the largest index, `mute`
  from `isStreamMute` (API 23); `known` 0 where the app finds no output device.
- `void scm_engine_report_input_effects(int known, const char* tags, int silenced)`: the effects on the engine's
  capture, from Android's recording configuration (`getEffects` and `getClientEffects`, API 29), named by tags
  separated by commas, `aec`, `ns` and `agc` for `AudioEffect.EFFECT_TYPE_AEC`, `EFFECT_TYPE_NS` and `EFFECT_TYPE_AGC`
  and `other` for any other type, and `silenced` from `isClientSilenced` (API 29); `known` 0 below API 29 or while no
  capture of the engine's is listed.
- `int scm_engine_output_device_id(void)`: AAudio's device id of the engine's open output, 0 while none is open. It
  equals `AudioDeviceInfo.getId()` of that device, so that the app reads the volume for that device's type.

The app reports once a second while the engine runs. The engine reads the volume into the output's stream status once
a second (Section 22.1), with `hardware` 0, since Android applies the volume in its mixer, or in AAudio's client for an
exclusive stream; an input has no volume that an app can read, and its `volume_known` stays 0. The engine takes the
effects into a shared input's processing record once a second (Section 17.4), each effect on also among those the
stream does not switch off, with the event `EV_EFFECTS_CHANGED` when they change; the tags are the effect bits 0, 1, 2
and 31 (echo cancellation, noise suppression, gain control, another effect). Where Android starts or stops silencing
the input, the engine's console says so. A program run from adb's shell gets no reports, and its volume and its
input's effects stay unknown, as before.
"""

if t.count(anchor) != 1 or "### 27.7 " in t:
    sys.exit(f"anchor {t.count(anchor)}, 27.7 present {'### 27.7 ' in t}: nothing written")
t = t.replace(anchor, section + anchor)
path.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("interfaces.md: Section 27.7 written")
