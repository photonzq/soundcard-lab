// Files read and written with C's stdio rather than C++'s streams (<fstream>, <sstream>), whose locales and stream
// classes take some 0.3 MB of the C++ runtime that each program linking them carries (framework_plan.md, Section
// 178.8). A file is opened by its std::filesystem::path: on Windows through its wide name (_wfopen), so that a name
// beyond ASCII opens as it does with a std::ifstream of that path; elsewhere by its narrow name, which is UTF-8.
#pragma once

#include <cstdio>
#include <filesystem>
#include <memory>
#include <string>

// fopen of a path, mode as fopen's ("rb", "wb"); null when it cannot be opened.
std::FILE* fopen_path(const std::filesystem::path& p, const char* mode);

// A file closed when it goes out of scope.
struct FileCloser {
    void operator()(std::FILE* f) const {
        if (f != nullptr) std::fclose(f);
    }
};
using FilePtr = std::unique_ptr<std::FILE, FileCloser>;

// The whole file into *out, as bytes; false, *out left as it was, when it cannot be opened or read.
bool read_whole_file(const std::filesystem::path& p, std::string* out);

// The text into the file, which it replaces (opened "wb"); false when it cannot be opened, written in full or closed.
// *opened tells which, when given: false when the file could not be opened at all.
bool write_whole_file(const std::filesystem::path& p, const std::string& text, bool* opened = nullptr);
