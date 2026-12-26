# The NDK smoke test's project (plan Section 159.9): aaudio_smoke.cpp for Android through the NDK's CMake toolchain
# file, linked against AAudio. Configured by ndk_smoke_check.sh.
cmake_minimum_required(VERSION 3.22)
project(aaudio_smoke CXX)
add_executable(aaudio_smoke aaudio_smoke.cpp)
target_link_libraries(aaudio_smoke PRIVATE aaudio)
