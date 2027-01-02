### 185.15 The Android build of the best interface: the pick's writer returns at once there

The GitHub workflows of 184.7 need no change for the best interface: they call the repository's own scripts, whose run
lists now hold `device_rank_check`, and `device_rank_tool` is built with the diagnostics but run by no script, as a
runner has no audio device. Reading the new code against the workflows' Android job, which builds the gateway with the
NDK's clang and `-Wall -Wextra`, showed one fault of 185.14: `preset_pick_save` in `gateway/src/preset.cpp` left its
code out on Android, which left its counter `g_pick_saves` and its helper `pick_text` unused there.

The Android build of main at 15dbc0d7 on the Linux test computer (`android/build_apk.sh --build --debuggable` with NDK
30.0.16248370, every file compiled) gave exactly these two warnings: "unused variable 'g_pick_saves'
[-Wunused-variable]" and "unused function 'pick_text' [-Wunused-function]", both in `preset.cpp`. Its APK was made.
The engine's files of 185.14 gave none.

The fix: on Android the function now returns at once, and its code is compiled on every system, so both names stay
used. The same build with the fixed file recompiled `preset.cpp` alone and gave 0 warnings, so the whole Android build
now has none. On Windows, where the code does the same as before, `build.ps1 -RunChecks` passed again with 0 warnings:
12 engine check programs, 46 gateway check programs with `preset_check`, and 36 page checks. Nothing was installed on
the phone. `scripts_archive/best_interface/linux_android_run.sh` runs the Android build; the logs stayed on the Linux
test computer.
