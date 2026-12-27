- [AD46] Android Developers, Android NDK reference, AAudio (`aaudio/AAudio.h`): under AAudioStream_getState, "This
  function will immediately return the state without updating the state. If you want to update the client state based
  on the server state then call AAudioStream_waitForStateChange() with currentState set to AAUDIO_STREAM_STATE_UNKNOWN
  and a zero timeout."; AAudioStream_waitForStateChange, "This will update the current client state."; under
  AAudioStream_getFramesRead, "For an output stream, this will be advanced by the endpoint."; AAudioStream_getTimestamp,
  stamps not valid until a short time after the start; AAudioStream_requestStart, a first fill of an output before the
  start; read 26 December 2026. https://developer.android.com/ndk/reference/group/audio
- [AD47] Android Open Source Project, AAudio's client library, frameworks/av, `media/libaaudio/src` (branch main):
  `core/AudioStream.h` and `core/AudioStream.cpp` (`updateStateMachine` runs `processCommands` unless a data callback
  is active, and `waitForStateChange` runs it first); `client/AudioStreamInternal.cpp` (`processCommands`, where the
  service's time stamps and events are taken in; `requestStart_l`; `getTimestamp`, the last stamp taken in;
  `isClockModelInControl`); `client/AudioStreamInternalPlay.cpp` (`processDataNow`, which runs `processCommands` first,
  writes nothing while the clock model starts and sets a free-running endpoint's read count from the model;
  `getFramesRead`; `prepareBuffersForStart`, which erases the buffer; `advanceClientToMatchServerPosition`);
  `client/AudioStreamInternalCapture.cpp` (`processDataNow`, likewise); `client/IsochronousClockModel.cpp` (the
  states starting, syncing and running); read 26 December 2026.
  https://android.googlesource.com/platform/frameworks/av/+/refs/heads/main/media/libaaudio/src/
