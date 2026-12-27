// A file's time (std::filesystem's last_write_time) in seconds since 1970-01-01 UTC, as Python's st_mtime gives it, for
// the lists of files that the pages show.
#pragma once

#include <chrono>
#include <filesystem>

inline double fs_time_seconds(std::filesystem::file_time_type t) {
#if defined(_LIBCPP_VERSION)
    // LLVM's libc++ (Android's NDK) has no clock_cast. Its file_clock counts from 1970 like system_clock and offers
    // to_sys, one of the two conversions the standard lets a file_clock choose ([time.clock.file.members]).
    const auto sys = std::chrono::file_clock::to_sys(t);
#else
    // MSVC's file_clock offers to_utc instead and libstdc++'s to_sys; clock_cast goes through either.
    const auto sys = std::chrono::clock_cast<std::chrono::system_clock>(t);
#endif
    return std::chrono::duration<double>(sys.time_since_epoch()).count();
}
