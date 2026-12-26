// A constant used, not captured, in a lambda (as spectrum_extras_checks.cpp, correlation_checks.cpp and fft_checks.cpp
// now do), and the one-literal UTF-8 sample of platform_checks.cpp.
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <thread>
#include <vector>

static void fill(uint32_t n, double* out) {
    for (uint32_t i = 0; i < n; ++i) out[i] = i;
}

int main() {
    const uint32_t n = 1024;
    auto direct = [](bool flag, const std::vector<double>& v) {
        std::vector<double> wd(n, 1.0);
        if (flag) fill(n, wd.data());
        return wd.size() + v.size();
    };
    std::vector<std::thread> threads;
    std::vector<int> out(4, 0);
    for (int t = 0; t < 4; ++t) threads.emplace_back([t, &out] { out[t] = static_cast<int>(2 * (n / 2 + 1)); });
    for (auto& th : threads) th.join();
    const char* s = "Mikrofon (Gr\xC3\xB6\xC3\x9F\x65) \xE2\x80\x94 \xE5\xA3\xB0\xE5\x8D\xA1 \xF0\x9F\x8E\xA4";
    const char* old = "Mikrofon (Gr\xC3\xB6\xC3\x9F" "e) \xE2\x80\x94 \xE5\xA3\xB0\xE5\x8D\xA1 \xF0\x9F\x8E\xA4";
    std::printf("%zu %d same=%d len=%zu\n", direct(true, {1.0}), out[3], std::strcmp(s, old) == 0, std::strlen(s));
    return 0;
}
