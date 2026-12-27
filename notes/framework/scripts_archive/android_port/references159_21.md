- [AD48] Android Open Source Project, frameworks/av (branch main): `media/libaaudio/src/legacy/AudioStreamRecord.cpp`
  (`getTimestamp` asks AudioRecord for its extended time stamp) and `AudioStreamLegacy.cpp` (`getBestTimestamp`, with a
  commented-out debug line giving the server's and the kernel's positions and the location taken);
  `media/libaudioclient/include/media/AudioTimestamp.h` (`ExtendedTimestamp::getBestTimestamp`: "the closest-to-hw
  stage in the pipeline with a valid timestamp", the kernel's location before the server's);
  `services/audioflinger/Threads.cpp` (`RecordThread::threadLoop`: the server's position grows by the frames read and
  its time is `systemTime()` just after the read; the kernel's comes from the HAL's `getCapturePosition`, not for a
  fast capture, and only when that succeeds with a later time); read 26 December 2026.
  https://android.googlesource.com/platform/frameworks/av/+/refs/heads/main/
