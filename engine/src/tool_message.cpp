#include <cstdio>
#include <cstring>

#include "tool_run.h"

const char* tool_packages(const char* tool) {
    if (std::strcmp(tool, "pw-dump") == 0 || std::strcmp(tool, "pw-cli") == 0)
        return "the package pipewire-bin on Ubuntu and Debian, pipewire-utils on Fedora, pipewire on Arch, "
               "pipewire-tools on openSUSE";
    if (std::strcmp(tool, "wpctl") == 0) return "the package wireplumber on every mainstream distribution";
    return "the package that carries it on this distribution";
}

void tool_message(InputSourceStatus* st, const char* owner, const char* tool, const ToolOutcome* o,
                  const char* consequence, const char* fix) {
    std::snprintf(st->tool, sizeof(st->tool), "%s", tool);
    st->code = o->status;
    char* m = st->message;
    const size_t n = sizeof(st->message);
    switch (o->status) {
    case SRC_OK:
        m[0] = 0;
        break;
    case SRC_MISSING:
        std::snprintf(m, n, "%s %s was not found on this computer's PATH, so %s. Install it: %s.", owner, tool,
                      consequence, tool_packages(tool));
        break;
    case SRC_TIMEOUT:
        std::snprintf(m, n, "%s %s gave no answer within %.0f s and was stopped, so %s. %s", owner, tool,
                      o->timeout_ms / 1000.0, consequence, fix);
        break;
    case SRC_FAILED:
        if (o->detail[0] != 0)
            std::snprintf(m, n, "%s %s could not be run (%s), so %s. %s", owner, tool, o->detail, consequence, fix);
        else if (o->signal != 0 && o->err_line[0] != 0)
            std::snprintf(m, n, "%s %s was ended by signal %d (\"%s\"), so %s. %s", owner, tool, o->signal,
                          o->err_line, consequence, fix);
        else if (o->signal != 0)
            std::snprintf(m, n, "%s %s was ended by signal %d, so %s. %s", owner, tool, o->signal, consequence, fix);
        else if (o->err_line[0] != 0)
            std::snprintf(m, n, "%s %s ended with exit code %d (\"%s\"), so %s. %s", owner, tool, o->exit_code,
                          o->err_line, consequence, fix);
        else
            std::snprintf(m, n, "%s %s ended with exit code %d without saying why, so %s. %s", owner, tool,
                          o->exit_code, consequence, fix);
        break;
    case SRC_BAD_OUTPUT:
        std::snprintf(m, n, "%s %s ran, but its output %s, so %s.", owner, tool, o->detail, consequence);
        break;
    default:
        std::snprintf(m, n, "%s %s: %s", owner, tool, o->detail);
        break;
    }
}
