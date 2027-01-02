// Linked into every check program (CMakeLists.txt), never into the gateway or the recorder: before main runs, the data
// folder that the checks' gateway code takes by default (recorder_default_dir, record_folder's default) becomes a
// folder of the program's own in the system's temporary folder, removed when the program ends, so that no check reads
// or writes soundcard-recordings in the user's home folder (framework_plan.md, Section 185.18). Without it a check that
// starts the Meters log without a folder of its own wrote into the user's meters_log, and a log started in a folder
// deletes the segments of an earlier run there (meters_log.cpp, remove_leftovers); the calibration in force, the
// presets and the settings the gateway keeps lie in the same folder. A check that names a folder of its own (the Files
// page's record message, calibration_set_folder, impedance_set_folder) still takes that one.
//
// The folder is named scm-check-data-<process>-<time>. A program that ends without its destructors (the copies that
// crash_report_check crashes on purpose) or with a file still open leaves its folder behind; each program removes, as
// it starts, the folders of this name whose process no longer runs. The live checks' folders (gateway_cmd.py) end in
// letters, not in a process's number, and are never taken for such.
#include <chrono>
#include <cstdint>
#include <filesystem>
#include <string>
#include <system_error>
#include <vector>

#include "../src/record_files.h"

namespace {

const char kPrefix[] = "scm-check-data-";

// The process number of a folder named scm-check-data-<process>-<time>, digits only; 0 for any other name.
uint32_t folder_process(const std::string& name) {
    const std::string prefix = kPrefix;
    if (name.rfind(prefix, 0) != 0) return 0;
    const size_t dash = name.find('-', prefix.size());
    if (dash == std::string::npos || dash == prefix.size() || dash - prefix.size() > 10) return 0;
    const std::string pid = name.substr(prefix.size(), dash - prefix.size()), time = name.substr(dash + 1);
    if (pid.find_first_not_of("0123456789") != std::string::npos || time.empty() ||
        time.find_first_not_of("0123456789") != std::string::npos)
        return 0;
    const unsigned long long v = std::stoull(pid);
    return v > 0 && v <= 0xFFFFFFFFull ? static_cast<uint32_t>(v) : 0;
}

// The folders of check programs that ended without removing theirs, whose process no longer runs.
void remove_stale(const std::filesystem::path& temp, uint32_t own) {
    std::error_code ec;
    std::vector<std::filesystem::path> stale;
    for (std::filesystem::directory_iterator it(temp, ec), end; !ec && it != end; it.increment(ec)) {
        const uint32_t pid = folder_process(fs_text(it->path().filename()));
        if (pid != 0 && pid != own && !process_alive(pid)) stale.push_back(it->path());
    }
    for (const auto& p : stale) {
        std::error_code ec2;
        std::filesystem::remove_all(p, ec2);
    }
}

struct CheckDataDir {
    std::filesystem::path dir;

    CheckDataDir() {
        std::error_code ec;
        const std::filesystem::path temp = std::filesystem::temp_directory_path(ec);
        const uint32_t own = own_process_id();
        remove_stale(temp, own);
        const auto nonce = std::chrono::steady_clock::now().time_since_epoch().count();
        dir = temp / (kPrefix + std::to_string(own) + "-" + std::to_string(nonce));
        std::filesystem::create_directories(dir, ec);
        recorder_set_default_dir(fs_text(dir));
    }

    ~CheckDataDir() {
        std::error_code ec;
        std::filesystem::remove_all(dir, ec);  // a file still open is left; the next check program removes it
    }
};

const CheckDataDir g_check_data_dir;

}  // namespace
