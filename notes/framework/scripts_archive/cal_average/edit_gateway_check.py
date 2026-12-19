"""One-off edit of gateway/checks/calibration_check.cpp for plan Section 95: a stand-in input whose newest second is
quieter, and checks of the averaged reading (the amplitude mean, Eq. 356), its reply, its state and its refusals.

Argument: the repository root.
"""
import os
import sys

path = os.path.join(sys.argv[1], "gateway", "checks", "calibration_check.cpp")
t = open(path, encoding="utf-8", newline="").read()
crlf = "\r\n" in t
t = t.replace("\r\n", "\n")


def sub(old, new, count=1):
    global t
    n = t.count(old)
    if n != count:
        sys.exit(f"expected {count} of {old[:70]!r}, found {n}")
    t = t.replace(old, new)


sub('''double g_sine_amp = 0.25;
''', '''double g_sine_amp = 0.25;
// From this frame on (0: never) the stand-in input's tone has the amplitude g_amp_after: a newest second that differs
// from the ones before it, for the averaged reading (plan Section 95).
uint64_t g_amp_step_at = 0;
double g_amp_after = 0.0;
''')
sub('''        (*out)[static_cast<size_t>(2 * i + 1)] = static_cast<float>(g_sine_amp * std::sin(2.0 * kPi * 1000.0 * t));''',
    '''        const double amp = g_amp_step_at != 0 && first + i >= g_amp_step_at ? g_amp_after : g_sine_amp;
        (*out)[static_cast<size_t>(2 * i + 1)] = static_cast<float>(amp * std::sin(2.0 * kPi * 1000.0 * t));''')

sub('''    check_panel("read input 2: the outputs panel keeps its own reply", "outputs", "tone on", "ok", "1");
''', '''    check_panel("read input 2: the outputs panel keeps its own reply", "outputs", "tone on", "ok", "1");

    // The averaged reading (plan Section 95): the newest N seconds, each read as one reading, and the mean of their rms
    // values in FS (Eq. 356). The stand-in's newest second (frames 952 000 to 1 000 000) has the amplitude 0.125 and the
    // seconds before it 0.25, so that the three means of Section 95.3 differ: the amplitude mean of two seconds is
    // (0.25 + 0.125)/2 = 0.1875 FS peak, -14.540 dBFS; the power mean would read -14.082 dBFS and the dB mean -15.051.
    {
        auto reading_num = [](const char* key) {
            yyjson_doc* d = cal_state_doc();
            yyjson_val* r = d ? yyjson_obj_get(yyjson_obj_get(yyjson_doc_get_root(d), "calibration"), "reading") : nullptr;
            yyjson_val* v = r ? yyjson_obj_get(r, key) : nullptr;
            const double x = v && yyjson_is_num(v) ? yyjson_get_num(v) : std::numeric_limits<double>::quiet_NaN();
            if (d) yyjson_doc_free(d);
            return x;
        };
        g_amp_step_at = 1000000 - 48000;
        g_amp_after = 0.125;
        handle_cal(R"({"type":"calibration","action":"read","input":1,"freq_hz":1000.0,"seconds":1.0,"averages":2})");
        check_num("averages 2: x_rms is the amplitude mean (0.25 + 0.125)/2/sqrt(2)", reading_num("x_rms_fs"),
                  0.1875 / std::sqrt(2.0), 1e-5);
        check_num("averages 2: the level 20 log10(0.1875) dBFS", reading_num("level_dbfs"), 20.0 * std::log10(0.1875),
                  1e-3);
        check_num("averages 2: the state's reading names 2 averages", reading_num("averages"), 2.0, 0.0);
        check_panel("averages 2: the reply gives the mean and its readings", "inputs",
                    "input 2: -14.540 dBFS at 1000.00 Hz, rms 0.132583 FS, the mean of 2 readings of 1 s", "ok", "1");
        handle_cal(R"({"type":"calibration","action":"read","input":1,"freq_hz":1000.0,"seconds":1.0})");
        check_num("without averages: the newest second alone, 0.125/sqrt(2)", reading_num("x_rms_fs"),
                  0.125 / std::sqrt(2.0), 1e-5);
        check_num("without averages: the state's reading names 1 average", reading_num("averages"), 1.0, 0.0);
        handle_cal(R"({"type":"calibration","action":"read","input":1,"freq_hz":1000.0,"seconds":1.0,"averages":10})");
        check_num("averages 10: nine seconds of 0.25 and one of 0.125, (9 x 0.25 + 0.125)/10/sqrt(2)",
                  reading_num("x_rms_fs"), (9 * 0.25 + 0.125) / 10.0 / std::sqrt(2.0), 1e-5);
        // An earlier second that clipped makes the average a warning; the newest second alone did not clip.
        g_amp_after = 0.25;
        g_sine_amp = 1.0;
        handle_cal(R"({"type":"calibration","action":"read","input":1,"freq_hz":1000.0,"seconds":1.0,"averages":3})");
        check_panel("averages 3 over a second that clipped: a warning", "inputs", "input 2: *", "warning", "1");
        check_bool("averages 3 over a second that clipped: its reply says so",
                   cal_panel("inputs", "text").find("readings of 1 s; the input clipped") != std::string::npos, true);
        handle_cal(R"({"type":"calibration","action":"read","input":1,"freq_hz":1000.0,"seconds":1.0,"averages":1})");
        check_panel("averages 1 over the newest second, which did not clip: ok", "inputs", "input 2: -12.04*", "ok", "1");
        g_sine_amp = 0.25;
        g_amp_step_at = 0;
        // Refused: a number of averages outside 1 to 10 or not whole; the reading in force stays
        for (const char* bad : {"11", "0", "2.5", "-1", "\\"x\\""}) {
            handle_cal(std::string(R"({"type":"calibration","action":"read","input":1,"freq_hz":1000.0,"averages":)") +
                       bad + "}");
            check_panel((std::string("averages ") + bad + " refused").c_str(), "inputs",
                        "refused: the averages must be a whole number from 1 to 10", "error", "1");
        }
        check_num("the refusals left the reading in force (1 average)", reading_num("averages"), 1.0, 0.0);
        handle_cal(R"({"type":"calibration","action":"read","input":1,"freq_hz":1000.0,"averages":null})");
        check_panel("averages null: one second, as without it", "inputs", "input 2: -12.04*", "ok", "1");
    }
''')

if crlf:
    t = t.replace("\n", "\r\n")
open(path, "w", encoding="utf-8", newline="").write(t)
print("calibration_check.cpp edited")
