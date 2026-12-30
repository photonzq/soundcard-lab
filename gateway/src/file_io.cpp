#include "file_io.h"

std::FILE* fopen_path(const std::filesystem::path& p, const char* mode) {
#ifdef _WIN32
    // the mode's few ASCII letters as a wide string, for _wfopen
    wchar_t wmode[8] = {};
    for (int i = 0; i < 7 && mode[i] != 0; ++i) wmode[i] = static_cast<wchar_t>(mode[i]);
    return _wfopen(p.c_str(), wmode);
#else
    return std::fopen(p.c_str(), mode);
#endif
}

bool read_whole_file(const std::filesystem::path& p, std::string* out) {
    FilePtr f(fopen_path(p, "rb"));
    if (!f) return false;
    std::string text;
    char buffer[16384];
    for (size_t n; (n = std::fread(buffer, 1, sizeof(buffer), f.get())) > 0;) text.append(buffer, n);
    if (std::ferror(f.get())) return false;
    *out = std::move(text);
    return true;
}

bool write_whole_file(const std::filesystem::path& p, const std::string& text, bool* opened) {
    std::FILE* f = fopen_path(p, "wb");
    if (opened != nullptr) *opened = f != nullptr;
    if (f == nullptr) return false;
    const bool written = std::fwrite(text.data(), 1, text.size(), f) == text.size();
    const bool closed = std::fclose(f) == 0;  // a close flushes the buffer, which can fail on a full disk
    return written && closed;
}
