// Windows enhancements of the audio endpoints: list them (read only), switch one endpoint's off with a note in the
// journal, put it back, or put back everything the journal holds (src/wasapi_sysfx.h). "settings" opens Windows'
// sound settings, where the user switches them by hand.
//
//   sysfx_tool list
//   sysfx_tool disable N        (N: capture endpoint number from "list")
//   sysfx_tool restore N
//   sysfx_tool restore-all
//   sysfx_tool settings
//   --journal PATH  another journal file (default %LOCALAPPDATA%\soundcard-engine\sysfx_journal.txt)
#include <cstdio>
#include <cstdlib>
#include <cstring>

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <shellapi.h>
#include <objbase.h>

#include "sysfx_journal.h"
#include "wasapi_devices.h"
#include "wasapi_sysfx.h"

static void usage() {
    std::printf("usage: sysfx_tool list | disable N | restore N | restore-all | settings [--journal PATH]\n");
}

int main(int argc, char** argv) {
    if (argc < 2) {
        usage();
        return 1;
    }
    char journal[MAX_PATH * 3] = "";
    for (int i = 1; i + 1 < argc; ++i)
        if (!std::strcmp(argv[i], "--journal")) std::snprintf(journal, sizeof(journal), "%s", argv[i + 1]);
    if (!journal[0] && !sysfx_default_journal(journal, sizeof(journal))) {
        std::printf("no journal path\n");
        return 1;
    }
    const char* cmd = argv[1];
    if (!std::strcmp(cmd, "settings")) {
        ShellExecuteW(nullptr, L"open", L"ms-settings:sound", nullptr, nullptr, SW_SHOWNORMAL);
        return 0;
    }
    CoInitializeEx(nullptr, COINIT_MULTITHREADED);
    DeviceInfo devs[32];
    char err[256];
    int n = wasapi_list(true, devs, 32, err, sizeof(err));
    if (n < 0) {
        std::printf("listing the capture endpoints: %s\n", err);
        n = 0;
    }
    int rc = 0;
    if (!std::strcmp(cmd, "list")) {
        JournalEntry e[kJournalMax];
        int nj = journal_load(journal, e, kJournalMax);
        for (int i = 0; i < n; ++i) {
            int32_t v = -1;
            if (sysfx_get(devs[i].id, &v, err, sizeof(err)) != 0) std::printf("%d  %s: %s\n", i, devs[i].name, err);
            else
                std::printf("%d  %s: enhancements %s\n", i, devs[i].name,
                            v == 1 ? "off (system effects disabled)" : (v == 0 ? "on" : "on (not set)"));
        }
        std::printf("journal %s: %d endpoint(s) to put back\n", journal, nj < 0 ? 0 : nj);
        for (int i = 0; i < nj; ++i) std::printf("  previous value %d: %s\n", e[i].previous, e[i].id);
    } else if (!std::strcmp(cmd, "restore-all")) {
        int r = sysfx_restore_all(journal, err, sizeof(err));
        if (r < 0) std::printf("restore failed: %s\n", err), rc = 1;
        else std::printf("restored %d endpoint(s)\n", r);
    } else if ((!std::strcmp(cmd, "disable") || !std::strcmp(cmd, "restore")) && argc >= 3) {
        int k = std::atoi(argv[2]);
        if (k < 0 || k >= n) {
            std::printf("no capture endpoint %d\n", k);
            rc = 1;
        } else if (!std::strcmp(cmd, "disable")) {
            if (sysfx_disable(devs[k].id, journal, err, sizeof(err)) != 0) std::printf("not changed: %s\n", err), rc = 1;
            else std::printf("%s: enhancements switched off; noted in %s\n", devs[k].name, journal);
        } else {
            if (sysfx_restore(devs[k].id, journal, err, sizeof(err)) != 0) std::printf("not restored: %s\n", err), rc = 1;
            else std::printf("%s: put back\n", devs[k].name);
        }
    } else {
        usage();
        rc = 1;
    }
    CoUninitialize();
    return rc;
}
