"""One-off edit, kept in the archive (plan Section 159.54): Android's rate lists from what Android tells about each device.
The app's device report gains a third field, the rates the device lists (AudioDeviceInfo.getAudioProfiles for the PCM
encodings, API 31, else getSampleRates); android_reports.cpp keeps them as bits of kDeviceRates; aaudio_stream.cpp's
audio_exclusive_formats gives a reported device's rates, so that the device list's exclusive rates hold them and the
pages' rate list offers them in exclusive mode; interfaces.md 27.7 describes the field. Writes nothing unless every
anchor occurs once. Run from the repository root."""
import sys
from pathlib import Path

EDITS = {
    "engine/src/android_reports.h": [
        ("""struct AndroidDevice {
    int32_t id;
    char name[128];  // UTF-8, cut at a whole character
};

// lines: one device to a line, AAudio's id in decimal, a tab and the name in UTF-8; the report replaces the
// direction's list. A line without a positive id and a tab is skipped.""",
         """struct AndroidDevice {
    int32_t id;
    char name[128];      // UTF-8, cut at a whole character
    uint32_t rate_bits;  // bit k: the device lists kDeviceRates[k] (device_list.h); 0: it lists none of them, or any rate
};

// lines: one device to a line, AAudio's id in decimal, a tab and the name in UTF-8, and optionally a second tab and the
// rates the device lists, in decimal, separated by commas (Section 159.54); the report replaces the direction's list.
// A line without a positive id and a tab is skipped."""),
    ],
    "engine/src/android_reports.cpp": [
        ("""#include "android_reports.h"
""", """#include "android_reports.h"

#include "device_list.h"  // kDeviceRates
"""),
        ("""    d->id = static_cast<int32_t>(v);
    // The name, cut where it would not fit at a whole UTF-8 character: back from a continuation byte (10xxxxxx).
    const char* name = tab + 1;
    size_t m = n - k - 1;""",
         """    d->id = static_cast<int32_t>(v);
    // The rates after a second tab, if any: the bits of kDeviceRates among them (Section 159.54).
    const char* name = tab + 1;
    size_t m = n - k - 1;
    d->rate_bits = 0;
    const char* tab2 = static_cast<const char*>(std::memchr(name, '\\t', m));
    if (tab2 != nullptr) {
        const size_t name_len = static_cast<size_t>(tab2 - name);
        std::string rates(tab2 + 1, m - name_len - 1);
        for (size_t at = 0; at < rates.size();) {
            const size_t comma = rates.find(',', at);
            const std::string one = rates.substr(at, comma == std::string::npos ? std::string::npos : comma - at);
            char* stop = nullptr;
            const long rate = std::strtol(one.c_str(), &stop, 10);
            if (stop != one.c_str() && *stop == 0)
                for (uint32_t b = 0; b < 8; ++b)
                    if (rate == static_cast<long>(kDeviceRates[b])) d->rate_bits |= 1u << b;
            if (comma == std::string::npos) break;
            at = comma + 1;
        }
        m = name_len;
    }
    // The name, cut where it would not fit at a whole UTF-8 character: back from a continuation byte (10xxxxxx)."""),
        ("""        if (a[i].id != b[i].id || std::strcmp(a[i].name, b[i].name) != 0) return false;""",
         """        if (a[i].id != b[i].id || std::strcmp(a[i].name, b[i].name) != 0 || a[i].rate_bits != b[i].rate_bits)
            return false;"""),
        ("""#include <mutex>
#include <vector>""", """#include <mutex>
#include <string>
#include <vector>"""),
    ],
    "engine/src/aaudio_stream.cpp": [
        ("""// AAudio grants exclusive mode, its MMAP path, or falls back to shared mode only when a stream opens, and gives the
// format only then (the backend's line says which; framework_plan.md, Sections 159.25 and 159.26). So the default
// devices are listed as accepting exclusive mode, with one entry whose rate, channels and format are unknown (0), and
// the list's exclusive rates stay empty.
int audio_exclusive_formats(bool, const wchar_t*, uint32_t, FormatSupport* out, int max) {
    if (out == nullptr || max < 1) return 0;
    out[0] = FormatSupport{0, 0, FMT_UNKNOWN};
    return 1;
}""",
         """// AAudio grants exclusive mode, its MMAP path, or falls back to shared mode only when a stream opens, and gives the
// format only then (the backend's line says which; framework_plan.md, Sections 159.25 and 159.26). A device that the
// app reported with the rates Android lists for it (AudioDeviceInfo, Section 159.54) gives one entry for each of those
// rates, of unknown channels and format, so that the device list's exclusive rates hold them and the pages offer them
// in exclusive mode; whether AAudio's MMAP path opens at a rate shows only when the stream opens, on the backend's
// line. The default devices, which reach whatever device is plugged in, and a device that lists none of the rates,
// give one entry whose rate, channels and format are unknown (0), and their exclusive rates stay empty.
int audio_exclusive_formats(bool capture, const wchar_t* id, uint32_t, FormatSupport* out, int max) {
    if (out == nullptr || max < 1) return 0;
    char text[32] = {};
    if (id != nullptr) plat_wide_to_utf8(id, text, sizeof(text));
    char* end = nullptr;
    const long want = std::strtol(text, &end, 10);
    if (end != text && *end == 0 && want > 0) {
        AndroidDevice reported[32];
        const int got = android_reports_devices(capture, reported, 32);
        for (int i = 0; i < got; ++i) {
            if (reported[i].id != static_cast<int32_t>(want) || reported[i].rate_bits == 0) continue;
            int n = 0;
            for (uint32_t b = 0; b < 8 && n < max; ++b)
                if (reported[i].rate_bits & (1u << b)) out[n++] = FormatSupport{kDeviceRates[b], 0, FMT_UNKNOWN};
            return n;
        }
    }
    out[0] = FormatSupport{0, 0, FMT_UNKNOWN};
    return 1;
}"""),
    ],
    "android/src/scm/app/SystemReports.java": [
        ("""import android.media.AudioDeviceInfo;
import android.media.AudioManager;
""", """import android.media.AudioDeviceInfo;
import android.media.AudioFormat;
import android.media.AudioManager;
import android.media.AudioProfile;
import android.os.Build;
"""),
        ("""import java.util.Map;
""", """import java.util.Map;
import java.util.TreeSet;
"""),
        ("""    /** One line per device offered: AAudio's id (AudioDeviceInfo.getId), a tab and the device's name. */""",
         """    /**
     * One line per device offered: AAudio's id (AudioDeviceInfo.getId), a tab, the device's name, a tab and the rates
     * that Android lists for the device (rates(); Section 159.54).
     */"""),
        ("""            b.append(d.getId()).append('\\t').append(name).append('\\n');""",
         """            b.append(d.getId()).append('\\t').append(name).append('\\t').append(rates(d)).append('\\n');"""),
        ("""    /**
     * The device's name, or null for a type that the engine does not offer""",
         """    /**
     * The rates that Android lists for the device, separated by commas: those of its audio profiles for the PCM
     * encodings (API 31), else getSampleRates(); empty where it lists none, which means any rate (Section 159.54).
     */
    private static String rates(AudioDeviceInfo d) {
        final TreeSet<Integer> set = new TreeSet<>();
        if (Build.VERSION.SDK_INT >= 31) {
            for (AudioProfile p : d.getAudioProfiles()) {
                final int f = p.getFormat();
                if (f == AudioFormat.ENCODING_PCM_16BIT || f == AudioFormat.ENCODING_PCM_FLOAT
                    || f == AudioFormat.ENCODING_PCM_24BIT_PACKED || f == AudioFormat.ENCODING_PCM_32BIT)
                    for (int r : p.getSampleRates()) set.add(r);
            }
        }
        if (set.isEmpty())
            for (int r : d.getSampleRates()) set.add(r);
        final StringBuilder b = new StringBuilder();
        for (int r : set) {
            if (b.length() > 0) b.append(',');
            b.append(r);
        }
        return b.toString();
    }

    /**
     * The device's name, or null for a type that the engine does not offer"""),
    ],
    "notes/framework/interfaces.md": [
        ("""device to a line, AAudio's device id in decimal (`AudioDeviceInfo.getId()`), a tab and the device's name in UTF-8; a
report replaces that direction's list, and a line without a positive id and a tab is skipped.""",
         """device to a line, AAudio's device id in decimal (`AudioDeviceInfo.getId()`), a tab and the device's name in UTF-8,
and a second tab and the rates that Android lists for the device, in decimal and separated by commas (the rates of
`AudioDeviceInfo.getAudioProfiles()` for the PCM encodings from API 31, else `getSampleRates()`; empty where Android
lists none, which means any rate; framework_plan.md, Section 159.54); a report replaces that direction's list, and a
line without a positive id and a tab is skipped, while a line without the second tab lists no rate. A reported
device's rates among those of Section 17.6 become its exclusive rates in the device list, which the rate lists offer
in exclusive mode; the default devices list none."""),
    ],
}

texts = {}
for name, edits in EDITS.items():
    p = Path(name)
    t = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in t else "\n"
    s = t.replace("\r\n", "\n")
    for old, new in edits:
        if s.count(old) != 1:
            sys.exit(f"{name}: anchor not found once: {old[:70]}")
        s = s.replace(old, new)
    texts[p] = s.replace("\n", nl)
for p, s in texts.items():
    p.write_bytes(s.encode("utf-8"))
print("edited:", ", ".join(str(p) for p in texts))
