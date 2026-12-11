// Outside tools the engine runs (PipeWire's pw-dump and pw-cli, interfaces.md Section 28.3), and the sentences that
// tell the user what happened. A failure never stops the engine: it is told, with what the program did instead and
// how to fix it, never as a bare "failed".
//
// tool_message is portable (the checks build it anywhere); tool_run is POSIX (tool_run_posix.cpp).
#pragma once

#include <cstddef>
#include <string>

#include "input_controls.h"

struct ToolOutcome {
    int status;           // SourceStatus: SRC_OK, SRC_MISSING, SRC_TIMEOUT, SRC_FAILED (SRC_BAD_OUTPUT set by callers)
    int exit_code;        // the exit code, when the tool ended by itself
    int signal;           // the signal that ended it, 0 otherwise
    int timeout_ms;       // the time it was given
    char path[256];       // where it was found
    char err_line[200];   // the first non-empty line of its error output
    char detail[200];     // SRC_FAILED without an exit code: why it could not run; SRC_BAD_OUTPUT: what was wrong
};

// Run `tool` (looked up on the PATH) with `args` (argv[1..], null-terminated), giving it `timeout_ms`; its standard
// output goes into *out (at most max_out bytes; more is reported as SRC_BAD_OUTPUT).
void tool_run(const char* tool, const char* const* args, int timeout_ms, size_t max_out, std::string* out,
              ToolOutcome* o);

// Fill a source status from a tool's outcome: `owner` names whose tool it is ("PipeWire's tool"), `consequence`
// completes "so ..." with what the program did instead, and `fix` is the advice for a tool that runs but fails
// (missing tools get the packages to install, from tool_packages).
void tool_message(InputSourceStatus* st, const char* owner, const char* tool, const ToolOutcome* o,
                  const char* consequence, const char* fix);

// The packages that carry a tool on the mainstream distributions, as a phrase: "the package pipewire-bin on Ubuntu
// and Debian, pipewire-utils on Fedora, pipewire on Arch, pipewire-tools on openSUSE".
const char* tool_packages(const char* tool);
