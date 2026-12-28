// A check of the device report's rate field (plan Section 159.54), compiled on Linux against engine/src's
// android_reports.cpp and run there: each report line's rates become the bits of kDeviceRates, a line without the
// field lists none, unknown rates and junk are left out, and a change of the rates alone counts as a change. Prints
// value, reference, error and tolerance for each check, as the program's checks do.
//   g++ -std=c++17 -I engine/src device_rates_parse_check.cpp engine/src/android_reports.cpp -o check && ./check
#include <cstdio>
#include <string>

#include "android_reports.h"
#include "device_list.h"

static int failed = 0;
static void check(const char* what, long value, long reference) {
    const bool ok = value == reference;
    if (!ok) ++failed;
    std::printf("  %s %s: value %ld, reference %ld, error %ld, tolerance 0\n", ok ? "ok  " : "FAIL", what, value,
                reference, value - reference);
}

int main() {
    android_reports_set_devices(true,
                                "157\tUSB: E2x2\t44100,48000,88200,96000,176400,192000\n"
                                "12\tBuilt-in microphone\t48000\n"
                                "13\tWired headset\t\n"
                                "14\tOld report\n"
                                "15\tOdd\t8000,48000,abc,384000\n");
    AndroidDevice d[8];
    const int n = android_reports_devices(true, d, 8);
    check("devices parsed", n, 5);
    check("E2x2: six rates, bits 0 to 5", d[0].rate_bits, 0x3f);
    check("E2x2: the name without the rates (1 = yes)", std::string(d[0].name) == "USB: E2x2", 1);
    check("built-in microphone: 48 kHz alone, bit 1", d[1].rate_bits, 0x02);
    check("an empty field lists none", d[2].rate_bits, 0);
    check("a line without the field lists none", d[3].rate_bits, 0);
    check("  and keeps its name (1 = yes)", std::string(d[3].name) == "Old report", 1);
    check("8000 and junk left out, 48 and 384 kHz kept", d[4].rate_bits, (1 << 1) | (1 << 7));
    const unsigned long long before = android_reports_devices_changes();
    android_reports_set_devices(true,
                                "157\tUSB: E2x2\t48000\n"
                                "12\tBuilt-in microphone\t48000\n"
                                "13\tWired headset\t\n"
                                "14\tOld report\n"
                                "15\tOdd\t8000,48000,abc,384000\n");
    check("a change of the rates alone is a change", static_cast<long>(android_reports_devices_changes() - before), 1);
    std::printf("%s\n", failed ? "SOME CHECKS FAILED" : "all checks passed");
    return failed ? 1 : 0;
}
